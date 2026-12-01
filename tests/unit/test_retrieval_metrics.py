"""Tests for retrieval evaluation metrics."""

import pytest

from app.evaluation.retrieval_metrics import (
    hit_at_k,
    mean_hit_at_k,
    mean_reciprocal_rank,
    reciprocal_rank,
)


def test_hit_at_k_finds_relevant_result():
    """A relevant result within the cutoff counts as a hit."""
    assert hit_at_k(["a", "b", "c"], {"c"}, k=3) == 1.0


def test_hit_at_k_ignores_results_beyond_cutoff():
    """A relevant result outside the cutoff does not count as a hit."""
    assert hit_at_k(["a", "b", "c"], {"c"}, k=2) == 0.0


def test_hit_at_k_returns_zero_when_no_result_is_relevant():
    """No relevant result means no hit."""
    assert hit_at_k(["a", "b"], {"c"}, k=5) == 0.0


def test_hit_at_k_rejects_invalid_cutoff():
    """The cutoff must be positive."""
    with pytest.raises(ValueError, match="k must be at least 1"):
        hit_at_k(["a"], {"a"}, k=0)


def test_hit_at_k_rejects_empty_relevance_set():
    """Evaluation queries must have known relevant results."""
    with pytest.raises(ValueError, match="must not be empty"):
        hit_at_k(["a"], set())


def test_reciprocal_rank_uses_first_relevant_position():
    """The reciprocal rank uses the first relevant result."""
    assert reciprocal_rank(["a", "b", "c"], {"b", "c"}) == 0.5


def test_reciprocal_rank_returns_zero_when_no_match():
    """Queries without a relevant result receive zero."""
    assert reciprocal_rank(["a", "b"], {"c"}) == 0.0


def test_mean_reciprocal_rank():
    """MRR averages reciprocal ranks across queries."""
    results = [
        ["a", "b"],
        ["c", "d"],
        ["e", "f"],
    ]
    relevant = [
        {"b"},
        {"x"},
        {"e"},
    ]

    assert mean_reciprocal_rank(results, relevant) == pytest.approx(
        (0.5 + 0.0 + 1.0) / 3
    )


def test_mean_hit_at_k():
    """Mean Hit@k measures the fraction of queries with a hit."""
    results = [
        ["a", "b"],
        ["c", "d"],
        ["e", "f"],
    ]
    relevant = [
        {"b"},
        {"x"},
        {"e"},
    ]

    assert mean_hit_at_k(results, relevant, k=2) == pytest.approx(2 / 3)


def test_mean_reciprocal_rank_rejects_mismatched_inputs():
    """Every query must have a corresponding relevance set."""
    with pytest.raises(ValueError, match="exactly one"):
        mean_reciprocal_rank([["a"]], [])


def test_empty_evaluation_returns_zero():
    """An empty evaluation dataset produces zero rather than a division error."""
    assert mean_reciprocal_rank([], []) == 0.0
    assert mean_hit_at_k([], []) == 0.0
