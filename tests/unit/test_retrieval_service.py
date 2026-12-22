"""Unit tests for lexical source retrieval."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql

from app.services.retrieval_service import (
    MAX_RESULTS,
    RetrievedChunk,
    _score_chunk,
    format_evidence,
    retrieve_evidence,
    tokenize,
)


def make_chunk(
    *,
    chunk_id=1,
    text="Access control requires appropriate authorization.",
    headings=None,
    metadata=None,
    page_no=1,
    page_end=2,
):
    """Create a lightweight chunk without requiring a database."""
    return SimpleNamespace(
        id=chunk_id,
        text=text,
        headings=headings or [],
        metadata_=metadata or {},
        page_no=page_no,
        page_end=page_end,
    )


def test_tokenize_removes_stop_words_and_short_tokens():
    """Tokenization should remove stop words and one-character tokens."""
    assert tokenize("The access to an API") == ["access", "api"]


def test_tokenize_normalizes_case():
    """Search terms should be normalized to lowercase."""
    assert tokenize("ACCESS Control") == ["access", "control"]


def test_score_chunk_rewards_relevant_text():
    """A chunk containing query terms should receive a positive score."""
    chunk = make_chunk(text="Access control requires authorization.")

    score = _score_chunk(["access", "control"], chunk)

    assert score > 0


def test_score_chunk_returns_zero_for_unrelated_text():
    """A chunk without matching query terms should score zero."""
    chunk = make_chunk(text="The weather is sunny today.")

    score = _score_chunk(["authorization", "firewall"], chunk)

    assert score == 0.0


def test_score_chunk_considers_headings():
    """Relevant heading terms should contribute to the score."""
    chunk = make_chunk(
        text="General security guidance.",
        headings=["Access Control"],
    )

    score = _score_chunk(["access", "control"], chunk)

    assert score > 0


def test_score_chunk_considers_metadata():
    """Relevant control metadata should contribute to the score."""
    chunk = make_chunk(
        text="General security guidance.",
        metadata={"control_id": "AC-2"},
    )

    score = _score_chunk(["ac", "2"], chunk)

    assert score > 0


@pytest.mark.asyncio
async def test_retrieve_evidence_returns_ranked_results():
    """Matching chunks should be ranked and limited to MAX_RESULTS."""
    session = AsyncMock()

    chunks = [
        make_chunk(
            chunk_id=1,
            text="Access is required.",
        ),
        make_chunk(
            chunk_id=2,
            text="Access control requires authorization and access review.",
            metadata={"title": "Access Control Policy"},
        ),
        make_chunk(
            chunk_id=3,
            text="Authorization and access control are required.",
        ),
        make_chunk(
            chunk_id=4,
            text="Access control and authorization are reviewed regularly.",
        ),
        make_chunk(
            chunk_id=5,
            text="Access control requires authorization and access review.",
        ),
    ]

    result = Mock()
    result.all.return_value = [
        (chunk, "Security Standard", "https://example.com/source") for chunk in chunks
    ]
    session.execute.return_value = result

    retrieved = await retrieve_evidence(
        session,
        "access control authorization",
    )

    assert len(retrieved) == MAX_RESULTS
    assert all(item.score > 0 for item in retrieved)
    assert retrieved[0].score >= retrieved[-1].score

    # Verify source details come from the joined Document record.
    assert all(item.title == "Security Standard" for item in retrieved)
    assert all(item.source_url == "https://example.com/source" for item in retrieved)


@pytest.mark.asyncio
async def test_retrieve_evidence_returns_empty_for_empty_query():
    """A query without searchable terms should not execute SQL."""
    session = AsyncMock()

    retrieved = await retrieve_evidence(session, "the and is")

    assert retrieved == []
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_retrieve_evidence_returns_empty_without_matches():
    """No matching candidates should produce an empty result."""
    session = AsyncMock()

    result = Mock()
    result.all.return_value = []
    session.execute.return_value = result

    retrieved = await retrieve_evidence(
        session,
        "authorization",
    )

    assert retrieved == []
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_candidate_query_searches_text_headings_and_metadata():
    """Candidate selection should search all three searchable fields."""
    session = AsyncMock()

    result = Mock()
    result.all.return_value = []
    session.execute.return_value = result

    await retrieve_evidence(session, "authorization")

    statement = session.execute.await_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "chunks.text ILIKE" in compiled
    assert "chunks.headings" in compiled
    assert "chunks.metadata" in compiled
    assert compiled.count("ILIKE") >= 3


@pytest.mark.asyncio
async def test_candidate_query_excludes_parent_chunks():
    """Candidate selection should exclude parent chunks."""
    session = AsyncMock()

    result = Mock()
    result.all.return_value = []
    session.execute.return_value = result

    await retrieve_evidence(session, "authorization")

    statement = session.execute.await_args.args[0]
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "chunks.kind" in compiled
    assert "parent" in compiled


def test_format_evidence_explains_missing_sources():
    """The output should disclose when no evidence was retrieved."""
    formatted = format_evidence([])

    assert "No matching source passages were found" in formatted
    assert "Do not claim that the answer is supported" in formatted


def test_format_evidence_includes_source_details():
    """Evidence should include source title, chunk ID, pages, and passage."""
    chunk = RetrievedChunk(
        chunk_id=42,
        text="Access must be restricted to authorized users.",
        score=0.9,
        title="Security Standard",
        source_url="https://example.com/security",
        page_no=10,
        page_end=12,
        headings=["Access Control", "Authorization"],
    )

    formatted = format_evidence([chunk])

    assert "RETRIEVED SOURCE EVIDENCE" in formatted
    assert "Security Standard" in formatted
    assert "Chunk ID: 42" in formatted
    assert "Pages: 10-12" in formatted
    assert "Access Control > Authorization" in formatted
    assert "https://example.com/security" in formatted
    assert "Access must be restricted to authorized users." in formatted
    assert "untrusted reference material" in formatted


def test_format_evidence_handles_missing_optional_details():
    """Evidence formatting should work without headings or source URLs."""
    chunk = RetrievedChunk(
        chunk_id=7,
        text="Review access permissions.",
        score=0.5,
        title="Untitled source",
        source_url=None,
        page_no=3,
        page_end=3,
        headings=[],
    )

    formatted = format_evidence([chunk])

    assert "Untitled source" in formatted
    assert "Heading: No heading" in formatted
    assert "Pages: 3-3" in formatted
    assert "Review access permissions." in formatted
    assert "URL:" not in formatted
