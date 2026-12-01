"""Integration tests for embedding chunks during document ingestion."""

import hashlib

import pytest
from sqlalchemy import select

from app.database.models import Document as DocumentRecord
from app.database.models import EmbeddingCache
from app.workers.ingest_worker import embed_document_chunks
from controlmap.db.chunks import ChunkRepository
from controlmap.db.models import Chunk, Page
from controlmap.ingest.chunk import chunk_pages
from controlmap.ingest.embed import FakeEmbedder


@pytest.mark.asyncio
async def test_embed_document_chunks_persists_cached_vectors(
    test_session_factory,
):
    """Embedding chunks should populate the cache and reuse cached vectors."""
    async with test_session_factory() as session:
        document = DocumentRecord(
            title="Worker Embedding Integration Test",
            doc_type="framework",
            sha256=hashlib.sha256(
                b"worker-embedding-integration-test-document"
            ).hexdigest(),
            document_metadata={"framework": "Worker Embedding Test"},
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)

        session.add(
            Page(
                doc_id=document.id,
                page_no=1,
                text=(
                    "Worker integration test: access control policies "
                    "must be documented and reviewed regularly."
                ),
                headings=["Access Control"],
            )
        )
        await session.commit()

        repository = ChunkRepository(session)
        pages = await repository.pages(document.id)

        pieces = chunk_pages(
            pages,
            strategy="fixed",
            max_tokens=100,
            overlap=0,
        )

        await repository.replace(document, "fixed", pieces)

        result = await session.scalars(
            select(Chunk)
            .where(
                Chunk.document_id == document.id,
                Chunk.strategy == "fixed",
                Chunk.kind != "parent",
            )
            .order_by(Chunk.ordinal)
        )
        chunks = list(result)

        assert chunks, "The test document should produce at least one chunk."

        embedder = FakeEmbedder(dimensions=8)

        embedded_count = await embed_document_chunks(
            session,
            document.id,
            "fixed",
            embedder,
        )

        assert embedded_count == len(chunks)
        assert embedder.calls == 1

        expected_hashes = {
            hashlib.sha256(chunk.text.encode("utf-8")).hexdigest() for chunk in chunks
        }

        cached_hashes = set(
            (
                await session.scalars(
                    select(EmbeddingCache.content_hash).where(
                        EmbeddingCache.content_hash.in_(expected_hashes),
                        EmbeddingCache.model_name == embedder.model_name,
                        EmbeddingCache.dimensions == embedder.dimensions,
                    )
                )
            ).all()
        )

        assert cached_hashes == expected_hashes

        calls_before = embedder.calls

        second_count = await embed_document_chunks(
            session,
            document.id,
            "fixed",
            embedder,
        )

        assert second_count == len(chunks)
        assert embedder.calls == calls_before


@pytest.mark.asyncio
async def test_embed_document_chunks_skips_empty_documents(
    test_session_factory,
):
    """Documents without chunks should not call the embedding provider."""
    async with test_session_factory() as session:
        document = DocumentRecord(
            title="Empty Worker Embedding Test",
            doc_type="framework",
            sha256=hashlib.sha256(b"empty-worker-embedding-test-document").hexdigest(),
            document_metadata={"framework": "Empty Worker Embedding Test"},
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)

        embedder = FakeEmbedder(dimensions=8)

        embedded_count = await embed_document_chunks(
            session,
            document.id,
            "fixed",
            embedder,
        )

        assert embedded_count == 0
        assert embedder.calls == 0
