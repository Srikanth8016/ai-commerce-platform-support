"""Production Groq LLM service with reusable client, retries, streaming, and usage tracking."""

from __future__ import annotations

import asyncio
import importlib.util
import time
from collections.abc import AsyncIterator
from typing import Any, Literal, TypeVar

from pydantic import BaseModel

from app.ai.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMStreamError,
    LLMTimeoutError,
)
from app.core.config import Settings
from app.core.exceptions import BadRequestError
from app.core.logging import get_logger

TModel = TypeVar("TModel", bound=BaseModel)

logger = get_logger("app.ai.llm")

_PLACEHOLDER_PREFIXES = ("replace-with-", "changeme", "your-")
_MAX_BACKOFF_SECONDS = 8.0


class LLMUsageMetadata(BaseModel):
    """Normalized token and latency metadata recorded for an LLM invocation."""

    provider: str = "groq"
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    duration_ms: float | None = None
    finish_reason: str | None = None


class LLMResponse(BaseModel):
    """Normalized response returned by GroqLLMService."""

    content: str
    model: str
    provider: str = "groq"
    finish_reason: str | None = None
    usage: LLMUsageMetadata
    request_id: str | None = None
    correlation_id: str | None = None


class GroqHealthStatus(BaseModel):
    """Credential-free health/configuration status for the Groq LLM provider."""

    provider: str = "groq"
    configured: bool
    reachable: bool | None = None
    status: Literal[
        "healthy",
        "unconfigured",
        "unreachable",
        "configured_not_probed",
    ]
    default_model: str
    fast_model: str
    timeout_seconds: int
    max_retries: int


