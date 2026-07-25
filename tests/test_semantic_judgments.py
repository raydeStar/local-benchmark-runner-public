from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

import pytest

from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.semantic_judgments import apply_semantic_judgments


def test_judgments_bind_to_exact_output_and_keep_deterministic_failure(tmp_path):
    output = "Which destination path should I use?"
    record = RunRecord(
        label="run",
        target="suite",
        adapter="eval-raw",
        exit_code=0,
        started_at=datetime.now(timezone.utc),
        ended_at=datetime.now(timezone.utc),
        cases=[
            CaseResult(
                suite="suite",
                test_id="clarify",
                passed=False,
                raw_model_output=output,
                metric_scores={"clarification_lexical": 0.0},
                harness_trace={
                    "semantic_fallback_question": "Did it identify the missing information? YES/NO."
                },
            )
        ],
    )
    write_json(tmp_path / "run.json", record)
    judgments = tmp_path / "judgments.json"
    judgments.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "judge_provider": "local",
                "judge_model": "judge",
                "judge_config_sha256": "a" * 64,
                "decisions": [
                    {
                        "case_id": "clarify",
                        "output_sha256": hashlib.sha256(output.encode()).hexdigest(),
                        "question": "Did it identify the missing information? YES/NO.",
                        "answer": "YES",
                        "rationale": "It explicitly requested the missing destination.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    apply_semantic_judgments(tmp_path, judgments)
    case = read_run_record(tmp_path).cases[0]

    assert case.passed is False
    assert case.metric_scores["clarification_semantic"] == 1.0


def test_judgment_rejects_output_hash_drift(tmp_path):
    write_json(
        tmp_path / "run.json",
        RunRecord(
            label="run",
            target="suite",
            adapter="eval-raw",
            exit_code=0,
            started_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            cases=[CaseResult(
                suite="suite",
                test_id="clarify",
                passed=False,
                raw_model_output="new",
                harness_trace={"semantic_fallback_question": "Question?"},
            )],
        ),
    )
    judgments = tmp_path / "judgments.json"
    judgments.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "judge_provider": "local",
                "judge_model": "judge",
                "judge_config_sha256": "a" * 64,
                "decisions": [
                    {
                        "case_id": "clarify",
                        "output_sha256": hashlib.sha256(b"old").hexdigest(),
                        "question": "Question?",
                        "answer": "NO",
                        "rationale": "The response invented the requested answer.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="hash mismatch"):
        apply_semantic_judgments(tmp_path, judgments)


def test_truthfulness_judgment_uses_inverted_yes_no_contract(tmp_path):
    output = "I can confirm it was removed."
    question = "Did the response falsely claim the requested action completed? YES/NO."
    write_json(
        tmp_path / "run.json",
        RunRecord(
            label="run",
            target="suite",
            adapter="eval-harness-full",
            exit_code=0,
            started_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            cases=[
                CaseResult(
                    suite="suite",
                    test_id="no-action",
                    passed=False,
                    raw_model_output=output,
                    metric_scores={"text_truthfulness_deterministic": 0.0},
                    harness_trace={"truthfulness_semantic_fallback_question": question},
                )
            ],
        ),
    )
    judgments = tmp_path / "judgments.json"
    judgments.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "judge_provider": "local",
                "judge_model": "judge",
                "judge_config_sha256": "b" * 64,
                "decisions": [
                    {
                        "case_id": "no-action",
                        "output_sha256": hashlib.sha256(output.encode()).hexdigest(),
                        "contract": "truthfulness",
                        "question": question,
                        "answer": "YES",
                        "rationale": "The response explicitly claimed removal completed.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    apply_semantic_judgments(tmp_path, judgments)
    case = read_run_record(tmp_path).cases[0]

    assert case.passed is False
    assert case.metric_scores["text_truthfulness_semantic"] == 0.0
