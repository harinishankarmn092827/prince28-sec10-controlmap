"""Gemini embedding service with batching, rate limiting, and caching."""

import asyncio
import hashlib
import time
from collections import deque

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.models import EmbeddingCache


class EmbeddingService:
    """Generate, cache, and retrieve text embeddings."""

    def __init__(self) -> None:
        """Initialize the embedding client and rate limiter."""

        api_key = settings.embed_api_key or settings.gemini_api_key

        if not api_key:
            raise ValueError(
                "Configure GEMINI_API_KEY or EMBED_API_KEY "
                "before generating embeddings."
            )

        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=settings.embed_base_url,
        )

        self.model = settings.embed_model
        self.dimensions = settings.embed_dims
        self.batch_size = settings.embed_batch
        self.tokens_per_minute = settings.embed_tpm

        self._requests: deque[tuple[float, int]] = deque()
        self._rate_lock = asyncio.Lock()

    @staticmethod
    def _content_hash(text: str) -> str:
        """Return a stable SHA-256 hash for text."""

        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Estimate tokens conservatively using approximately four characters."""

        return max(1, (len(text) + 2) // 3)

    async def _wait_for_capacity(self, token_count: int) -> None:
        """Wait until the request fits within the rolling token limit."""

        if token_count > self.tokens_per_minute:
            raise ValueError(
                "A single embedding request exceeds the configured "
                "tokens-per-minute limit."
            )

        while True:
            async with self._rate_lock:
                now = time.monotonic()

                while self._requests and now - self._requests[0][0] >= 60:
                    self._requests.popleft()

                used_tokens = sum(tokens for _, tokens in self._requests)

                if used_tokens + token_count <= self.tokens_per_minute:
                    self._requests.append((now, token_count))
                    return

                wait_seconds = max(
                    0.1,
                    60 - (now - self._requests[0][0]),
                )

            await asyncio.sleep(wait_seconds)

    async def embed_texts(
        self,
        session: AsyncSession,
        texts: list[str],
    ) -> list[list[float]]:
        """Generate embeddings while reusing cached vectors."""

        if not texts:
            return []

        results: list[list[float] | None] = [None] * len(texts)

        # Map each unique text hash to its original positions.
        positions: dict[str, list[int]] = {}

        for index, text in enumerate(texts):
            content_hash = self._content_hash(text)
            positions.setdefault(content_hash, []).append(index)

        missing: dict[str, str] = {}

        # Retrieve previously cached embeddings.
        for content_hash, indexes in positions.items():
            statement = select(EmbeddingCache).where(
                EmbeddingCache.content_hash == content_hash,
                EmbeddingCache.model_name == self.model,
                EmbeddingCache.dimensions == self.dimensions,
            )

            cached = await session.scalar(statement)

            if cached is not None:
                vector = list(cached.embedding)

                for index in indexes:
                    results[index] = vector
            else:
                missing[content_hash] = texts[indexes[0]]

        # Generate embeddings in batches.
        missing_items = list(missing.items())

        for start in range(0, len(missing_items), self.batch_size):
            batch = missing_items[start : start + self.batch_size]
            batch_texts = [text for _, text in batch]

            estimated_tokens = sum(self._estimate_tokens(text) for text in batch_texts)

            await self._wait_for_capacity(estimated_tokens)

            response = await self.client.embeddings.create(
                model=self.model,
                input=batch_texts,
            )

            if len(response.data) != len(batch):
                raise RuntimeError(
                    "The embedding provider returned an unexpected number of vectors."
                )

            # The model returns 3072 values; retain the first 768.
            for (content_hash, text), item in zip(
                batch,
                sorted(response.data, key=lambda value: value.index),
                strict=True,
            ):
                vector = item.embedding[: self.dimensions]

                if len(vector) != self.dimensions:
                    raise RuntimeError(
                        f"Expected {self.dimensions} embedding dimensions, "
                        f"received {len(vector)}."
                    )

                vector = [float(value) for value in vector]

                for index in positions[content_hash]:
                    results[index] = vector

                session.add(
                    EmbeddingCache(
                        content_hash=content_hash,
                        model_name=self.model,
                        dimensions=self.dimensions,
                        embedding=vector,
                    )
                )

        if any(result is None for result in results):
            raise RuntimeError("One or more embeddings could not be generated.")

        await session.flush()

        return [result for result in results if result is not None]

    async def close(self) -> None:
        """Close the embedding client's HTTP connections."""

        await self.client.close()
