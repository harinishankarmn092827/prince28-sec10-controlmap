"""Run a reproducible lexical retrieval evaluation on sample controls."""

import json
import re
from pathlib import Path
from typing import Any

from app.evaluation.retrieval_metrics import (
    mean_hit_at_k,
    mean_reciprocal_rank,
)

BASE_DIR = Path(__file__).resolve().parents[2]
CONTROLS_PATH = BASE_DIR / "app" / "data" / "sample_records.json"
QUERIES_PATH = BASE_DIR / "app" / "evaluation" / "retrieval_queries.json"
RESULTS_PATH = BASE_DIR / "app" / "evaluation" / "retrieval_eval_results.json"

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "by",
    "cover",
    "covers",
    "for",
    "help",
    "helps",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "which",
    "with",
    "address",
    "addresses",
    "support",
    "supports",
}


def tokenize(text: str) -> set[str]:
    """Normalize text into searchable terms."""
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return {
        word[:-1] if len(word) > 4 and word.endswith("s") else word
        for word in words
        if word not in STOP_WORDS
    }


def rank_controls(
    query: str,
    controls: list[dict[str, Any]],
) -> list[str]:
    """Rank controls by weighted lexical overlap with the query."""
    query_terms = tokenize(query)
    scored: list[tuple[int, int, str]] = []

    for position, control in enumerate(controls):
        title_terms = tokenize(control.get("title", ""))
        family_terms = tokenize(control.get("function_or_family", ""))
        framework_terms = tokenize(control.get("framework", ""))
        category_terms = tokenize(control.get("applies_to_category", ""))
        id_terms = tokenize(control.get("control_id", ""))

        score = (
            3 * len(query_terms & title_terms)
            + 2 * len(query_terms & family_terms)
            + len(query_terms & framework_terms)
            + len(query_terms & category_terms)
            + 2 * len(query_terms & id_terms)
        )

        scored.append((score, -position, control["control_id"]))

    scored.sort(reverse=True)

    return [control_id for score, _, control_id in scored if score > 0]


def run_evaluation() -> dict[str, Any]:
    """Evaluate the lexical baseline and return metrics and per-query results."""
    controls = json.loads(CONTROLS_PATH.read_text(encoding="utf-8"))
    queries = json.loads(QUERIES_PATH.read_text(encoding="utf-8-sig"))

    if not controls:
        raise ValueError("The control dataset is empty.")

    if not queries:
        raise ValueError("The evaluation query dataset is empty.")

    known_ids = {control["control_id"] for control in controls}

    for item in queries:
        unknown_ids = set(item["relevant_control_ids"]) - known_ids
        if unknown_ids:
            raise ValueError(
                f"{item['query_id']} contains unknown control IDs: "
                f"{sorted(unknown_ids)}"
            )

    ranked_sets: list[list[str]] = []
    relevance_sets: list[set[str]] = []
    details: list[dict[str, Any]] = []

    for item in queries:
        ranked = rank_controls(item["query"], controls)
        relevant = set(item["relevant_control_ids"])

        ranked_sets.append(ranked)
        relevance_sets.append(relevant)

        details.append(
            {
                "query_id": item["query_id"],
                "query": item["query"],
                "relevant_control_ids": sorted(relevant),
                "top_5": ranked[:5],
                "hit_at_5": float(bool(set(ranked[:5]) & relevant)),
            }
        )

    results = {
        "retrieval_method": "weighted_lexical_overlap",
        "control_count": len(controls),
        "query_count": len(queries),
        "hit_at_5": mean_hit_at_k(ranked_sets, relevance_sets, k=5),
        "mean_reciprocal_rank": mean_reciprocal_rank(
            ranked_sets,
            relevance_sets,
        ),
        "queries": details,
        "limitations": [
            "This is a lexical baseline, not embedding-based semantic retrieval.",
            "Results apply only to the supplied sample control records.",
            "Relevance labels are manually specified and should be reviewed.",
        ],
    }

    RESULTS_PATH.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    return results


def main() -> None:
    """Print evaluation metrics and the location of the results file."""
    results = run_evaluation()

    print("Retrieval evaluation complete")
    print(f"Method: {results['retrieval_method']}")
    print(f"Controls: {results['control_count']}")
    print(f"Queries: {results['query_count']}")
    print(f"Hit@5: {results['hit_at_5']:.3f}")
    print(f"MRR: {results['mean_reciprocal_rank']:.3f}")
    print(f"Results saved to: {RESULTS_PATH}")


if __name__ == "__main__":
    main()
