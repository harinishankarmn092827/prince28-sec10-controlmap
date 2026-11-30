# ruff: noqa: E402
"""Cut every parsed document into chunks using fixed or structure strategy."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from app.core.config import settings
from app.database.connection import AsyncSessionLocal
from controlmap.db.chunks import ChunkRepository
from controlmap.ingest.chunk import chunk_pages


async def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk document corpus")
    parser.add_argument(
        "--strategy",
        choices=["structure", "fixed"],
        default="structure",
        help="Chunking strategy (default: structure)",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild all chunks even if they already exist",
    )
    parser.add_argument(
        "--tokens",
        type=int,
        default=settings.chunk_tokens,
        help="Maximum tokens per chunk (default from config)",
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=settings.chunk_overlap,
        help="Overlap tokens for fixed strategy (default from config)",
    )
    args = parser.parse_args()

    start_time = time.perf_counter()

    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)
        todo_docs = await repo.todo(args.strategy, rebuild=args.rebuild)

        if not todo_docs:
            print("Nothing to do.")
            return

        total_chunks = 0
        for doc in todo_docs:
            pages = await repo.pages(doc.id)
            if not pages:
                continue
            pieces = chunk_pages(
                pages,
                strategy=args.strategy,
                max_tokens=args.tokens,
                overlap=args.overlap,
            )
            count = await repo.replace(doc, args.strategy, pieces)
            total_chunks += count

        elapsed = time.perf_counter() - start_time
        print(
            f"{args.strategy}: {len(todo_docs)} document(s) -> "
            f"{total_chunks} chunk(s) in {elapsed:.1f} s"
        )


if __name__ == "__main__":
    asyncio.run(main())
