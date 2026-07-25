from __future__ import annotations

import json
from datetime import datetime, timezone

from benchrun.adapters.sir_benchmark import (
    _score_aime_cases,
    _score_multiple_choice_cases,
    benchmark_fixture,
    load_reference_samples,
)
from benchrun.config import HarnessBenchmarkConfig
from benchrun.models import CaseResult, RunRecord, write_json


def _source_record(tmp_path) -> RunRecord:
    return RunRecord(
        label="raw-aime",
        target="aime25",
        adapter="reference",
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        metadata={"benchmark_family": "AIME 2025", "expected_samples": 30},
        cases=[],
    )


def test_load_reference_samples_reads_lm_eval_jsonl(tmp_path):
    run_dir = tmp_path / "raw"
    sample_dir = run_dir / "reference-output" / "model"
    sample_dir.mkdir(parents=True)
    write_json(run_dir / "run.json", _source_record(tmp_path))
    (sample_dir / "samples_aime25.jsonl").write_text(
        json.dumps({"doc_id": 0, "doc": {"problem": "2+2?", "answer": "4"}, "target": "4"})
        + "\n"
        + json.dumps({"doc_id": 1, "doc": {"problem": "3+3?", "answer": "6"}, "target": "6"})
        + "\n",
        encoding="utf-8",
    )

    samples = load_reference_samples(run_dir, limit=1)

    assert len(samples) == 1
    assert samples[0]["doc"]["answer"] == "4"
    assert samples[0]["_sample_path"].endswith("samples_aime25.jsonl")


def test_benchmark_fixture_uses_answer_as_required_keyword(tmp_path):
    source = _source_record(tmp_path)
    config = HarnessBenchmarkConfig(
        source_run=tmp_path / "raw",
        repo_path=tmp_path / "sir",
        suite="aime-pilot",
        benchmark_family="AIME 2025",
    )
    sample = {
        "doc_id": 0,
        "doc": {"problem": "Find x if x + 1 = 5.", "answer": "4"},
        "target": "4",
    }

    fixture = benchmark_fixture(sample, config=config, source_record=source, index=1)

    assert fixture["id"] == "aime_2025_0"
    assert "Find x if x + 1 = 5." in fixture["user_message"]
    assert fixture["expectations"]["required_keywords"] == ["4"]
    assert fixture["allowed_tools"] == []


def test_aime_harness_cases_are_rescored_by_exact_answer():
    cases = [
        CaseResult(
            suite="aime",
            test_id="aime_2025_0",
            passed=True,
            overall_score=0.92,
            final_response="The calculation gives a nearby value.\nFinal answer: 123",
        ),
        CaseResult(
            suite="aime",
            test_id="aime_2025_1",
            passed=True,
            overall_score=0.88,
            final_response="We get \\boxed{004}.",
        ),
    ]
    samples = {
        "aime_2025_0": {"doc": {"answer": "42"}, "target": "42"},
        "aime_2025_1": {"doc": {"answer": "4"}, "target": "4"},
    }

    scored = _score_aime_cases(cases, samples)

    assert scored[0].overall_score == 0
    assert scored[0].passed is False
    assert scored[0].parsed_answer == "123"
    assert scored[1].overall_score == 1
    assert scored[1].passed is True
    assert scored[1].parsed_answer == "4"


def test_multiple_choice_harness_cases_are_rescored_by_choice_accuracy():
    cases = [
        CaseResult(
            suite="gpqa",
            test_id="gpqa_diamond_0",
            passed=True,
            overall_score=0.91,
            final_response="<answer>B</answer>",
        ),
        CaseResult(
            suite="mmlu",
            test_id="mmlu_pro_biology_0",
            passed=True,
            overall_score=0.96,
            final_response="After considering the options, the answer is (C).",
        ),
        CaseResult(
            suite="mmlu",
            test_id="mmlu_pro_biology_1",
            passed=True,
            overall_score=0.94,
            final_response="Final answer: ATP and NADPH",
        ),
        CaseResult(
            suite="gpqa",
            test_id="gpqa_diamond_1",
            passed=True,
            overall_score=0.90,
            final_response=r"\boxed{D}",
        ),
        CaseResult(
            suite="gpqa",
            test_id="gpqa_diamond_2",
            passed=True,
            overall_score=0.90,
            final_response="After reviewing the options, I select B.",
        ),
    ]
    samples = {
        "gpqa_diamond_0": {"target": "(D)", "doc": {"choices": ["x", "y", "z", "correct"]}},
        "gpqa_diamond_1": {"target": "D", "doc": {"choices": ["x", "y", "z", "correct"]}},
        "gpqa_diamond_2": {"target": "B", "doc": {"choices": ["x", "y", "z", "correct"]}},
        "mmlu_pro_biology_0": {"target": "C", "doc": {"options": ["a", "b", "c"]}},
        "mmlu_pro_biology_1": {"target": "B", "doc": {"options": ["oxygen", "ATP and NADPH", "carbon dioxide"]}},
    }

    scored = _score_multiple_choice_cases(cases, samples)

    assert scored[0].overall_score == 0
    assert scored[0].parsed_answer == "B"
    assert scored[1].overall_score == 1
    assert scored[1].parsed_answer == "C"
    assert scored[2].overall_score == 1
    assert scored[2].parsed_answer == "B"
    assert scored[3].overall_score == 1
    assert scored[3].parsed_answer == "D"
    assert scored[4].overall_score == 0
    assert scored[4].parsed_answer is None
