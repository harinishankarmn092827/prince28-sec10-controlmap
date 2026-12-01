"""Integration tests for PostgreSQL embedding-cache persistence."""

import pytest
from sqlalchemy import select

from controlmap.db.models import EmbeddingCache
from controlmap.ingest.embed import FakeEmbedder, embed_chunks


@pytest.mark.asyncio
async def test_embedding_cache_persists_and_reuses_vectors(test_session_factory):
    """Repeated text reuses cached vectors instead of embedding again."""
    embedder = FakeEmbedder()

    async with test_session_factory() as session:
        texts = [
            "Access control policies must be documented.",
            "Security incidents must be reported.",
        ]

        # First call generates and caches both vectors.
        first = await embed_chunks(session, texts, embedder)
        await session.commit()

        assert len(first) == 2
        assert embedder.calls == 1

        rows = (
            await session.scalars(
                select(EmbeddingCache).order_by(EmbeddingCache.content_hash)
            )
        ).all()

        assert len(rows) >= 2

        # A repeated request should retrieve the existing vectors.
        calls_before = embedder.calls
        second = await embed_chunks(session, texts, embedder)

        assert len(second) == len(first)

        for cached, original in zip(second, first, strict=True):
            assert cached == pytest.approx(original, abs=1e-6)

        assert embedder.calls == calls_before

        # A new text should require another embedding request.
        third = await embed_chunks(
            session,
            ["New cybersecurity policy text."],
            embedder,
        )

        assert len(third) == 1
        assert embedder.calls == calls_before + 1
