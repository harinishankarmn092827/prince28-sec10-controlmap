"""Integration tests for chunk persistence and repository queries."""

import pytest
from sqlalchemy import select

from controlmap.db.chunks import ChunkRepository
from controlmap.db.models import Chunk, Document, Page
from controlmap.ingest.chunk import Piece


@pytest.mark.asyncio
async def test_replace_chunks_stores_and_replaces(test_session_factory):
    """replace() swaps chunks of a strategy cleanly in one transaction."""
    async with test_session_factory() as session:
        doc = Document(
            title="Test Framework Doc",
            doc_type="framework",
            sha256="test-sha-replace-12345",
            document_metadata={"framework": "NIST CSF 2.0"},
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)

        page1 = Page(
            doc_id=doc.id,
            page_no=1,
            text="Page 1 content text.",
            headings=["Section 1"],
        )
        session.add(page1)
        await session.commit()

        repo = ChunkRepository(session)
        pieces = [
            Piece(
                ordinal=0,
                kind="text",
                text="Chunk one",
                page_no=1,
                page_end=1,
                headings=["Section 1"],
            ),
            Piece(
                ordinal=1,
                kind="text",
                text="Chunk two",
                page_no=1,
                page_end=1,
                headings=["Section 1"],
            ),
        ]

        count = await repo.replace(doc, "structure", pieces)
        assert count == 2

        chunks = (
            await session.scalars(
                select(Chunk).where(
                    Chunk.document_id == doc.id,
                    Chunk.strategy == "structure",
                )
            )
        ).all()
        assert len(chunks) == 2

        # Replacing again does not duplicate
        pieces_new = [
            Piece(
                ordinal=0,
                kind="text",
                text="Replacement chunk",
                page_no=1,
                page_end=1,
                headings=["Section 1"],
            ),
        ]
        count2 = await repo.replace(doc, "structure", pieces_new)
        assert count2 == 1

        chunks_after = (
            await session.scalars(
                select(Chunk).where(
                    Chunk.document_id == doc.id,
                    Chunk.strategy == "structure",
                )
            )
        ).all()
        assert len(chunks_after) == 1
        assert chunks_after[0].text == "Replacement chunk"


@pytest.mark.asyncio
async def test_parent_child_relationship(test_session_factory):
    """Parent chunks get their IDs first and children point to parent_id."""
    async with test_session_factory() as session:
        doc = Document(
            title="Test Parent Doc",
            doc_type="framework",
            sha256="test-sha-parent-67890",
            document_metadata={"framework": "SEBI CSCRF"},
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)

        repo = ChunkRepository(session)
        pieces = [
            Piece(
                ordinal=0,
                kind="parent",
                text="Parent section summary text",
                page_no=1,
                page_end=2,
                headings=["Gov"],
            ),
            Piece(
                ordinal=1,
                kind="text",
                text="Child 1",
                page_no=1,
                page_end=1,
                headings=["Gov"],
                parent=0,
            ),
            Piece(
                ordinal=2,
                kind="text",
                text="Child 2",
                page_no=2,
                page_end=2,
                headings=["Gov"],
                parent=0,
            ),
        ]

        stored = await repo.replace(doc, "structure", pieces)
        assert stored == 2  # non-parent count

        parent = await session.scalar(
            select(Chunk).where(Chunk.document_id == doc.id, Chunk.kind == "parent")
        )
        assert parent is not None

        children = (
            await session.scalars(
                select(Chunk)
                .where(Chunk.document_id == doc.id, Chunk.kind != "parent")
                .order_by(Chunk.ordinal)
            )
        ).all()
        assert len(children) == 2
        for child in children:
            assert child.parent_id == parent.id


@pytest.mark.asyncio
async def test_exists_and_todo(test_session_factory):
    """exists() checks strategy chunks and todo() filters out completed docs."""
    async with test_session_factory() as session:
        doc = Document(
            title="Test Todo Doc",
            doc_type="framework",
            sha256="test-sha-todo-112233",
            document_metadata={"framework": "NIST SP 800-53"},
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)

        repo = ChunkRepository(session)
        assert await repo.exists(doc.id, "structure") is False

        todo_before = await repo.todo("structure")
        assert any(d.id == doc.id for d in todo_before)

        pieces = [
            Piece(
                ordinal=0,
                kind="text",
                text="Content",
                page_no=1,
                page_end=1,
                headings=[],
            ),
        ]
        await repo.replace(doc, "structure", pieces)

        assert await repo.exists(doc.id, "structure") is True

        todo_after = await repo.todo("structure")
        assert not any(d.id == doc.id for d in todo_after)

        todo_rebuild = await repo.todo("structure", rebuild=True)
        assert any(d.id == doc.id for d in todo_rebuild)


@pytest.mark.asyncio
async def test_stats_and_sample(test_session_factory):
    """stats() aggregates token metrics and sample() retrieves chunk metadata."""
    async with test_session_factory() as session:
        doc = Document(
            title="Test Stats Doc",
            doc_type="standard",
            sha256="test-sha-stats-445566",
            document_metadata={"framework": "NIST CSF"},
        )
        session.add(doc)
        await session.commit()
        await session.refresh(doc)

        repo = ChunkRepository(session)
        pieces = [
            Piece(
                ordinal=0,
                kind="text",
                text="A chunk of moderate size for testing stats.",
                page_no=1,
                page_end=1,
                headings=["H1"],
            ),
        ]
        await repo.replace(doc, "fixed", pieces)

        stats = await repo.stats("fixed", limit_tokens=400)
        assert stats["strategy"] == "fixed"
        assert stats["chunks"] >= 1
        assert stats["documents"] >= 1
        assert len(stats["histogram"]) == 8

        samples = await repo.sample("fixed", count=1, seed=42)
        assert len(samples) == 1
        assert samples[0]["document"] == "Test Stats Doc"
        assert "headings" in samples[0]
        assert "tokens" in samples[0]
