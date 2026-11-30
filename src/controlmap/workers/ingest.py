"""Background ingest worker module."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.workers.ingest_worker import WorkerSettings, process_ingest_item
from controlmap.db.chunks import ChunkRepository
from controlmap.db.models import Document, IngestItem
from controlmap.ingest.chunk import chunk_pages

logger = logging.getLogger("controlmap.worker")


class Permanent(Exception):
    """Document will never work, however often we try: no retry, straight to failed."""


async def process(
    ctx: dict[str, Any],
    session: AsyncSession,
    item: IngestItem,
) -> tuple[str, int]:
    """Process one ingestion item and ensure its chunks are stored."""
    repo = ChunkRepository(session)
    if item.document_id:
        doc = await session.get(Document, item.document_id)
        if doc and not await repo.exists(doc.id, settings.chunk_strategy):
            pages_data = await repo.pages(doc.id)
            if pages_data:
                pieces = chunk_pages(
                    pages_data,
                    strategy=settings.chunk_strategy,
                    max_tokens=settings.chunk_tokens,
                    overlap=settings.chunk_overlap,
                )
                await repo.replace(doc, settings.chunk_strategy, pieces)
        return "done", len(pages_data) if doc else 0
    return "done", 0


__all__ = [
    "Permanent",
    "WorkerSettings",
    "process",
    "process_ingest_item",
]
