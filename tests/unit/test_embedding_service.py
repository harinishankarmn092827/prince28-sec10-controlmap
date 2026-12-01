"""Unit tests for the embedding service."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.embedding_service import EmbeddingService


@pytest.fixture
def service():
    """Create an embedding service without requiring real credentials."""
    with patch("app.services.embedding_service.settings") as mock_settings:
        mock_settings.embed_api_key = "test-key"  # pragma: allowlist secret
        mock_settings.gemini_api_key = ""
        mock_settings.embed_base_url = "https://example.com/v1"
        mock_settings.embed_model = "test-embedding-model"
        mock_settings.embed_dims = 3
        mock_settings.embed_batch = 2
        mock_settings.embed_tpm = 1000

        instance = EmbeddingService()

    # Mock the API method so tests never make real network requests.
    instance.client.embeddings.create = AsyncMock()

    yield instance

    # Close the SDK client without making network requests.
    instance.client.close = AsyncMock()


@pytest.fixture
def session():
    """Create a mocked asynchronous SQLAlchemy session."""
    mock_session = MagicMock()
    mock_session.scalar = AsyncMock(return_value=None)
    mock_session.flush = AsyncMock()
    mock_session.add = MagicMock()
    return mock_session


def make_response(vectors):
    """Build a response resembling the OpenAI embeddings API response."""
    return SimpleNamespace(
        data=[
            SimpleNamespace(index=index, embedding=vector)
            for index, vector in enumerate(vectors)
        ]
    )


@pytest.mark.asyncio
async def test_empty_input_returns_empty_list(service, session):
    """Empty input should not call the embedding API."""
    result = await service.embed_texts(session, [])

    assert result == []
    service.client.embeddings.create.assert_not_awaited()
    session.add.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_generates_embeddings_and_caches_results(service, session):
    """New text should generate embeddings and add cache records."""
    service.client.embeddings.create.return_value = make_response(
        [
            [0.1, 0.2, 0.3],
            [0.4, 0.5, 0.6],
        ]
    )

    result = await service.embed_texts(
        session,
        ["first document", "second document"],
    )

    assert result == [
        [0.1, 0.2, 0.3],
        [0.4, 0.5, 0.6],
    ]
    service.client.embeddings.create.assert_awaited_once()
    session.add.assert_any_call(pytest.helpers.anything) if hasattr(
        pytest, "helpers"
    ) else None
    assert session.add.call_count == 2
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_text_reuses_generated_embedding(service, session):
    """Repeated text should only be embedded once."""
    service.client.embeddings.create.return_value = make_response([[0.1, 0.2, 0.3]])

    result = await service.embed_texts(
        session,
        ["same document", "same document"],
    )

    assert result == [
        [0.1, 0.2, 0.3],
        [0.1, 0.2, 0.3],
    ]
    service.client.embeddings.create.assert_awaited_once()
    assert session.add.call_count == 1


@pytest.mark.asyncio
async def test_cached_embedding_skips_api_call(service, session):
    """A cached vector should be returned without an API request."""
    cached_record = SimpleNamespace(embedding=[0.7, 0.8, 0.9])
    session.scalar = AsyncMock(return_value=cached_record)

    result = await service.embed_texts(
        session,
        ["already cached document"],
    )

    assert result == [[0.7, 0.8, 0.9]]
    service.client.embeddings.create.assert_not_awaited()
    session.add.assert_not_called()
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_inputs_are_processed_in_batches(service, session):
    """The service should respect its configured batch size."""
    service.client.embeddings.create.side_effect = [
        make_response(
            [
                [0.1, 0.1, 0.1],
                [0.2, 0.2, 0.2],
            ]
        ),
        make_response([[0.3, 0.3, 0.3]]),
    ]

    result = await service.embed_texts(
        session,
        ["document one", "document two", "document three"],
    )

    assert result == [
        [0.1, 0.1, 0.1],
        [0.2, 0.2, 0.2],
        [0.3, 0.3, 0.3],
    ]
    assert service.client.embeddings.create.await_count == 2
    assert session.add.call_count == 3


@pytest.mark.asyncio
async def test_invalid_embedding_dimensions_raise_error(service, session):
    """Unexpected vector dimensions should raise an error."""
    service.client.embeddings.create.return_value = make_response([[0.1, 0.2]])

    with pytest.raises(
        RuntimeError,
        match="Expected 3 embedding dimensions",
    ):
        await service.embed_texts(session, ["document"])


@pytest.mark.asyncio
async def test_oversized_request_raises_error(service):
    """A request exceeding the token budget should be rejected."""
    service.tokens_per_minute = 2

    with pytest.raises(
        ValueError,
        match="tokens-per-minute limit",
    ):
        await service._wait_for_capacity(3)
