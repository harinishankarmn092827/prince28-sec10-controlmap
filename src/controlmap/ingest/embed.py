"""Embedding providers, vector utilities, rate limiting, and database caching."""

from __future__ import annotations

import asyncio
import hashlib
import math
import re
import time
from collections import deque
from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from openai import AsyncOpenAI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.models import EmbeddingCache

Vector = list[float]


@runtime_checkable
class Embedder(Protocol):
    """Interface implemented by all embedding providers."""

    model_name: str
    dimensions: int

    async def embed(self, texts: Sequence[str]) -> list[Vector]:
        """Return one embedding vector for each input text."""

    async def close(self) -> None:
        """Release provider resources."""


def normalize_vector(vector: Sequence[float]) -> Vector:
    """Return a unit-length vector, rejecting invalid values."""
    values = [float(value) for value in vector]

    if not values:
        raise ValueError("An embedding vector cannot be empty.")

    if not all(math.isfinite(value) for value in values):
        raise ValueError("Embedding vectors must contain finite values.")

    magnitude = math.sqrt(sum(value * value for value in values))

    if magnitude == 0:
        raise ValueError("A zero vector cannot be normalized.")

    return [value / magnitude for value in values]


def cosine_similarity(
    left: Sequence[float],
    right: Sequence[float],
) -> float:
    """Calculate cosine similarity between equally sized vectors."""
    if len(left) != len(right):
        raise ValueError("Vectors must have the same dimensions.")

    if not left:
        raise ValueError("Vectors cannot be empty.")

    left_values = [float(value) for value in left]
    right_values = [float(value) for value in right]

    if not all(math.isfinite(value) for value in left_values + right_values):
        raise ValueError("Vectors must contain finite values.")

    left_norm = math.sqrt(sum(value * value for value in left_values))
    right_norm = math.sqrt(sum(value * value for value in right_values))

    if left_norm == 0 or right_norm == 0:
        raise ValueError("Cosine similarity is undefined for zero vectors.")

    result = sum(a * b for a, b in zip(left_values, right_values, strict=True))
    return max(-1.0, min(1.0, result / (left_norm * right_norm)))


class TokenPace:
    """Asynchronous rolling-window token-rate limiter."""

    def __init__(
        self,
        tokens_per_minute: int = 25_000,
        window_seconds: float = 60.0,
    ) -> None:
        if tokens_per_minute < 1:
            raise ValueError("tokens_per_minute must be positive.")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive.")

        self.tokens_per_minute = tokens_per_minute
        self.window_seconds = window_seconds
        self._requests: deque[tuple[float, int]] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self, token_count: int) -> None:
        """Wait until the requested tokens fit within the rolling window."""
        if token_count < 0:
            raise ValueError("token_count cannot be negative.")
        if token_count == 0:
            return
        if token_count > self.tokens_per_minute:
            raise ValueError(
                "A single request exceeds the configured token-rate limit."
            )

        while True:
            async with self._lock:
                now = time.monotonic()

                while (
                    self._requests and now - self._requests[0][0] >= self.window_seconds
                ):
                    self._requests.popleft()

                used = sum(count for _, count in self._requests)

                if used + token_count <= self.tokens_per_minute:
                    self._requests.append((now, token_count))
                    return

                wait_seconds = max(
                    0.01,
                    self.window_seconds - (now - self._requests[0][0]),
                )

            await asyncio.sleep(wait_seconds)


