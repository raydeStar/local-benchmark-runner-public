from __future__ import annotations

from benchrun.general_capability import (
    BASELINE_SUITE,
    CALCULATOR_ORACLE_SUITE,
    DROP_QUESTION_ONLY_SUITE,
    build_eval_config,
    build_selection_manifest,
    drop_answers,
    select_public_rows,
    stable_select,
)


def _datasets():
    return {
        "mmlu_pro": [
            {
                "question_id": f"mmlu-{index}",
                "question": f"MMLU question {index}",
                "options": ["one", "two"],
                "answer": "A",
                "category": f"subject-{index}",
            }
            for index in range(14)
        ],
        "gsm1k": [
            {"question": f"What is {index} plus one?", "answer": str(index + 1)}
            for index in range(20)
        ],
        "arc_challenge": [
            {
                "id": f"arc-{index}",
                "question": f"Science question {index}",
                "choices": {"label": ["A", "B"], "text": ["one", "two"]},
                "answerKey": "A",
            }
            for index in range(20)
        ],
        "drop": [
            {
                "query_id": f"drop-{index}",
                "passage": f"Evidence passage {index}",
                "question": f"Evidence question {index}",
                "answer": {
                    "number": str(index),
                    "date": {"day": "", "month": "", "year": ""},
                    "spans": [],
                },
                "validated_answers": {"number": [], "date": [], "spans": []},
            }
            for index in range(20)
        ],
        "ifeval": [
            {
                "key": index,
                "prompt": f"Reply with exactly token {index}",
                "instruction_id_list": ["keywords:existence"],
                "kwargs": [{"keywords": [str(index)]}],
            }
            for index in range(20)
        ],
    }


def test_stable_select_is_order_independent_and_answer_blind():
    rows = [{"id": str(index), "answer": "A"} for index in range(20)]
    selected = stable_select(rows, count=5, identity=lambda row: row["id"], salt="test")
    reversed_selected = stable_select(
        reversed(rows), count=5, identity=lambda row: row["id"], salt="test"
    )

    assert [row["id"] for row in selected] == [row["id"] for row in reversed_selected]


def test_builds_balanced_dev_battery_and_oracle_suites(tmp_path):
    selected = select_public_rows(_datasets())
    config = build_eval_config(
        selected,
        repo_path=tmp_path,
        base_url="http://localhost:1234/v1",
        model="local-model",
        quantization="Q4_K_M",
        max_tokens=2048,
        context_tokens=8192,
    )

    baseline = config["suites"][BASELINE_SUITE]["items"]
    calculator = config["suites"][CALCULATOR_ORACLE_SUITE]["items"]
    question_only = config["suites"][DROP_QUESTION_ONLY_SUITE]["items"]
    assert len(baseline) == 50
    assert {bucket: sum(item["bucket"] == bucket for item in baseline) for bucket in selected} == {
        bucket: 10 for bucket in selected
    }
    assert len(calculator) == 10
    assert all(item["allowed_tools"] == ["calculator"] for item in calculator)
    assert all(item["required_tools"] == ["calculator"] for item in calculator)
    assert len(question_only) == 10
    assert all("Passage:" not in item["prompt"] for item in question_only)
    assert config["harness"]["env"]["ST_ROUTING_LATENCY_TRACE"] == "1"


def test_selection_manifest_contains_no_answers():
    selected = select_public_rows(_datasets())
    manifest = build_selection_manifest(
        selected,
        dataset_fingerprints={category: f"fp-{category}" for category in selected},
    )
    rendered = str(manifest)

    assert manifest["contains_expected_answers"] is False
    assert manifest["item_count"] == 50
    assert all(set(item) <= {
        "id",
        "category",
        "prompt_sha256",
        "calculator_oracle_prompt_sha256",
        "question_only_prompt_sha256",
    } for item in manifest["items"])
    assert "validated_answers" not in rendered
    assert "answerKey" not in rendered


def test_drop_answers_preserves_primary_and_validated_answers():
    row = {
        "answer": {
            "number": "7",
            "date": {"day": "", "month": "", "year": ""},
            "spans": [],
        },
        "validated_answers": {
            "number": ["", "7"],
            "date": [
                {"day": "2", "month": "June", "year": "2020"},
                {"day": "", "month": "", "year": ""},
            ],
            "spans": [[], []],
        },
    }

    assert drop_answers(row) == [("7",), ("2 June 2020",)]
