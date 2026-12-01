import math

import pytest
from sqlalchemy.dialects import postgresql

from app.database.models import EmbeddingCache
from controlmap.ingest.embed import (
    ApiEmbedder,
    FakeEmbedder,
    LocalEmbedder,
    TokenPace,
    cache_counts,
    cosine_similarity,
    embed_chunks,
    normalize_vector,
)


def test_normalize_vector():
    assert normalize_vector([3.0, 4.0]) == pytest.approx([0.6, 0.8])


def test_normalize_vector_unit_length():
    result = normalize_vector([1.0, 2.0, 3.0])
    magnitude = math.sqrt(sum(value * value for value in result))
    assert magnitude == pytest.approx(1.0)


@pytest.mark.parametrize(
    "vector",
    [[], [0.0, 0.0], [float("nan")], [float("inf")]],
)
def test_normalize_vector_rejects_invalid_vectors(vector):
    with pytest.raises(ValueError):
        normalize_vector(vector)


def test_cosine_similarity_identical_vectors():
    assert cosine_similarity([1.0, 2.0], [1.0, 2.0]) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal_vectors():
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_cosine_similarity_opposite_vectors():
    assert cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(-1.0)


def test_cosine_similarity_rejects_dimension_mismatch():
    with pytest.raises(ValueError, match="same dimensions"):
        cosine_similarity([1.0], [1.0, 2.0])


def test_cosine_similarity_rejects_zero_vector():
    with pytest.raises(ValueError, match="zero vectors"):
        cosine_similarity([0.0, 0.0], [1.0, 1.0])


@pytest.mark.asyncio
async def test_fake_embedder_is_deterministic():
    embedder = FakeEmbedder(dimensions=8)
    first = await embedder.embed(["access control"])
    second = await embedder.embed(["access control"])

    assert first == second
    assert len(first[0]) == 8


@pytest.mark.asyncio
async def test_local_embedder_returns_normalized_vectors():
    embedder = LocalEmbedder(dimensions=16)
    vectors = await embedder.embed(["cybersecurity controls", "audit evidence"])

    assert len(vectors) == 2
    assert all(len(vector) == 16 for vector in vectors)

    for vector in vectors:
        assert math.sqrt(sum(value * value for value in vector)) == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_empty_input_does_not_call_embedder():
    embedder = FakeEmbedder()
    assert await embedder.embed([]) == []
    assert embedder.calls == 0


@pytest.mark.asyncio
async def test_embed_chunks_empty_input(test_session_factory):
    async with test_session_factory() as session:
        embedder = FakeEmbedder()
        assert await embed_chunks(session, [], embedder) == []
        assert embedder.calls == 0


@pytest.mark.asyncio
async def test_embed_chunks_caches_vectors(test_session_factory):
    async with test_session_factory() as session:
        embedder = FakeEmbedder(dimensions=8)
        texts = ["access control", "audit evidence"]

        first = await embed_chunks(session, texts, embedder)
        await session.commit()

        assert len(first) == 2
        assert embedder.calls == 1
        assert (
            await cache_counts(session, embedder.model_name, embedder.dimensions) == 2
        )

        second = await embed_chunks(session, texts, embedder)

        assert len(second) == len(first)

        for cached, original in zip(second, first, strict=True):
            assert cached == pytest.approx(original, abs=1e-6)

        # Cached results must not trigger another embedding request.
        assert embedder.calls == 1


@pytest.mark.asyncio
async def test_embed_chunks_deduplicates_repeated_text(test_session_factory):
    async with test_session_factory() as session:
        embedder = FakeEmbedder(dimensions=8)
        result = await embed_chunks(
            session,
            ["same text", "different text", "same text"],
            embedder,
        )

        assert len(result) == 3
        assert result[0] == pytest.approx(result[2], abs=1e-6)
        assert embedder.calls == 1
        assert len(embedder.embedded_texts) == 2


@pytest.mark.asyncio
async def test_embed_chunks_rejects_wrong_vector_dimensions(test_session_factory):
    class WrongDimensionEmbedder(FakeEmbedder):
        async def embed(self, texts):
            return [[1.0, 2.0] for _ in texts]

    async with test_session_factory() as session:
        embedder = WrongDimensionEmbedder(dimensions=8)

        with pytest.raises(RuntimeError, match="dimensions"):
            await embed_chunks(session, ["test text"], embedder)


@pytest.mark.asyncio
async def test_token_pace_rejects_oversized_request():
    pacer = TokenPace(tokens_per_minute=5)

    with pytest.raises(ValueError, match="exceeds"):
        await pacer.acquire(6)


def test_embedding_cache_uses_composite_primary_key():
    primary_key = [
        column.name for column in EmbeddingCache.__table__.primary_key.columns
    ]

    assert primary_key == ["content_hash", "model_name", "dimensions"]
    assert isinstance(EmbeddingCache.__table__.c.embedding.type, postgresql.ARRAY)


def test_api_embedder_requires_api_key(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "embed_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    with pytest.raises(ValueError, match="Configure"):
        ApiEmbedder()
