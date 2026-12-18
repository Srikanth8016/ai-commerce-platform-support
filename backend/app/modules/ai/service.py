"""Service orchestrating Groq LLM calls grounded in verified catalog, order, and return data."""

import asyncio
import importlib.util
import json
import urllib.error
import urllib.request
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import BadRequestError, NotFoundError, ServiceUnavailableError
from app.core.logging import get_logger
from app.core.redis import RedisManager
from app.modules.ai.schemas import (
    AiChatRequest,
    AiChatResponse,
    AiConversationDetail,
    AiConversationSummary,
    AiMessageResponse,
    AiOrderReference,
    AiProductRecommendation,
    AiStatusResponse,
)
from app.modules.orders.repository import OrderRepository
from app.modules.products.schemas import ProductFilter
from app.modules.products.service import ProductService
from app.modules.returns.repository import ReturnRepository
from app.modules.users.models import User

logger = get_logger(__name__)

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"
CONVERSATION_TTL_SECONDS = 7 * 86400
MAX_CONVERSATIONS_PER_USER = 20
_PLACEHOLDER_PREFIXES = ("replace-with-", "changeme", "your-")


def _is_groq_configured(settings: Settings) -> bool:
    if settings.GROQ_API_KEY is None:
        return False
    raw = settings.GROQ_API_KEY.get_secret_value().strip()
    if not raw:
        return False
    return not raw.lower().startswith(_PLACEHOLDER_PREFIXES)


def _post_groq_sync(
    *,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    timeout_seconds: int,
) -> str:
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "temperature": 0.4,
            "max_tokens": 512,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        GROQ_CHAT_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "groq-python/0.13.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        logger.warning("groq_http_error", status_code=exc.code, detail=detail[:300])
        if exc.code == 404:
            raise ServiceUnavailableError(
                f"Groq model '{model}' was not found or is not accessible (404)."
            ) from exc
        if exc.code == 401:
            raise ServiceUnavailableError(
                "Groq API rejected the API key (401). Please check GROQ_API_KEY in .env."
            ) from exc
        if exc.code == 429:
            raise ServiceUnavailableError(
                "AI assistant is currently rate-limited. Please try again in a moment."
            ) from exc
        raise ServiceUnavailableError(
            f"AI assistant provider returned HTTP {exc.code}. Please try again shortly."
        ) from exc
    except urllib.error.URLError as exc:
        logger.warning("groq_network_error", error=str(exc.reason))
        raise ServiceUnavailableError(
            f"Unable to reach Groq API ({exc.reason})."
        ) from exc
    except TimeoutError as exc:
        logger.warning("groq_timeout_error", error=str(exc))
        raise ServiceUnavailableError(
            "Groq API request timed out. Please try again."
        ) from exc

    choices = payload.get("choices") or []
    if not choices:
        raise ServiceUnavailableError("AI provider returned an empty response.")
    content = choices[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise ServiceUnavailableError("AI provider returned an empty message.")
    return content.strip()


def _is_chat_model_id(model_id: str) -> bool:
    lowered = model_id.lower()
    excluded = ("whisper", "tts", "guard", "orpheus", "distil-whisper", "playai")
    return not any(token in lowered for token in excluded)


async def _discover_groq_chat_models(
    *,
    api_key: str,
    timeout_seconds: int,
) -> list[str]:
    try:
        if importlib.util.find_spec("httpx") is not None:
            import httpx

            async with httpx.AsyncClient(timeout=float(timeout_seconds)) as client:
                resp = await client.get(
                    GROQ_MODELS_URL,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Accept": "application/json",
                    },
                )
            if resp.status_code >= 400:
                return []
            payload = resp.json()
        else:
            req = urllib.request.Request(
                GROQ_MODELS_URL,
                method="GET",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                    "User-Agent": "groq-python/0.13.0",
                },
            )

            def _fetch() -> dict[str, Any]:
                with urllib.request.urlopen(req, timeout=timeout_seconds) as r:
                    return json.loads(r.read().decode("utf-8"))

            payload = await asyncio.to_thread(_fetch)
    except Exception as exc:
        logger.warning("groq_model_discovery_failed", error=str(exc))
        return []

    raw_models = payload.get("data") or []
    return [
        str(m["id"])
        for m in raw_models
        if isinstance(m, dict) and isinstance(m.get("id"), str) and _is_chat_model_id(m["id"])
    ]


