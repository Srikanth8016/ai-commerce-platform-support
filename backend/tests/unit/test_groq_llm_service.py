"""Isolated unit tests for Phase 7.1 production GroqLLMService."""

from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import BaseModel, Field, SecretStr

from app.ai.llm.exceptions import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResponseValidationError,
    LLMStreamError,
    LLMTimeoutError,
)
from app.ai.llm.groq_client import GroqLLMService
from app.core.config import Settings
from app.core.exceptions import BadRequestError


class _OrderIntent(BaseModel):
    intent: str = Field(min_length=1)
    confidence: float


class _ProviderStatusError(Exception):
    def __init__(
        self,
        status_code: int,
        message: str = "provider error",
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response = SimpleNamespace(headers=headers or {})


class _FakeAsyncStream:
    def __init__(self, chunks: list[Any], fail_after: int | None = None) -> None:
        self._chunks = chunks
        self._fail_after = fail_after
        self.closed = False

    async def __aenter__(self) -> _FakeAsyncStream:
        return self

    def __aiter__(self) -> AsyncIterator[Any]:
        return self._iterate()

    async def _iterate(self) -> AsyncIterator[Any]:
        for idx, chunk in enumerate(self._chunks):
            if self._fail_after is not None and idx >= self._fail_after:
                raise RuntimeError("stream interrupted")
            yield chunk

    async def aclose(self) -> None:
        self.closed = True


class _FakeClient:
    def __init__(self, create_impl: Any, models_impl: Any = None) -> None:
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=create_impl),
        )
        self.models = SimpleNamespace(
            list=models_impl or AsyncMock(return_value=[]),
        )
        self.closed = False

    async def close(self) -> None:
        self.closed = True


def _groq_settings(test_settings: Settings, key: str | None = "gsk_fake_12345678") -> Settings:
    return test_settings.model_copy(
        update={
            "GROQ_API_KEY": SecretStr(key) if key is not None else None,
            "GROQ_MAX_RETRIES": 2,
            "GROQ_MAX_TOKENS": 256,
            "GROQ_TEMPERATURE": 0.1,
        }
    )


async def test_missing_key_and_health_check_states(test_settings: Settings) -> None:
    unconfigured = GroqLLMService(_groq_settings(test_settings, key=None))
    with pytest.raises(LLMConfigurationError):
        unconfigured.get_client()

    h_unconf = await unconfigured.health_check(probe=True)
    assert h_unconf.status == "unconfigured"
    assert h_unconf.reachable is False

    healthy_client = _FakeClient(AsyncMock())
    svc = GroqLLMService(_groq_settings(test_settings), client_override=healthy_client)
    assert (await svc.health_check(probe=False)).status == "configured_not_probed"
    assert (await svc.health_check(probe=True)).status == "healthy"

    failing_client = _FakeClient(AsyncMock(), models_impl=AsyncMock(side_effect=ConnectionError()))
    svc_down = GroqLLMService(_groq_settings(test_settings), client_override=failing_client)
    assert (await svc_down.health_check(probe=True)).status == "unreachable"


async def test_generate_usage_and_structured_output(test_settings: Settings) -> None:
    settings = _groq_settings(test_settings)
    mock_create = AsyncMock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(
                        content='{"intent": "refund", "confidence": 0.95}'
                    ),
                )
            ],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=12, total_tokens=32),
        )
    )
    client = _FakeClient(mock_create)
    svc = GroqLLMService(settings, client_override=client)

    resp = await svc.generate(
        system_prompt="You are a support classifier.",
        user_message="I want a refund.",
        correlation_id="corr-1",
        request_id="req-1",
    )
    assert resp.provider == "groq"
    assert resp.finish_reason == "stop"
    assert resp.usage.input_tokens == 20
    assert resp.usage.output_tokens == 12
    assert resp.usage.total_tokens == 32
    assert resp.usage.duration_ms is not None

    structured = await svc.generate_structured(
        schema=_OrderIntent,
        user_message="I want a refund.",
    )
    assert structured.intent == "refund"
    assert structured.confidence == 0.95

    # Missing required field -> LLMResponseValidationError
    mock_create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content='{"intent": ""}'))],
        usage=None,
    )
    with pytest.raises(LLMResponseValidationError):
        await svc.generate_structured(schema=_OrderIntent, user_message="bad")


