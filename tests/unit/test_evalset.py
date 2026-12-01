import json

import pytest

from controlmap.retrieval.evalset import EvaluationQuery, load_evalset


def write_jsonl(path, records):
    path.write_text(
        "\n".join(json.dumps(record) for record in records),
        encoding="utf-8",
    )
    return path


def valid_record(**overrides):
    record = {
        "query_id": "Q01",
        "query": "Which control covers asset inventory?",
        "relevant_control_ids": ["ID.AM-01"],
        "rationale": "Directly concerns asset inventory.",
    }
    record.update(overrides)
    return record


def test_load_evalset_reads_valid_records(tmp_path):
    path = write_jsonl(
        tmp_path / "queries.jsonl",
        [
            valid_record(),
            valid_record(
                query_id="Q02",
                query="Which control covers access permissions?",
                relevant_control_ids=["PR.AA-01"],
            ),
        ],
    )

    result = load_evalset(path)

    assert len(result) == 2
    assert result[0] == EvaluationQuery(
        query_id="Q01",
        query="Which control covers asset inventory?",
        relevant_control_ids=("ID.AM-01",),
        rationale="Directly concerns asset inventory.",
    )
    assert result[1].query_id == "Q02"
    assert result[1].relevant_control_ids == ("PR.AA-01",)


def test_load_evalset_skips_blank_lines(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text(
        json.dumps(valid_record()) + "\n\n",
        encoding="utf-8",
    )

    assert len(load_evalset(path)) == 1


def test_load_evalset_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_evalset(tmp_path / "missing.jsonl")


def test_load_evalset_rejects_invalid_json(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text("{invalid json}\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Invalid JSON on line 1"):
        load_evalset(path)


def test_load_evalset_rejects_non_object_record(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")

    with pytest.raises(ValueError, match="must contain a JSON object"):
        load_evalset(path)


def test_load_evalset_rejects_duplicate_query_ids(tmp_path):
    path = write_jsonl(
        tmp_path / "queries.jsonl",
        [valid_record(), valid_record()],
    )

    with pytest.raises(ValueError, match="Duplicate query_id: Q01"):
        load_evalset(path)


@pytest.mark.parametrize(
    "overrides",
    [
        {"query_id": ""},
        {"query": ""},
        {"relevant_control_ids": []},
        {"relevant_control_ids": [""]},
        {"relevant_control_ids": [123]},
        {"rationale": 123},
    ],
)
def test_load_evalset_rejects_invalid_fields(tmp_path, overrides):
    path = write_jsonl(
        tmp_path / "queries.jsonl",
        [valid_record(**overrides)],
    )

    with pytest.raises(ValueError):
        load_evalset(path)


def test_load_evalset_rejects_empty_dataset(tmp_path):
    path = tmp_path / "queries.jsonl"
    path.write_text("\n  \n", encoding="utf-8")

    with pytest.raises(ValueError, match="Evaluation dataset is empty"):
        load_evalset(path)
