# ruff: noqa: E402
"""Measure chunk statistics across strategies and inspect sample spot checks."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from app.core.config import settings
from app.database.connection import AsyncSessionLocal
from controlmap.db.chunks import BUCKETS, ChunkRepository

NOTES_FILE = PROJECT_ROOT / "NOTES.md"

START_MARKER = "<!-- chunks:start -->"
END_MARKER = "<!-- chunks:end -->"


def format_markdown_table(stats_list: list[dict]) -> str:
    """Build markdown comparison table for chunk statistics."""
    lines = [
        (
            "| Strategy | Documents | Chunks | Parents | Tokens | Min | P10 | "
            "Median | P90 | Max | Tiny (<20) | Over (>400) | "
            "Duplicates | Biggest Document |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in stats_list:
        lines.append(
            f"| {s['strategy']} | {s['documents']} | {s['chunks']} | {s['parents']} | "
            f"{s['tokens']:,} | {s['min']} | {s['p10']} | {s['median']} | "
            f"{s['p90']} | {s['max']} | {s['tiny']} | {s['over']} | "
            f"{s['duplicates']} | {s['biggest']} |"
        )

    # Add histogram section
    bucket_labels = [
        f"{low}-{high}" for low, high in zip(BUCKETS, BUCKETS[1:], strict=False)
    ] + [f">{BUCKETS[-1]}"]

    lines.append("\n#### Token Size Histogram\n")
    header = "| Strategy | " + " | ".join(bucket_labels) + " |"
    sep = "|---|" + "|".join("---" for _ in bucket_labels) + "|"
    lines.append(header)
    lines.append(sep)

    for s in stats_list:
        counts = " | ".join(str(c) for c in s["histogram"])
        lines.append(f"| {s['strategy']} | {counts} |")

    return "\n".join(lines)


def update_notes_file(table_markdown: str) -> None:
    """Write or replace the chunks table between markers in NOTES.md."""
    if not NOTES_FILE.exists():
        return

    content = NOTES_FILE.read_text(encoding="utf-8")
    block = f"{START_MARKER}\n\n{table_markdown}\n\n{END_MARKER}"

    if START_MARKER in content and END_MARKER in content:
        before = content.split(START_MARKER)[0]
        after = content.split(END_MARKER)[1]
        new_content = f"{before}{block}{after}"
    else:
        new_content = f"{content.rstrip()}\n\n### Chunks measurement\n\n{block}\n"

    NOTES_FILE.write_text(new_content, encoding="utf-8")
    print("Written to NOTES.md between the chunks markers.")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk statistics and spot checks")
    parser.add_argument(
        "--spot",
        type=int,
        default=0,
        help="Number of random spot-check chunks to display",
    )
    parser.add_argument(
        "--strategy",
        choices=["structure", "fixed"],
        default="structure",
        help="Strategy for spot checks (default: structure)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=11,
        help="Random seed for repeatable spot checks (default: 11)",
    )
    parser.add_argument(
        "--tokens",
        type=int,
        default=settings.chunk_tokens,
        help="Maximum chunk tokens limit",
    )
    args = parser.parse_args()

    async with AsyncSessionLocal() as session:
        repo = ChunkRepository(session)

        if args.spot > 0:
            samples = await repo.sample(args.strategy, args.spot, args.seed)
            print(
                f"\nSpot checks ({len(samples)} chunks, "
                f"strategy={args.strategy}, seed={args.seed}):\n"
            )
            for i, chunk in enumerate(samples, 1):
                headings = (
                    " > ".join(chunk["headings"]) if chunk["headings"] else "(none)"
                )
                print(f"--- Spot #{i} (ID: {chunk['id']}) ---")
                print(f"Document: {chunk['document']}")
                print(f"Page: {chunk['page']} | Headings: {headings}")
                print(f"Kind: {chunk['kind']} | Tokens: {chunk['tokens']}")
                preview = chunk["text"][:300].replace("\n", " ")
                print(f"Text: {preview}...\n")
            return

        # Measure both strategies
        struct_stats = await repo.stats("structure", args.tokens)
        fixed_stats = await repo.stats("fixed", args.tokens)

        stats_list = [struct_stats, fixed_stats]
        table_md = format_markdown_table(stats_list)

        print("\n" + table_md + "\n")
        update_notes_file(table_md)


if __name__ == "__main__":
    asyncio.run(main())
