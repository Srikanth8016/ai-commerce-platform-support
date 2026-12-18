"""Centralized embedding abstraction, dimension validation, and batching."""

from __future__ import annotations

import hashlib
import importlib.util
import math
from typing import Any, Protocol

from app.core.exceptions import BadRequestError, ServiceUnavailableError


class EmbeddingProviderPort(Protocol):
    """Protocol for text embedding providers."""

    model_name: str
    dimension: int

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbeddingProvider:
    """Optional local SentenceTransformers embedding provider (no Groq embeddings)."""

    def __init__(
        self,
        *,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        dimension: int = 384,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model: Any = None

    def _load_model(self) -> Any:
        if importlib.util.find_spec("sentence_transformers") is None:
            raise ServiceUnavailableError(
                "sentence-transformers is not installed; install the 'ai' extras "
                "to enable local embeddings."
            )
        if self._model is None:
            from sentence_transformers import (  # type: ignore[import-not-found]
                SentenceTransformer,
            )

            self._model = SentenceTransformer(self.model_name)
        return self._model

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        model = self._load_model()
        raw = model.encode(texts, normalize_embeddings=True)
        return [[float(v) for v in row] for row in raw]


class DeterministicFakeEmbeddingProvider:
    """Deterministic unit-norm embedding provider for offline unit tests."""

    def __init__(
        self,
        *,
        model_name: str = "fake-minilm-384",
        dimension: int = 384,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            raw = [
                ((digest[i % len(digest)] / 255.0) * 2.0) - 1.0
                for i in range(self.dimension)
            ]
            norm = math.sqrt(sum(v * v for v in raw)) or 1.0
            vectors.append([v / norm for v in raw])
        return vectors


class EmbeddingService:
    """Validates batch inputs, enforces vector dimensions, and delegates to provider."""

    def __init__(
        self,
        provider: EmbeddingProviderPort,
        *,
        expected_dimension: int = 384,
        batch_size: int = 32,
    ) -> None:
        if provider.dimension != expected_dimension:
            raise BadRequestError(
                f"Embedding provider dimension ({provider.dimension}) does not match "
                f"configured pgvector dimension ({expected_dimension})."
            )
        self._provider = provider
        self._expected_dimension = expected_dimension
        self._batch_size = max(1, batch_size)

    @property
    def model_name(self) -> str:
        return self._provider.model_name

    @property
    def dimension(self) -> int:
        return self._expected_dimension

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        cleaned = [t.strip() for t in texts]
        if any(not t for t in cleaned):
            raise BadRequestError("Cannot generate embeddings for empty text chunks.")

        results: list[list[float]] = []
        for idx in range(0, len(cleaned), self._batch_size):
            batch = cleaned[idx : idx + self._batch_size]
            vectors = await self._provider.embed_texts(batch)
            if len(vectors) != len(batch):
                raise ServiceUnavailableError(
                    "Embedding provider returned an unexpected number of vectors."
                )
            for vec in vectors:
                if len(vec) != self._expected_dimension:
                    raise BadRequestError(
                        f"Embedding dimension mismatch: expected {self._expected_dimension}, "
                        f"got {len(vec)}."
                    )
            results.extend(vectors)
        return results
