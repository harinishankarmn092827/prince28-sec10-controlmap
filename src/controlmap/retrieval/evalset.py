"""Load and validate the retrieval evaluation dataset."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_EVALSET = Path("eval/retrieval_set.jsonl")


@dataclass(frozen=True)
class EvaluationQuery:
    """A retrieval query with its expected relevant control IDs."""

    query_id: str
    query: str
    relevant_control_ids: tuple[str, ...]
    rationale: str = ""


def load_evalset(
    path: str | Path = DEFAULT_EVALSET,
) -> list[EvaluationQuery]:
    """Load JSONL evaluation records and validate their required fields."""
    eval_path = Path(path)

    if not eval_path.is_file():
        raise FileNotFoundError(f"Evaluation dataset not found: {eval_path}")

    records: list[EvaluationQuery] = []
    seen_ids: set[str] = set()

    with eval_path.open(encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"Invalid JSON on line {line_number} of {eval_path}"
                ) from exc

            if not isinstance(data, dict):
                raise ValueError(f"Line {line_number} must contain a JSON object.")

            query_id = data.get("query_id")
            query = data.get("query")
            relevant_ids = data.get("relevant_control_ids")
            rationale = data.get("rationale", "")

            if not isinstance(query_id, str) or not query_id.strip():
                raise ValueError(f"Line {line_number} requires a non-empty query_id.")

            if query_id in seen_ids:
                raise ValueError(f"Duplicate query_id: {query_id}")

            if not isinstance(query, str) or not query.strip():
                raise ValueError(f"Query {query_id} requires a non-empty query.")

            if (
                not isinstance(relevant_ids, list)
                or not relevant_ids
                or any(
                    not isinstance(control_id, str) or not control_id.strip()
                    for control_id in relevant_ids
                )
            ):
                raise ValueError(
                    f"Query {query_id} requires non-empty relevant control IDs."
                )

            if not isinstance(rationale, str):
                raise ValueError(f"Query {query_id} rationale must be a string.")

            seen_ids.add(query_id)
            records.append(
                EvaluationQuery(
                    query_id=query_id,
                    query=query.strip(),
                    relevant_control_ids=tuple(relevant_ids),
                    rationale=rationale,
                )
            )

    if not records:
        raise ValueError(f"Evaluation dataset is empty: {eval_path}")

    return records