async def test_retry_and_non_retryable_error_mapping(test_settings: Settings) -> None:
    settings = _groq_settings(test_settings)

    # 1. Transient 429 then success
    attempts = 0

    async def flaky_create(**_kwargs: Any) -> Any:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise _ProviderStatusError(429, headers={"Retry-After": "0.01"})
        return SimpleNamespace(
            choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="ok"))],
            usage=None,
        )

    with patch("app.ai.llm.groq_client.asyncio.sleep", new=AsyncMock()):
        svc = GroqLLMService(settings, client_override=_FakeClient(flaky_create))
        res = await svc.generate(user_message="hello")
        assert res.content == "ok"
        assert attempts == 2

    # 2. Exhausted 429 -> LLMRateLimitError
    with patch("app.ai.llm.groq_client.asyncio.sleep", new=AsyncMock()):
        rate_svc = GroqLLMService(
            settings,
            client_override=_FakeClient(AsyncMock(side_effect=_ProviderStatusError(429))),
        )
        with pytest.raises(LLMRateLimitError):
            await rate_svc.generate(user_message="hello")

    # 3. 401 -> LLMAuthenticationError without retrying
    auth_create = AsyncMock(side_effect=_ProviderStatusError(401))
    auth_svc = GroqLLMService(settings, client_override=_FakeClient(auth_create))
    with pytest.raises(LLMAuthenticationError):
        await auth_svc.generate(user_message="hello")
    assert auth_create.await_count == 1

    # 4. 400 -> BadRequestError without retrying
    bad_create = AsyncMock(side_effect=_ProviderStatusError(400))
    bad_svc = GroqLLMService(settings, client_override=_FakeClient(bad_create))
    with pytest.raises(BadRequestError):
        await bad_svc.generate(user_message="hello")
    assert bad_create.await_count == 1

    # 5. TimeoutError -> LLMTimeoutError after retries
    with patch("app.ai.llm.groq_client.asyncio.sleep", new=AsyncMock()):
        timeout_svc = GroqLLMService(
            settings,
            client_override=_FakeClient(AsyncMock(side_effect=TimeoutError())),
        )
        with pytest.raises(LLMTimeoutError):
            await timeout_svc.generate(user_message="hello")

    # 6. 503 -> LLMProviderError after retries
    with patch("app.ai.llm.groq_client.asyncio.sleep", new=AsyncMock()):
        err_svc = GroqLLMService(
            settings,
            client_override=_FakeClient(AsyncMock(side_effect=_ProviderStatusError(503))),
        )
        with pytest.raises(LLMProviderError):
            await err_svc.generate(user_message="hello")


async def test_streaming_and_client_shutdown(test_settings: Settings) -> None:
    settings = _groq_settings(test_settings)
    chunks = [
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="Hello "))]),
        SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="world"))]),
    ]
    stream_ok = _FakeAsyncStream(chunks)
    svc = GroqLLMService(settings, client_override=_FakeClient(AsyncMock(return_value=stream_ok)))

    collected = [part async for part in svc.stream(user_message="hi")]
    assert "".join(collected) == "Hello world"
    assert stream_ok.closed is True

    # Interrupted stream raises LLMStreamError and still closes stream
    stream_fail = _FakeAsyncStream(chunks, fail_after=1)
    svc_fail = GroqLLMService(
        settings,
        client_override=_FakeClient(AsyncMock(return_value=stream_fail)),
    )
    with pytest.raises(LLMStreamError):
        _ = [part async for part in svc_fail.stream(user_message="hi")]
    assert stream_fail.closed is True

    # Client shutdown calls close() on cached client
    cached_client = _FakeClient(AsyncMock())
    svc._client = cached_client
    await svc.aclose()
    assert cached_client.closed is True
    assert svc._client is None
