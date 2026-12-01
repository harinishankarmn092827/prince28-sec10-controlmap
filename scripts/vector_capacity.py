"""Estimate raw embedding-vector storage requirements."""

from __future__ import annotations

import argparse


def estimate_capacity(
    chunks: int,
    dimensions: int = 768,
    bytes_per_dimension: int = 4,
) -> dict[str, float | int]:
    """Estimate raw vector payload size, excluding database overhead."""
    if chunks < 0:
        raise ValueError("chunks cannot be negative")
    if dimensions < 1:
        raise ValueError("dimensions must be positive")
    if bytes_per_dimension < 1:
        raise ValueError("bytes_per_dimension must be positive")

    total_bytes = chunks * dimensions * bytes_per_dimension

    return {
        "chunks": chunks,
        "dimensions": dimensions,
        "bytes_per_dimension": bytes_per_dimension,
        "total_bytes": total_bytes,
        "total_mb": total_bytes / (1024**2),
        "total_gb": total_bytes / (1024**3),
    }


def main() -> None:
    """Parse arguments and print the capacity estimate."""
    parser = argparse.ArgumentParser(
        description="Estimate raw storage for embedding vectors."
    )
    parser.add_argument(
        "--chunks",
        type=int,
        required=True,
        help="Number of vectors to store.",
    )
    parser.add_argument(
        "--dimensions",
        type=int,
        default=768,
        help="Dimensions per vector (default: 768).",
    )
    parser.add_argument(
        "--bytes-per-dimension",
        type=int,
        default=4,
        help="Bytes per vector component (default: 4).",
    )
    args = parser.parse_args()

    try:
        result = estimate_capacity(
            chunks=args.chunks,
            dimensions=args.dimensions,
            bytes_per_dimension=args.bytes_per_dimension,
        )
    except ValueError as exc:
        parser.error(str(exc))

    print("Vector Capacity Estimate")
    print("========================")
    print(f"Chunks: {result['chunks']:,}")
    print(f"Dimensions: {result['dimensions']:,}")
    print(f"Bytes per dimension: {result['bytes_per_dimension']}")
    print(f"Raw payload: {result['total_bytes']:,} bytes")
    print(f"Raw payload: {result['total_mb']:.2f} MiB")
    print(f"Raw payload: {result['total_gb']:.4f} GiB")
    print()
    print("Note: excludes indexes, row overhead, metadata, and other DB usage.")


if __name__ == "__main__":
    main()
