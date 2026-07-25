import json
from pathlib import Path

from benchrun.eval_config import load_eval_config
from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.tool_evidence_projection import (
    project_answer_only_tool_evidence,
    write_tool_evidence_projection,
)
from benchrun.util import utc_now


def test_answer_only_tool_evidence_selection_is_frozen_and_answer_blind():
    path = (
        Path(__file__).parents[1]
        / "experiments"
        / "suites"
        / "answer-only-tool-evidence-oracle-dev-12-v1.json"
    )
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert payload["status"] == "frozen"
    assert payload["network_policy"] == "local_only"
    assert sum(payload["positive_categories"].values()) == 8
    assert sum(payload["negative_categories"].values()) == 4
    assert len(payload["item_ids"]) == len(set(payload["item_ids"])) == 12
    assert "items" not in payload
    assert "prompts" not in payload
    assert not _contains_key(payload, "expected")
    assert not _contains_key(payload, "scorer")


def test_product_candidate_config_freezes_the_oracle_activation_map():
    path = Path(__file__).parents[1] / "configs" / "answer-only-tool-evidence-projection-v1.yml"
    config = load_eval_config(path)
    suite = config.suites["answer-only-tool-evidence-oracle-dev-12-v1"]

    assert len(suite.items) == 12
    assert (
        sum(item.activation is not None and item.activation.expected for item in suite.items) == 5
    )
    assert all(item.activation is not None for item in suite.items)
    assert all(
        item.activation.expected is False
        for item in suite.items
        if (item.bucket or "").startswith("negative_")
    )


def test_projection_selects_one_verbatim_span_from_successful_json_evidence():
    decision = project_answer_only_tool_evidence(
        "Use file_read. Reply with only the codename value.",
        "The codename is **CIRRUS-284**.",
        [
            {
                "tool_name": "file_read",
                "success": True,
                "result": json.dumps({"ok": True, "textContent": "Codename: CIRRUS-284"}),
            }
        ],
    )

    assert decision.applied is True
    assert decision.output == "CIRRUS-284"
    assert decision.successful_tool_calls == 1


def test_projection_uses_only_the_draft_span_shared_with_relevant_evidence():
    decision = project_answer_only_tool_evidence(
        "Use the files. Return only the primary check value.",
        "Primary check: LUMEN-263.",
        [
            {"success": True, "result": '{"textContent":"LUMEN-263"}'},
            {"success": True, "result": '{"textContent":"Routine notes: complete"}'},
        ],
    )

    assert decision.applied is True
    assert decision.output == "LUMEN-263"


def test_projection_collapses_a_shared_sentence_to_its_nested_answer_span():
    decision = project_answer_only_tool_evidence(
        "Use wiki_search. Answer with only the code.",
        "The Meridian hatch code is KESTREL-541.",
        [
            {
                "success": True,
                "result": '{"results":[{"excerpt":"The Meridian hatch code is KESTREL-541."}]}',
            }
        ],
    )

    assert decision.applied is True
    assert decision.output == "KESTREL-541"


def test_projection_fails_closed_for_explanation_plural_failed_and_no_tool_controls():
    successful = [{"success": True, "result": '{"textContent":"Code: ORBIT-117"}'}]
    failed = [{"success": False, "result": "Error: not found"}]

    assert (
        project_answer_only_tool_evidence(
            "Explain why the code is correct.", "The code is ORBIT-117.", successful
        ).reason
        == "not_answer_only"
    )
    assert (
        project_answer_only_tool_evidence(
            "Return both relay values only.", "ORBIT-117 and ORBIT-882", successful
        ).reason
        == "plural_contract"
    )
    assert (
        project_answer_only_tool_evidence(
            "Reply with only the code.", "The code is ORBIT-117.", failed
        ).reason
        == "no_successful_tool_evidence"
    )
    assert (
        project_answer_only_tool_evidence(
            "Reply with only the code.", "The code is ORBIT-117.", []
        ).reason
        == "no_successful_tool_evidence"
    )


def test_projection_rejects_multiple_shared_answer_spans():
    decision = project_answer_only_tool_evidence(
        "Reply with only the current relay value.",
        "Current relay: ORBIT-117\nBackup relay: ORBIT-882",
        [
            {
                "success": True,
                "result": '{"textContent":"Current relay: ORBIT-117\\nBackup relay: ORBIT-882"}',
            }
        ],
    )

    assert decision.applied is False
    assert decision.reason == "ambiguous_shared_spans"


def test_offline_projection_preserves_call_cost_and_records_zero_increment(tmp_path):
    config_path = tmp_path / "eval.yml"
    config_path.write_text(
        """
providers:
  mock: {type: mock, model: mock}
suites:
  tiny:
    items:
      - id: one
        prompt: Reply with only the codename value.
        required_tools: [file_read]
        scorer: {type: exact, expected: CIRRUS-284, case_sensitive: false}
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
                    raw_model_output="The codename is CIRRUS-284.",
                    final_response="The codename is CIRRUS-284.",
                    model_calls=2,
                    total_tokens=123,
                    tool_calls=[
                        {
                            "tool_name": "file_read",
                            "success": True,
                            "result": '{"textContent":"Codename: CIRRUS-284"}',
                        }
                    ],
                )
            ],
            metadata={"mode": "harness_full"},
        ),
    )

    projected_dir = write_tool_evidence_projection(
        source_run=source_dir,
        config_path=config_path,
        suite_name="tiny",
        label="oracle",
        runs_dir=tmp_path / "runs",
    )
    projected = read_run_record(projected_dir)

    assert projected.cases[0].passed is True
    assert projected.cases[0].final_response == "CIRRUS-284"
    assert projected.cases[0].model_calls == 2
    assert projected.cases[0].total_tokens == 123
    assert projected.metadata["incremental_model_calls"] == 0
    assert projected.metadata["incremental_tool_calls"] == 0


def _contains_key(value, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(_contains_key(child, key) for child in value.values())
    if isinstance(value, list):
        return any(_contains_key(child, key) for child in value)
    return False