async def _post_groq(
    *,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    timeout_seconds: int,
) -> str:
    if importlib.util.find_spec("httpx") is None:
        return await asyncio.to_thread(
            _post_groq_sync,
            api_key=api_key,
            model=model,
            messages=messages,
            timeout_seconds=timeout_seconds,
        )

    import httpx

    try:
        async with httpx.AsyncClient(timeout=float(timeout_seconds)) as client:
            resp = await client.post(
                GROQ_CHAT_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": 0.4,
                    "max_tokens": 512,
                },
            )
    except httpx.TimeoutException as exc:
        logger.warning("groq_timeout_error", error=str(exc))
        raise ServiceUnavailableError("Groq API request timed out. Please try again.") from exc
    except httpx.HTTPError as exc:
        logger.warning("groq_network_error", error=str(exc))
        raise ServiceUnavailableError(f"Unable to reach Groq API ({exc}).") from exc

    if resp.status_code == 404:
        logger.warning("groq_http_error", status_code=404, detail=resp.text[:300])
        raise ServiceUnavailableError(
            f"Groq model '{model}' was not found or is not accessible (404)."
        )
    if resp.status_code == 401:
        raise ServiceUnavailableError(
            "Groq API rejected the API key (401). Please check GROQ_API_KEY in .env."
        )
    if resp.status_code == 429:
        raise ServiceUnavailableError(
            "AI assistant is currently rate-limited. Please try again in a moment."
        )
    if resp.status_code >= 400:
        logger.warning("groq_http_error", status_code=resp.status_code, detail=resp.text[:300])
        raise ServiceUnavailableError(
            f"AI assistant provider returned HTTP {resp.status_code}. Please try again shortly."
        )

    payload = resp.json()
    choices = payload.get("choices") or []
    if not choices:
        raise ServiceUnavailableError("AI provider returned an empty response.")
    content = choices[0].get("message", {}).get("content", "")
    if not isinstance(content, str) or not content.strip():
        raise ServiceUnavailableError("AI provider returned an empty message.")
    return content.strip()


def _is_chat_model_id(model_id: str) -> bool:
    lowered = model_id.lower()
    excluded = ("whisper", "tts", "guard", "orpheus", "distil-whisper", "playai")
    return not any(token in lowered for token in excluded)


async def _discover_groq_chat_models(
    *,
    api_key: str,
    timeout_seconds: int,
) -> list[str]:
    try:
        if importlib.util.find_spec("httpx") is not None:
            import httpx

            async with httpx.AsyncClient(timeout=float(timeout_seconds)) as client:
                resp = await client.get(
                    GROQ_MODELS_URL,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Accept": "application/json",
                    },
                )
            if resp.status_code >= 400:
                return []
            payload = resp.json()
        else:
            req = urllib.request.Request(
                GROQ_MODELS_URL,
                method="GET",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                    "User-Agent": "groq-python/0.13.0",
                },
            )

            def _fetch() -> dict[str, Any]:
                with urllib.request.urlopen(req, timeout=timeout_seconds) as r:
                    return json.loads(r.read().decode("utf-8"))

            payload = await asyncio.to_thread(_fetch)
    except Exception as exc:
        logger.warning("groq_model_discovery_failed", error=str(exc))
        return []

    raw_models = payload.get("data") or []
    return [
        str(m["id"])
        for m in raw_models
        if isinstance(m, dict) and isinstance(m.get("id"), str) and _is_chat_model_id(m["id"])
    ]


