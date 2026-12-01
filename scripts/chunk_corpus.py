# ruff: noqa: E402
"""Cut every parsed document into chunks using fixed or structure strategy."""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

# Ensure project root is in sys.path.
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
    """Chunk documents that do not yet have the requested strategy."""
    parser = argparse.ArgumentParser(
        description="Chunk document corpus",
    )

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
        "--include-control-records",
        action="store_true",
        help="Include imported framework control records",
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

    if args.tokens <= 0:
        parser.error("--tokens must be greater than zero")

    if args.overlap < 0:
        parser.error("--overlap cannot be negative")

    if args.strategy == "fixed" and args.overlap >= args.tokens:
        parser.error("--overlap must be smaller than --tokens")

    start_time = time.perf_counter()

    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)

        todo_docs = await repo.todo(
            args.strategy,
            rebuild=args.rebuild,
            include_control_records=args.include_control_records,
        )

        if not todo_docs:
            print("Nothing to do.")
            return

        total_chunks = 0
        processed_docs = 0
        skipped_docs = 0

        for doc in todo_docs:
            pages = await repo.pages(doc.id)

            if not pages:
                print(f"Skipping document {doc.id} ({doc.title}): no pages found.")
                skipped_docs += 1
                continue

            pieces = chunk_pages(
                pages,
                strategy=args.strategy,
                max_tokens=args.tokens,
                overlap=args.overlap,
            )

            if not pieces:
                print(
                    f"Skipping document {doc.id} ({doc.title}): "
                    "chunker produced no chunks."
                )
                skipped_docs += 1
                continue

            count = await repo.replace(
                doc,
                args.strategy,
                pieces,
            )

            total_chunks += count
            processed_docs += 1

            print(
                f"Processed document {doc.id}: {doc.title} -> {count} non-parent chunks"
            )

        elapsed = time.perf_counter() - start_time

        print("\n=== Chunking summary ===")
        print(f"Strategy: {args.strategy}")
        print(f"Control records included: {args.include_control_records}")
        print(f"Documents selected: {len(todo_docs)}")
        print(f"Documents processed: {processed_docs}")
        print(f"Documents skipped: {skipped_docs}")
        print(f"Non-parent chunks created: {total_chunks}")
        print(f"Elapsed time: {elapsed:.1f} seconds")


if __name__ == "__main__":
    asyncio.run(main())