class ApiEmbedder:
    """Embedding provider for Gemini's OpenAI-compatible API."""

    def __init__(
        self,
        model_name: str | None = None,
        dimensions: int | None = None,
        batch_size: int | None = None,
        tokens_per_minute: int | None = None,
        max_retries: int = 3,
        client: AsyncOpenAI | None = None,
    ) -> None:
        api_key = settings.embed_api_key or settings.gemini_api_key

        if client is None and not api_key:
            raise ValueError(
                "Configure GEMINI_API_KEY or EMBED_API_KEY "
                "before generating API embeddings."
            )

        self.model_name = model_name or settings.embed_model
        self.dimensions = dimensions or settings.embed_dims
        self.batch_size = batch_size or settings.embed_batch
        self.max_retries = max_retries
        self._owns_client = client is None

        if self.dimensions < 1:
            raise ValueError("dimensions must be positive.")
        if self.batch_size < 1:
            raise ValueError("batch_size must be positive.")
        if max_retries < 0:
            raise ValueError("max_retries cannot be negative.")

        self.client = client or AsyncOpenAI(
            api_key=api_key,
            base_url=settings.embed_base_url,
            max_retries=0,
        )
        self.pacer = TokenPace(
            tokens_per_minute=tokens_per_minute or settings.embed_tpm
        )

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Conservatively estimate tokens from text length."""
        return max(1, (len(text) + 2) // 3)

    async def _request_batch(self, texts: Sequence[str]) -> list[Vector]:
        """Request a batch, retrying transient failures and splitting failures."""
        estimated = sum(self.estimate_tokens(text) for text in texts)
        await self.pacer.acquire(estimated)

        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = await self.client.embeddings.create(
                    model=self.model_name,
                    input=list(texts),
                )

                response_data = list(response.data)

                if len(response_data) != len(texts):
                    raise RuntimeError(
                        "The embedding provider returned an unexpected "
                        "number of vectors."
                    )

                # Some compatible providers omit vector indices.
                # Preserve response order when indices are unavailable.
                if all(item.index is not None for item in response_data):
                    ordered = sorted(
                        response_data,
                        key=lambda item: item.index,
                    )
                else:
                    ordered = response_data

                if len(ordered) != len(texts):
                    raise RuntimeError(
                        "The embedding provider returned an unexpected "
                        "number of vectors."
                    )

                vectors: list[Vector] = []

                for item in ordered:
                    vector = [float(value) for value in item.embedding]

                    if len(vector) < self.dimensions:
                        raise RuntimeError(
                            f"Expected at least {self.dimensions} dimensions; "
                            f"received {len(vector)}."
                        )

                    vectors.append(normalize_vector(vector[: self.dimensions]))

                return vectors

            except (ValueError, RuntimeError):
                raise
            except Exception as exc:
                last_error = exc

                # Do not retry rate-limit errors; wait for quota recovery.
                if getattr(exc, "status_code", None) == 429:
                    raise RuntimeError(
                        f"Embedding provider rate limit reached: {exc}"
                    ) from exc

                if attempt < self.max_retries:
                    await asyncio.sleep(min(2**attempt, 8))

        if last_error is not None and (
            getattr(last_error, "status_code", None) == 429
            or getattr(
                getattr(last_error, "response", None),
                "status_code",
                None,
            )
            == 429
        ):
            raise RuntimeError(
                f"Embedding provider rate limit reached: {last_error}"
            ) from last_error

        raise RuntimeError(
            f"Embedding request failed after retries: {last_error}"
        ) from last_error

    async def embed(self, texts: Sequence[str]) -> list[Vector]:
        """Embed texts in batches with retries and batch splitting."""
        if not texts:
            return []

        results: list[Vector] = []

        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            results.extend(await self._request_batch(batch))

        return results

    async def close(self) -> None:
        """Close the API client if this instance created it."""
        if self._owns_client:
            await self.client.close()


class LocalEmbedder:
    """Dependency-free local feature-hashing embedder.

    This is useful for offline development and smoke tests. It is not a
    substitute for a trained semantic embedding model in production.
    """

    def __init__(
        self,
        dimensions: int = 256,
        model_name: str = "local-feature-hash-v1",
    ) -> None:
        if dimensions < 1:
            raise ValueError("dimensions must be positive.")

        self.dimensions = dimensions
        self.model_name = model_name

    def _embed_one(self, text: str) -> Vector:
        vector = [0.0] * self.dimensions
        tokens = re.findall(r"\w+", text.casefold())

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:8], "big") % self.dimensions
            sign = 1.0 if digest[8] & 1 else -1.0
            vector[index] += sign

        if not any(vector):
            vector[0] = 1.0

        return normalize_vector(vector)

    async def embed(self, texts: Sequence[str]) -> list[Vector]:
        return [self._embed_one(text) for text in texts]

    async def close(self) -> None:
        return None


class FakeEmbedder:
    """Deterministic embedder for unit and integration tests."""

    def __init__(
        self,
        dimensions: int = 8,
        model_name: str = "fake-embedding-v1",
    ) -> None:
        if dimensions < 1:
            raise ValueError("dimensions must be positive.")

        self.dimensions = dimensions
        self.model_name = model_name
        self.calls = 0
        self.embedded_texts: list[str] = []

    async def embed(self, texts: Sequence[str]) -> list[Vector]:
        if not texts:
            return []

        self.calls += 1
        self.embedded_texts.extend(texts)
        vectors: list[Vector] = []

        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            values = [
                (digest[index % len(digest)] / 127.5) - 1.0
                for index in range(self.dimensions)
            ]

            if not any(values):
                values[0] = 1.0

            vectors.append(normalize_vector(values))

        return vectors

    async def close(self) -> None:
        return None


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def embed_chunks(
    session: AsyncSession,
    texts: Sequence[str],
    embedder: Embedder,
) -> list[Vector]:
    """Embed text chunks, reusing cached vectors and preserving input order."""
    if not texts:
        return []

    results: list[Vector | None] = [None] * len(texts)
    positions: dict[str, list[int]] = {}

    for index, text in enumerate(texts):
        positions.setdefault(_content_hash(text), []).append(index)

    missing: dict[str, str] = {}

    for content_hash, indexes in positions.items():
        statement = select(EmbeddingCache).where(
            EmbeddingCache.content_hash == content_hash,
            EmbeddingCache.model_name == embedder.model_name,
            EmbeddingCache.dimensions == embedder.dimensions,
        )
        cached = await session.scalar(statement)

        if cached is None:
            missing[content_hash] = texts[indexes[0]]
        else:
            vector = [float(value) for value in cached.embedding]

            if len(vector) != embedder.dimensions:
                raise RuntimeError(
                    "Cached embedding dimensions do not match the provider."
                )

            for index in indexes:
                results[index] = vector

    if missing:
        hashes = list(missing)
        missing_texts = [missing[content_hash] for content_hash in hashes]
        generated = await embedder.embed(missing_texts)

        if len(generated) != len(missing_texts):
            raise RuntimeError("The embedder returned an unexpected number of vectors.")

        for content_hash, vector in zip(hashes, generated, strict=True):
            normalized = normalize_vector(vector)

            if len(normalized) != embedder.dimensions:
                raise RuntimeError(
                    f"Expected {embedder.dimensions} dimensions, "
                    f"received {len(normalized)}."
                )

            for index in positions[content_hash]:
                results[index] = normalized

            session.add(
                EmbeddingCache(
                    content_hash=content_hash,
                    model_name=embedder.model_name,
                    dimensions=embedder.dimensions,
                    embedding=normalized,
                )
            )

        await session.flush()

    if any(vector is None for vector in results):
        raise RuntimeError("One or more embeddings could not be generated.")

    return [vector for vector in results if vector is not None]


async def cache_counts(
    session: AsyncSession,
    model_name: str | None = None,
    dimensions: int | None = None,
) -> int:
    """Count cached vectors, optionally filtered by model and dimensions."""
    statement = select(func.count()).select_from(EmbeddingCache)

    if model_name is not None:
        statement = statement.where(EmbeddingCache.model_name == model_name)

    if dimensions is not None:
        statement = statement.where(EmbeddingCache.dimensions == dimensions)

    return int(await session.scalar(statement) or 0)
