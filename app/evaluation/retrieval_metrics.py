"""Metrics for evaluating ranked retrieval results."""

from collections.abc import Sequence


def hit_at_k(
    ranked_results: Sequence[str],
    relevant_ids: set[str],
    k: int = 5,
) -> float:
    """Return 1.0 when a relevant result appears in the top k, otherwise 0.0."""
    if k < 1:
        raise ValueError("k must be at least 1")

    if not relevant_ids:
        raise ValueError("relevant_ids must not be empty")

    return float(any(result in relevant_ids for result in ranked_results[:k]))


def reciprocal_rank(
    ranked_results: Sequence[str],
    relevant_ids: set[str],
) -> float:
    """Return the reciprocal rank of the first relevant result."""
    if not relevant_ids:
        raise ValueError("relevant_ids must not be empty")

    for rank, result in enumerate(ranked_results, start=1):
        if result in relevant_ids:
            return 1.0 / rank

    return 0.0


def mean_reciprocal_rank(
    result_sets: Sequence[Sequence[str]],
    relevance_sets: Sequence[set[str]],
) -> float:
    """Return MRR across multiple queries."""
    if len(result_sets) != len(relevance_sets):
        raise ValueError("Each query must have exactly one corresponding relevance set")

    if not result_sets:
        return 0.0

    scores = [
        reciprocal_rank(results, relevant)
        for results, relevant in zip(
            result_sets,
            relevance_sets,
            strict=True,
        )
    ]

    return sum(scores) / len(scores)


def mean_hit_at_k(
    result_sets: Sequence[Sequence[str]],
    relevance_sets: Sequence[set[str]],
    k: int = 5,
) -> float:
    """Return the proportion of queries with a relevant result in the top k."""
    if len(result_sets) != len(relevance_sets):
        raise ValueError("Each query must have exactly one corresponding relevance set")

    if not result_sets:
        return 0.0

    scores = [
        hit_at_k(results, relevant, k)
        for results, relevant in zip(
            result_sets,
            relevance_sets,
            strict=True,
        )
    ]

    return sum(scores) / len(scores)
