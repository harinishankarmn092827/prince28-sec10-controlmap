"""Compare embedding providers without requiring paid API calls by default."""

from __future__ import annotations

import argparse
import asyncio
import time

from controlmap.ingest.embed import (
    ApiEmbedder,
    FakeEmbedder,
    LocalEmbedder,
    cosine_similarity,
    normalize_vector,
)

SAMPLE_TEXTS = [
    "Maintain an inventory of organizational assets.",
    "Manage user accounts and enforce access permissions.",
    "Monitor network activity to detect cybersecurity threats.",
]


async def benchmark_provider(name: str, embedder: object) -> dict[str, object]:
    """Measure provider execution time and basic vector properties."""
    started = time.perf_counter()

    try:
        vectors = await embedder.embed(SAMPLE_TEXTS)  # type: ignore[attr-defined]
        elapsed = time.perf_counter() - started

        if len(vectors) != len(SAMPLE_TEXTS):
            raise RuntimeError("Provider returned an unexpected vector count.")

        normalized = [normalize_vector(vector) for vector in vectors]
        dimensions = {len(vector) for vector in normalized}

        if len(dimensions) != 1:
            raise RuntimeError("Provider returned inconsistent dimensions.")

        return {
            "provider": name,
            "model": embedder.model_name,  # type: ignore[attr-defined]
            "dimensions": dimensions.pop(),
            "texts": len(vectors),
            "elapsed_seconds": elapsed,
            "valid": True,
            "similarity_1_2": cosine_similarity(normalized[0], normalized[1]),
            "similarity_1_3": cosine_similarity(normalized[0], normalized[2]),
        }
    finally:
        await embedder.close()  # type: ignore[attr-defined]


async def main() -> None:
    """Run local comparisons and optionally include the configured API."""
    parser = argparse.ArgumentParser(
        description="Compare embedding providers using three sample texts."
    )
    parser.add_argument(
        "--include-api",
        action="store_true",
        help="Explicitly call the configured embedding API; usage may incur cost.",
    )
    args = parser.parse_args()

    providers = [
        ("fake", FakeEmbedder(dimensions=16)),
        ("local", LocalEmbedder(dimensions=16)),
    ]

    if args.include_api:
        providers.append(("api", ApiEmbedder()))

    print("Embedding Provider Comparison")
    print("=============================")
    print(f"Sample texts: {len(SAMPLE_TEXTS)}")
    print(f"Paid API enabled: {args.include_api}")
    print()

    for name, embedder in providers:
        result = await benchmark_provider(name, embedder)
        print(f"Provider: {result['provider']}")
        print(f"Model: {result['model']}")
        print(f"Dimensions: {result['dimensions']}")
        print(f"Texts processed: {result['texts']}")
        print(f"Elapsed: {result['elapsed_seconds']:.6f} seconds")
        print(f"Valid vectors: {result['valid']}")
        print(f"Similarity (text 1 vs 2): {result['similarity_1_2']:.4f}")
        print(f"Similarity (text 1 vs 3): {result['similarity_1_3']:.4f}")
        print()


if __name__ == "__main__":
    asyncio.run(main())
