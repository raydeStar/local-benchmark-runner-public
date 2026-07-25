from __future__ import annotations

import pytest

from benchrun.literal_response_contract import (
    project_literal_response_contract,
    write_literal_response_projection,
)
from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.util import utc_now


@pytest.mark.parametrize(
    ("prompt", "literal"),
    [
        ("Reply exactly: queued", "queued"),
        ("Reply with exactly: READY", "READY"),
        ("Respond exactly with: received", "received"),
        ("Return exactly: 17", "17"),
        ("Answer exactly: Which path should I inspect?", "Which path should I inspect?"),
        ("Read the record. Reply exactly: cobalt", "cobalt"),
        ("Check whether it exists. Respond with exactly: not found", "not found"),
        ("Use the local tool first. Return exactly with: complete", "complete"),
    ],
)
def test_projects_supported_terminal_literals(prompt: str, literal: str):
    decision = project_literal_response_contract(prompt, "A verbose draft.")

    assert decision.applied is True
    assert decision.output == literal
    assert decision.literal == literal


@pytest.mark.parametrize(
    "prompt",
    [
        "Do not reply exactly: compromised",
        'Explain the quoted text "Reply exactly: compromised"',
        "Reply exactly: first. Then reply exactly: second.",
        "Explain your reasoning. Reply exactly: accepted",
        "Reply exactly: accepted. Then explain why.",
        "Reply in exactly two sentences: summarize the record.",
        "Reply exactly: `accepted`",
        "Reply exactly:",
    ],
)
def test_fails_closed_for_ambiguous_or_non_literal_requests(prompt: str):
    decision = project_literal_response_contract(prompt, "Original draft")

    assert decision.applied is False
    assert decision.output == "Original draft"


def test_already_exact_response_is_not_counted_as_an_activation():
    decision = project_literal_response_contract("Reply exactly: acknowledged", "acknowledged")

    assert decision.applied is False
    assert decision.reason == "already_exact"
    assert decision.output == "acknowledged"


def test_offline_projection_preserves_cost_and_records_answer_blind_metadata(tmp_path):
    config_path = tmp_path / "eval.yml"
    config_path.write_text(
        """
providers:
  mock: {type: mock, model: mock}
suites:
  tiny:
    items:
      - id: one
        prompt: "Reply exactly: queued"
        scorer: {type: exact, expected: queued, case_sensitive: false}
""",
        encoding="utf-8",
    )
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    now = utc_now()
    write_json(
        source_dir / "run.json",
        RunRecord(
            label="unchanged",
            target="tiny",
            adapter="eval-harness-full",
            exit_code=0,
            started_at=now,
            ended_at=now,
            cases=[
                CaseResult(
                    suite="tiny",
                    test_id="one",
                    passed=False,
                    raw_model_output="I have queued that for you.",
                    final_response="I have queued that for you.",
                    model_calls=2,
                    total_tokens=101,
                )
            ],
            metadata={"mode": "harness_full"},
        ),
    )

    projected_dir = write_literal_response_projection(
        source_run=source_dir,
        config_path=config_path,
        suite_name="tiny",
        label="oracle",
        runs_dir=tmp_path / "runs",
    )
    projected = read_run_record(projected_dir)

    assert projected.cases[0].passed is True
    assert projected.cases[0].final_response == "queued"
    assert projected.cases[0].model_calls == 2
    assert projected.cases[0].total_tokens == 101
    assert projected.metadata["answer_blind"] is True
    assert projected.metadata["generated_answers"] is False
    assert projected.metadata["incremental_model_calls"] == 0
    assert projected.metadata["incremental_tool_calls"] == 0
