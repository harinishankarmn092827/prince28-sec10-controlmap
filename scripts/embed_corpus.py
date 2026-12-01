"""Embed corpus chunks and cache vectors in PostgreSQL."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import time

from sqlalchemy import select

from app.database.connection import AsyncSessionLocal
from controlmap.db.models import Chunk, EmbeddingCache
from controlmap.ingest.embed import ApiEmbedder, cache_counts, embed_chunks


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="Embed database chunks and cache their vectors."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of chunks to process.",
    )
    parser.add_argument(
        "--strategy",
        choices=["fixed", "structure", "all"],
        default="all",
        help="Chunking strategy to process (default: all).",
    )
    return parser.parse_args()


async def main() -> None:
    """Embed selected chunks and report cache statistics."""
    args = parse_args()

    if args.limit is not None and args.limit < 1:
        raise SystemExit("--limit must be a positive integer.")

    started = time.perf_counter()
    embedder = ApiEmbedder()

    try:
        async with AsyncSessionLocal() as session:
            statement = select(Chunk).where(Chunk.kind != "parent").order_by(Chunk.id)

            if args.strategy != "all":
                statement = statement.where(Chunk.strategy == args.strategy)

            if args.limit is not None:
                statement = statement.limit(args.limit)

            chunks = list(await session.scalars(statement))

            if not chunks:
                print("No eligible chunks found.")
                return

            texts = [chunk.text for chunk in chunks]
            unique_hashes = {
                hashlib.sha256(text.encode("utf-8")).hexdigest() for text in texts
            }

            cache_before = await cache_counts(
                session,
                model_name=embedder.model_name,
                dimensions=embedder.dimensions,
            )

            # Count distinct selected texts that already have cached vectors.
            cached_hashes = set(
                await session.scalars(
                    select(EmbeddingCache.content_hash).where(
                        EmbeddingCache.content_hash.in_(unique_hashes),
                        EmbeddingCache.model_name == embedder.model_name,
                        EmbeddingCache.dimensions == embedder.dimensions,
                    )
                )
            )

            missing_unique = unique_hashes - cached_hashes

            print(f"Model: {embedder.model_name}")
            print(f"Dimensions: {embedder.dimensions}")
            print(f"Strategy: {args.strategy}")
            print(f"Chunks selected: {len(chunks)}")
            print(f"Unique texts: {len(unique_hashes)}")
            print(f"Cached unique texts before run: {len(cached_hashes)}")
            print(f"Unique texts requiring embeddings: {len(missing_unique)}")
            print("Generating/reusing embeddings...")

            await embed_chunks(session, texts, embedder)
            await session.commit()

            cache_after = await cache_counts(
                session,
                model_name=embedder.model_name,
                dimensions=embedder.dimensions,
            )

            elapsed = time.perf_counter() - started
            new_vectors = cache_after - cache_before
            cache_hits = len(unique_hashes) - len(missing_unique)

            print("\nEmbedding run complete")
            print("----------------------")
            print(f"Chunks processed: {len(chunks)}")
            print(f"Unique texts: {len(unique_hashes)}")
            print(f"Cache hits: {cache_hits}")
            print(f"Unique texts needing embeddings: {len(missing_unique)}")
            print(f"New cache rows: {new_vectors}")
            print(f"Cache rows for this model before: {cache_before}")
            print(f"Cache rows for this model after: {cache_after}")
            print(f"Elapsed time: {elapsed:.2f} seconds")

    finally:
        await embedder.close()


if __name__ == "__main__":
    asyncio.run(main())