class AiAssistantService:
    """Grounded customer AI assistant backed by Groq and Redis conversation storage."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        settings: Settings,
        redis: RedisManager,
    ) -> None:
        self._session = session
        self._settings = settings
        self._redis = redis
        self._products = ProductService(session)
        self._orders = OrderRepository(session)
        self._returns = ReturnRepository(session)

    def get_status(self) -> AiStatusResponse:
        """Return whether Groq is configured for backend AI chat."""
        configured = _is_groq_configured(self._settings)
        return AiStatusResponse(
            available=configured,
            model=self._settings.GROQ_DEFAULT_MODEL if configured else None,
        )

    async def list_conversations(self, user_id: uuid.UUID) -> list[AiConversationSummary]:
        """List recent conversations for the authenticated customer."""
        client = self._get_redis_client()
        if client is None:
            return []
        index_key = f"ai:user:{user_id}:conversations"
        conv_ids: list[str] = await client.lrange(index_key, 0, MAX_CONVERSATIONS_PER_USER - 1)
        summaries: list[AiConversationSummary] = []
        for cid in conv_ids:
            raw = await client.get(f"ai:conv:{user_id}:{cid}")
            if not raw:
                continue
            data = json.loads(raw)
            summaries.append(
                AiConversationSummary(
                    conversation_id=cid,
                    title=data.get("title", "Conversation"),
                    updated_at=datetime.fromisoformat(data["updated_at"]),
                    message_count=len(data.get("messages", [])),
                )
            )
        return summaries

    async def get_conversation(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
    ) -> AiConversationDetail:
        """Retrieve a single conversation owned by the authenticated customer."""
        data = await self._load_conversation(user_id=user_id, conversation_id=conversation_id)
        if data is None:
            raise NotFoundError("Conversation not found.")
        return AiConversationDetail(
            conversation_id=conversation_id,
            title=data.get("title", "Conversation"),
            messages=[AiMessageResponse(**msg) for msg in data.get("messages", [])],
        )

    async def chat(
        self,
        *,
        user: User,
        payload: AiChatRequest,
    ) -> AiChatResponse:
        """Process a customer message through Groq with verified catalog/order context."""
        if not _is_groq_configured(self._settings) or self._settings.GROQ_API_KEY is None:
            raise ServiceUnavailableError(
                "AI assistant is not configured on the server (missing GROQ_API_KEY)."
            )

        cleaned_message = payload.message.strip()
        if not cleaned_message:
            raise BadRequestError("Message cannot be empty.")

        conv_id = (payload.conversation_id or "").strip() or str(uuid.uuid4())
        existing = await self._load_conversation(user_id=user.id, conversation_id=conv_id)
        history_messages: list[dict[str, Any]] = (
            existing.get("messages", []) if existing is not None else []
        )

        # Grounded catalog & customer context
        recommended_products = await self._gather_product_context(
            query_text=cleaned_message,
            product_id=payload.product_id,
        )
        referenced_orders = await self._gather_order_context(
            user_id=user.id,
            order_id=payload.order_id,
        )
        recent_returns, _ = await self._returns.list_for_user(user.id, limit=5, offset=0)

        system_prompt = self._build_system_prompt(
            user=user,
            products=recommended_products,
            orders=referenced_orders,
            returns_summary=[
                {
                    "return_number": r.return_number,
                    "status": str(r.status),
                    "reason": str(r.return_reason),
                }
                for r in recent_returns
            ],
        )

        llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for prev in history_messages[-10:]:
            llm_messages.append({"role": prev["role"], "content": prev["content"]})
        llm_messages.append({"role": "user", "content": cleaned_message})

        api_key = self._settings.GROQ_API_KEY.get_secret_value().strip()
        candidate_models: list[str] = [self._settings.GROQ_DEFAULT_MODEL]
        if (
            self._settings.GROQ_FAST_MODEL
            and self._settings.GROQ_FAST_MODEL not in candidate_models
        ):
            candidate_models.append(self._settings.GROQ_FAST_MODEL)

        reply_text = ""
        model_used = candidate_models[0]
        last_error: ServiceUnavailableError | None = None
        for candidate in candidate_models:
            try:
                reply_text = await _post_groq(
                    api_key=api_key,
                    model=candidate,
                    messages=llm_messages,
                    timeout_seconds=self._settings.GROQ_TIMEOUT_SECONDS,
                )
                model_used = candidate
                break
            except ServiceUnavailableError as exc:
                last_error = exc
                if "(404)" not in exc.message:
                    raise
        else:
            # Configured models returned 404; discover enabled chat models from Groq API.
            discovered = await _discover_groq_chat_models(
                api_key=api_key,
                timeout_seconds=self._settings.GROQ_TIMEOUT_SECONDS,
            )
            for candidate in discovered:
                if candidate in candidate_models:
                    continue
                try:
                    reply_text = await _post_groq(
                        api_key=api_key,
                        model=candidate,
                        messages=llm_messages,
                        timeout_seconds=self._settings.GROQ_TIMEOUT_SECONDS,
                    )
                    model_used = candidate
                    break
                except ServiceUnavailableError as exc:
                    last_error = exc
                    if "(404)" not in exc.message:
                        raise
            else:
                if last_error is not None:
                    raise last_error

        now = datetime.now(UTC)
        user_msg = AiMessageResponse(
            id=str(uuid.uuid4()),
            role="user",
            content=cleaned_message,
            created_at=now,
        )
        assistant_msg = AiMessageResponse(
            id=str(uuid.uuid4()),
            role="assistant",
            content=reply_text,
            created_at=datetime.now(UTC),
        )

        updated_messages = [
            *history_messages,
            user_msg.model_dump(mode="json"),
            assistant_msg.model_dump(mode="json"),
        ]
        title = (
            existing.get("title")
            if existing is not None
            else cleaned_message[:60] + ("..." if len(cleaned_message) > 60 else "")
        )
        await self._save_conversation(
            user_id=user.id,
            conversation_id=conv_id,
            title=title or "Conversation",
            messages=updated_messages,
        )

        return AiChatResponse(
            conversation_id=conv_id,
            message=assistant_msg,
            recommended_products=recommended_products,
            referenced_orders=referenced_orders,
            model=model_used,
        )

    async def _gather_product_context(
        self,
        *,
        query_text: str,
        product_id: uuid.UUID | None,
    ) -> list[AiProductRecommendation]:
        results: list[AiProductRecommendation] = []
        seen_ids: set[uuid.UUID] = set()

        if product_id is not None:
            try:
                product = await self._products.get_product(product_id, active_only=True)
                seen_ids.add(product.id)
                results.append(
                    AiProductRecommendation(
                        id=product.id,
                        name=product.name,
                        brand=product.brand,
                        base_price=product.base_price,
                        sale_price=product.sale_price,
                        currency=product.currency,
                    )
                )
            except NotFoundError:
                pass

        # Extract a short search term or list top active products
        search_words = [w for w in query_text.split() if len(w) >= 3][:3]
        search_query = " ".join(search_words) if search_words else None
        page = await self._products.list_products(
            ProductFilter(page=1, page_size=4, search=search_query),
            active_only=True,
            allow_sku_search=False,
        )
        if not page.items and search_query is not None:
            page = await self._products.list_products(
                ProductFilter(page=1, page_size=4, is_featured=True),
                active_only=True,
                allow_sku_search=False,
            )

        for item in page.items:
            if item.id not in seen_ids:
                seen_ids.add(item.id)
                results.append(
                    AiProductRecommendation(
                        id=item.id,
                        name=item.name,
                        brand=item.brand,
                        base_price=item.base_price,
                        sale_price=item.sale_price,
                        currency=item.currency,
                    )
                )

        return results[:4]

    async def _gather_order_context(
        self,
        *,
        user_id: uuid.UUID,
        order_id: uuid.UUID | None,
    ) -> list[AiOrderReference]:
        refs: list[AiOrderReference] = []
        seen_ids: set[uuid.UUID] = set()

        if order_id is not None:
            order = await self._orders.get_by_id_for_user(order_id, user_id)
            if order is not None:
                seen_ids.add(order.id)
                refs.append(
                    AiOrderReference(
                        id=order.id,
                        order_number=order.order_number,
                        status=str(order.status),
                        payment_status=str(order.payment_status),
                        total_amount=order.total_amount,
                        currency=order.currency,
                    )
                )

        recent_orders, _ = await self._orders.list_for_user(user_id, limit=5, offset=0)
        for order in recent_orders:
            if order.id not in seen_ids:
                seen_ids.add(order.id)
                refs.append(
                    AiOrderReference(
                        id=order.id,
                        order_number=order.order_number,
                        status=str(order.status),
                        payment_status=str(order.payment_status),
                        total_amount=order.total_amount,
                        currency=order.currency,
                    )
                )

        return refs[:5]

    def _build_system_prompt(
        self,
        *,
        user: User,
        products: list[AiProductRecommendation],
        orders: list[AiOrderReference],
        returns_summary: list[dict[str, str]],
    ) -> str:
        context = {
            "customer_first_name": user.first_name,
            "catalog_products": [p.model_dump(mode="json") for p in products],
            "customer_orders": [o.model_dump(mode="json") for o in orders],
            "customer_returns": returns_summary,
        }
        return (
            "You are a helpful, concise AI Shopping & Customer Support Assistant for an e-commerce store. "
            "Only state facts grounded in the JSON context below. Never invent products, prices, "
            "stock counts, order statuses, tracking dates, or refunds. Do not claim to have cancelled "
            "orders, issued refunds, or contacted human agents; instead guide the customer to the "
            "appropriate storefront pages (/products, /account/orders, /account/returns).\n\n"
            f"VERIFIED CONTEXT:\n{json.dumps(context)}"
        )

    def _get_redis_client(self) -> Any:
        try:
            return self._redis.client
        except Exception:
            return None

    async def _load_conversation(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
    ) -> dict[str, Any] | None:
        client = self._get_redis_client()
        if client is None:
            return None
        try:
            raw = await client.get(f"ai:conv:{user_id}:{conversation_id}")
        except Exception as exc:
            logger.warning("ai_redis_load_failed", error=str(exc))
            return None
        if not raw:
            return None
        return json.loads(raw)

    async def _save_conversation(
        self,
        *,
        user_id: uuid.UUID,
        conversation_id: str,
        title: str,
        messages: list[dict[str, Any]],
    ) -> None:
        client = self._get_redis_client()
        if client is None:
            return
        conv_key = f"ai:conv:{user_id}:{conversation_id}"
        index_key = f"ai:user:{user_id}:conversations"
        payload = json.dumps(
            {
                "title": title,
                "updated_at": datetime.now(UTC).isoformat(),
                "messages": messages,
            }
        )
        try:
            await client.set(conv_key, payload, ex=CONVERSATION_TTL_SECONDS)
            await client.lrem(index_key, 0, conversation_id)
            await client.lpush(index_key, conversation_id)
            await client.ltrim(index_key, 0, MAX_CONVERSATIONS_PER_USER - 1)
            await client.expire(index_key, CONVERSATION_TTL_SECONDS)
        except Exception as exc:
            logger.warning("ai_redis_save_failed", error=str(exc))