def _extract_retry_after(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        parsed = float(raw)
        return parsed if parsed > 0 else None
    except (TypeError, ValueError):
        return None


def _compute_backoff_delay(attempt: int, retry_after: float | None) -> float:
    if retry_after is not None:
        return min(retry_after, _MAX_BACKOFF_SECONDS)
    exponential: float = 0.5 * float(2**attempt)
    return min(exponential, _MAX_BACKOFF_SECONDS)


class GroqLLMService:
    """Reusable async Groq LLM service with connection lifecycle and resilience."""

    def __init__(
        self,
        settings: Settings,
        *,
        max_retries: int | None = None,
        client_override: Any | None = None,
    ) -> None:
        self._settings = settings
        self._max_retries = (
            max(0, max_retries)
            if max_retries is not None
            else settings.GROQ_MAX_RETRIES
        )
        self._client_override = client_override
        self._client: Any | None = None

    def is_configured(self) -> bool:
        """Return True when a non-placeholder GROQ_API_KEY is configured."""
        if self._settings.GROQ_API_KEY is None:
            return False
        raw = self._settings.GROQ_API_KEY.get_secret_value().strip()
        if not raw:
            return False
        return not raw.lower().startswith(_PLACEHOLDER_PREFIXES)

    def _require_api_key(self) -> str:
        if not self.is_configured() or self._settings.GROQ_API_KEY is None:
            raise LLMConfigurationError(
                "Groq LLM provider is not configured. Set GROQ_API_KEY in backend environment."
            )
        return self._settings.GROQ_API_KEY.get_secret_value().strip()

    def get_client(self) -> Any:
        """Return the cached AsyncGroq client (or injected test fake)."""
        if self._client_override is not None:
            return self._client_override
        if self._client is not None:
            return self._client

        api_key = self._require_api_key()
        if importlib.util.find_spec("groq") is None:
            raise LLMConfigurationError(
                "The 'groq' package is not installed in this environment."
            )
        from groq import AsyncGroq  # type: ignore[import-not-found]

        self._client = AsyncGroq(
            api_key=api_key,
            timeout=float(self._settings.GROQ_TIMEOUT_SECONDS),
            max_retries=0,  # Managed explicitly by GroqLLMService retry loop
        )
        return self._client

    def build_client(self) -> Any:
        """Alias returning the reusable AsyncGroq client."""
        return self.get_client()

    async def aclose(self) -> None:
        """Gracefully close the cached Groq client during application shutdown."""
        client = self._client
        self._client = None
        if client is None:
            return
        close_fn = getattr(client, "close", None)
        if callable(close_fn):
            result = close_fn()
            if asyncio.iscoroutine(result):
                await result

    def build_langchain_chat_model(self, *, model: str | None = None) -> Any:
        """Construct a LangChain ChatGroq runnable when langchain-groq is installed."""
        api_key = self._require_api_key()
        if importlib.util.find_spec("langchain_groq") is None:
            raise LLMConfigurationError(
                "The 'langchain-groq' package is not installed in this environment."
            )
        from langchain_groq import ChatGroq  # type: ignore[import-not-found]

        return ChatGroq(
            api_key=api_key,
            model=model or self._settings.GROQ_DEFAULT_MODEL,
            timeout=float(self._settings.GROQ_TIMEOUT_SECONDS),
            max_retries=self._max_retries,
            temperature=self._settings.GROQ_TEMPERATURE,
            max_tokens=self._settings.GROQ_MAX_TOKENS,
        )

    async def health_check(self, *, probe: bool = False) -> GroqHealthStatus:
        """Return credential-free health status, optionally probing Groq reachability."""
        configured = self.is_configured()

        def _status(
            state: Literal[
                "healthy",
                "unconfigured",
                "unreachable",
                "configured_not_probed",
            ],
            reachable: bool | None,
        ) -> GroqHealthStatus:
            return GroqHealthStatus(
                configured=configured,
                reachable=reachable,
                status=state,
                default_model=self._settings.GROQ_DEFAULT_MODEL,
                fast_model=self._settings.GROQ_FAST_MODEL,
                timeout_seconds=self._settings.GROQ_TIMEOUT_SECONDS,
                max_retries=self._max_retries,
            )

        if not configured:
            return _status("unconfigured", False)
        if not probe:
            return _status("configured_not_probed", None)

        try:
            client = self.get_client()
            await asyncio.wait_for(
                client.models.list(),
                timeout=float(self._settings.GROQ_TIMEOUT_SECONDS),
            )
            return _status("healthy", True)
        except Exception:
            return _status("unreachable", False)

    @staticmethod
    def _assemble_messages(
        *,
        messages: list[dict[str, str]] | None = None,
        system_prompt: str | None = None,
        user_message: str | None = None,
        context_messages: list[dict[str, str]] | None = None,
    ) -> list[dict[str, str]]:
        if messages is not None:
            if not messages:
                raise BadRequestError("At least one message is required for LLM generation.")
            return messages

        assembled: list[dict[str, str]] = []
        if system_prompt:
            assembled.append({"role": "system", "content": system_prompt})
        if context_messages:
            assembled.extend(context_messages)
        if user_message:
            assembled.append({"role": "user", "content": user_message})
        if not assembled:
            raise BadRequestError("At least one message is required for LLM generation.")
        return assembled

    async def generate(
        self,
        *,
        messages: list[dict[str, str]] | None = None,
        system_prompt: str | None = None,
        user_message: str | None = None,
        context_messages: list[dict[str, str]] | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        correlation_id: str | None = None,
        request_id: str | None = None,
    ) -> LLMResponse:
        """Generate an async chat completion with bounded retries and usage tracking."""
        assembled = self._assemble_messages(
            messages=messages,
            system_prompt=system_prompt,
            user_message=user_message,
            context_messages=context_messages,
        )
        chosen_model = model or self._settings.GROQ_DEFAULT_MODEL
        chosen_temp = (
            self._settings.GROQ_TEMPERATURE if temperature is None else temperature
        )
        chosen_max_tokens = (
            self._settings.GROQ_MAX_TOKENS if max_tokens is None else max_tokens
        )
        client = self.get_client()

        started = time.perf_counter()
        last_exc: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                raw_response = await asyncio.wait_for(
                    client.chat.completions.create(
                        model=chosen_model,
                        messages=assembled,
                        temperature=chosen_temp,
                        max_tokens=chosen_max_tokens,
                    ),
                    timeout=float(self._settings.GROQ_TIMEOUT_SECONDS),
                )
                duration_ms = (time.perf_counter() - started) * 1000.0
                parsed = self._parse_completion_response(
                    raw_response=raw_response,
                    model=chosen_model,
                    duration_ms=duration_ms,
                    correlation_id=correlation_id,
                    request_id=request_id,
                )
                logger.info(
                    "llm_request_completed",
                    provider="groq",
                    model=chosen_model,
                    correlation_id=correlation_id,
                    request_id=request_id,
                    duration_ms=round(duration_ms, 2),
                    input_tokens=parsed.usage.input_tokens,
                    output_tokens=parsed.usage.output_tokens,
                    total_tokens=parsed.usage.total_tokens,
                    finish_reason=parsed.finish_reason,
                    outcome="success",
                )
                return parsed
            except Exception as exc:
                mapped, retryable, retry_after = self._classify_error(exc)
                last_exc = mapped
                if not retryable or attempt >= self._max_retries:
                    duration_ms = (time.perf_counter() - started) * 1000.0
                    logger.warning(
                        "llm_request_failed",
                        provider="groq",
                        model=chosen_model,
                        correlation_id=correlation_id,
                        request_id=request_id,
                        duration_ms=round(duration_ms, 2),
                        error_category=type(mapped).__name__,
                        outcome="failed",
                    )
                    raise mapped from exc

                delay = _compute_backoff_delay(attempt, retry_after)
                logger.warning(
                    "llm_retry_scheduled",
                    provider="groq",
                    model=chosen_model,
                    correlation_id=correlation_id,
                    request_id=request_id,
                    attempt=attempt + 1,
                    delay_seconds=round(delay, 2),
                    error_category=type(mapped).__name__,
                )
                await asyncio.sleep(delay)

        assert last_exc is not None
        raise last_exc

    async def generate_structured(
        self,
        *,
        schema: type[TModel],
        messages: list[dict[str, str]] | None = None,
        system_prompt: str | None = None,
        user_message: str | None = None,
        context_messages: list[dict[str, str]] | None = None,
        model: str | None = None,
        correlation_id: str | None = None,
        request_id: str | None = None,
    ) -> TModel:
        """Generate and validate a Pydantic-structured JSON response."""
        raw = await self.generate(
            messages=messages,
            system_prompt=system_prompt,
            user_message=user_message,
            context_messages=context_messages,
            model=model,
            temperature=0.0,
            correlation_id=correlation_id,
            request_id=request_id,
        )
        try:
            return schema.model_validate_json(raw.content)
        except Exception as exc:
            raise LLMResponseValidationError(
                f"Groq LLM returned malformed structured output for {schema.__name__}."
            ) from exc

    async def stream(
        self,
        *,
        messages: list[dict[str, str]] | None = None,
        system_prompt: str | None = None,
        user_message: str | None = None,
        context_messages: list[dict[str, str]] | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        correlation_id: str | None = None,
        request_id: str | None = None,
    ) -> AsyncIterator[str]:
        """Stream text chunks asynchronously without retrying partial streams."""
        assembled = self._assemble_messages(
            messages=messages,
            system_prompt=system_prompt,
            user_message=user_message,
            context_messages=context_messages,
        )
        chosen_model = model or self._settings.GROQ_DEFAULT_MODEL
        chosen_temp = (
            self._settings.GROQ_TEMPERATURE if temperature is None else temperature
        )
        chosen_max_tokens = (
            self._settings.GROQ_MAX_TOKENS if max_tokens is None else max_tokens
        )
        client = self.get_client()

        started = time.perf_counter()
        stream_resp: Any = None
        try:
            stream_resp = await asyncio.wait_for(
                client.chat.completions.create(
                    model=chosen_model,
                    messages=assembled,
                    temperature=chosen_temp,
                    max_tokens=chosen_max_tokens,
                    stream=True,
                ),
                timeout=float(self._settings.GROQ_TIMEOUT_SECONDS),
            )
            async for chunk in stream_resp:
                choices = getattr(chunk, "choices", None) or []
                if not choices:
                    continue
                delta = getattr(choices[0], "delta", None)
                text = getattr(delta, "content", None)
                if isinstance(text, str) and text:
                    yield text

            duration_ms = (time.perf_counter() - started) * 1000.0
            logger.info(
                "llm_stream_completed",
                provider="groq",
                model=chosen_model,
                correlation_id=correlation_id,
                request_id=request_id,
                duration_ms=round(duration_ms, 2),
                outcome="success",
            )
        except Exception as exc:
            mapped, _, _ = self._classify_error(exc)
            if isinstance(mapped, (LLMAuthenticationError, LLMRateLimitError, LLMTimeoutError)):
                raise mapped from exc
            raise LLMStreamError("Groq streaming response was interrupted.") from exc
        finally:
            close_fn = getattr(stream_resp, "aclose", None) or getattr(
                stream_resp, "close", None
            )
            if callable(close_fn):
                res = close_fn()
                if asyncio.iscoroutine(res):
                    await res

    @staticmethod
    def _parse_completion_response(
        *,
        raw_response: Any,
        model: str,
        duration_ms: float,
        correlation_id: str | None,
        request_id: str | None,
    ) -> LLMResponse:
        choices = getattr(raw_response, "choices", None) or []
        if not choices:
            raise LLMResponseValidationError("Groq LLM returned an empty choice list.")

        first = choices[0]
        message_obj = getattr(first, "message", None)
        content = getattr(message_obj, "content", None)
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseValidationError("Groq LLM returned an empty response.")

        finish_reason = getattr(first, "finish_reason", None)
        raw_usage = getattr(raw_response, "usage", None)
        input_tokens = getattr(raw_usage, "prompt_tokens", None)
        output_tokens = getattr(raw_usage, "completion_tokens", None)
        total_tokens = getattr(raw_usage, "total_tokens", None)

        usage = LLMUsageMetadata(
            provider="groq",
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            duration_ms=round(duration_ms, 2),
            finish_reason=finish_reason,
        )
        return LLMResponse(
            content=content.strip(),
            model=model,
            provider="groq",
            finish_reason=finish_reason,
            usage=usage,
            request_id=request_id,
            correlation_id=correlation_id,
        )

    @staticmethod
    def _classify_error(exc: Exception) -> tuple[Exception, bool, float | None]:
        if isinstance(
            exc,
            (
                BadRequestError,
                LLMConfigurationError,
                LLMAuthenticationError,
                LLMResponseValidationError,
            ),
        ):
            return exc, False, None

        if isinstance(exc, TimeoutError):
            return LLMTimeoutError("Groq LLM request timed out."), True, None

        if isinstance(exc, ConnectionError):
            return LLMProviderError("Failed to connect to Groq LLM provider."), True, None

        status_code = getattr(exc, "status_code", None)
        if status_code == 429:
            retry_after = _extract_retry_after(exc)
            return (
                LLMRateLimitError(retry_after_seconds=retry_after),
                True,
                retry_after,
            )
        if status_code in (401, 403):
            return (
                LLMAuthenticationError(
                    "Groq LLM authentication failed. Verify backend configuration."
                ),
                False,
                None,
            )
        if status_code in (400, 404, 422):
            return (
                BadRequestError(f"Groq LLM rejected invalid request (HTTP {status_code})."),
                False,
                None,
            )
        if isinstance(status_code, int) and status_code >= 500:
            return (
                LLMProviderError(f"Groq LLM temporary server error (HTTP {status_code})."),
                True,
                None,
            )
        return LLMProviderError("Groq LLM provider request failed."), False, None
