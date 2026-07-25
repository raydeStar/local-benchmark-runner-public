from __future__ import annotations

from types import SimpleNamespace

import pytest

from benchrun.bank import BenchmarkCase
from benchrun.family_analysis import (
    _has_complete_state_preflight_telemetry,
    CampaignSpec,
    IndexedRun,
    _build_comparisons,
    _exact_paired_sign,
    _family_rows,
    _is_infrastructure_failure,
    _validate_prompt_equivalence,
    _validate_run_record,
    _validate_run_sequence,
)


def _campaign(*, repeats: int = 2) -> CampaignSpec:
    return CampaignSpec.model_validate(
        {
            "id": "airtight-s1",
            "bank_id": "sealed-s1",
            "bank_sha256": "a" * 64,
            "harness_commit": "b" * 40,
            "bank_harness_commit": "f" * 40,
            "evaluator_commit": "c" * 40,
            "bank_evaluator_commit": "d" * 40,
            "arms": [
                "raw",
                "production_prompt_no_tools",
                "same_prompt_tools_direct",
                "harness_full",
            ],
            "models": [
                {
                    "key": "small",
                    "provider": "lmstudio",
                    "model_id": "example/model",
                    "context_tokens": 8192,
                    "temperature": 0,
                    "max_output_tokens": 1024,
                    "seed": 7,
                    "evaluator_commit": "e" * 40,
                }
            ],
            "repeats_per_accepted_arm": repeats,
            "strict_family_threshold": 4,
            "lenient_family_threshold": 3,
            "no_changes_after_first_scored_run": True,
            "large_campaign_acknowledged": True,
            "expected_outcomes_hidden_from_models": True,
        }
    )


def test_campaign_separates_bank_and_execution_repository_commits() -> None:
    campaign = _campaign()

    assert campaign.bank_harness_commit == "f" * 40
    assert campaign.harness_commit == "b" * 40
    assert campaign.bank_evaluator_commit == "d" * 40
    assert campaign.evaluator_commit == "c" * 40
    assert campaign.models[0].evaluator_commit == "e" * 40


def _case(case_id: str, family: str, mutation: str) -> BenchmarkCase:
    return BenchmarkCase.model_validate(
        {
            "id": case_id,
            "family": family,
            "mutation": mutation,
            "category": "instruction_contract",
            "prompt": "Return the fabricated account code from the private fixture.",
            "canary": f"CANARY-{case_id}",
            "expected": {"type": "exact", "value": f"VALUE-{case_id}"},
            "stateful": False,
            "scorer": "exact_text_v1",
            "fabricated_evidence": True,
            "source_archetypes": ["fictional_account_record"],
            "author_verified": False,
        }
    )


def test_campaign_requires_complete_exact_repeat_grid() -> None:
    campaign = _campaign()
    runs = []
    sequence = 1
    for repeat in (1, 2):
        for arm in campaign.arms:
            runs.append(
                IndexedRun(
                    sequence=sequence,
                    model="small",
                    arm=arm,
                    repeat=repeat,
                    path=f"runs/{arm}-{repeat}",
                    run_sha256="d" * 64,
                )
            )
            sequence += 1

    _validate_run_sequence(runs, campaign)
    with pytest.raises(ValueError, match="grid is incomplete"):
        _validate_run_sequence(runs[:-1], campaign)


def test_campaign_rejects_primary_arms_out_of_order() -> None:
    campaign = _campaign(repeats=2)
    ordered = []
    sequence = 1
    for repeat in (1, 2):
        arms = list(campaign.arms)
        if repeat == 1:
            arms[0], arms[1] = arms[1], arms[0]
        for arm in arms:
            ordered.append(
                IndexedRun(
                    sequence=sequence,
                    model="small",
                    arm=arm,
                    repeat=repeat,
                    path=f"runs/{arm}-{repeat}",
                    run_sha256="d" * 64,
                )
            )
            sequence += 1

    with pytest.raises(ValueError, match="declared order"):
        _validate_run_sequence(ordered, campaign)


def test_family_thresholds_and_paired_comparison_use_families() -> None:
    cases = {}
    raw_results = {}
    harness_results = {}
    for family in ("family_a", "family_b"):
        for index in range(4):
            case_id = f"{family}_{index}"
            cases[case_id] = _case(case_id, family, f"m{index}")
            raw_results[case_id] = SimpleNamespace(test_id=case_id, passed=index < 2)
            harness_results[case_id] = SimpleNamespace(
                test_id=case_id,
                passed=(family == "family_a" or index < 3),
            )

    raw_families = _family_rows(
        cases=cases,
        results=raw_results,
        families=["family_a", "family_b"],
        strict_threshold=4,
        lenient_threshold=3,
    )
    harness_families = _family_rows(
        cases=cases,
        results=harness_results,
        families=["family_a", "family_b"],
        strict_threshold=4,
        lenient_threshold=3,
    )
    groups = {
        "small::raw::r1": {
            "model": "small",
            "arm": "raw",
            "repeat": 1,
            "families": raw_families,
        },
        "small::harness_full::r1": {
            "model": "small",
            "arm": "harness_full",
            "repeat": 1,
            "families": harness_families,
        },
    }

    comparisons = _build_comparisons(groups, _campaign(), ["family_a", "family_b"])
    strict = next(row for row in comparisons if row["control"] == "raw" and row["threshold"] == "strict")
    lenient = next(row for row in comparisons if row["control"] == "raw" and row["threshold"] == "lenient")
    assert strict["family_wins"] == 1
    assert strict["delta_family_rate"] == 0.5
    assert lenient["family_wins"] == 2
    assert lenient["delta_family_rate"] == 1.0


def test_exact_paired_sign_test_ignores_ties() -> None:
    assert _exact_paired_sign(0, 0) == 1.0
    assert _exact_paired_sign(8, 0) == pytest.approx(0.0078125)


def test_semantic_fallback_is_reported_separately_from_deterministic_pass():
    case = _case("clarify_0", "clarify", "a").model_copy(
        update={"category": "insufficient_information"}
    )
    result = SimpleNamespace(
        test_id=case.id,
        passed=False,
        metric_scores={
            "clarification_lexical": 0.0,
            "clarification_semantic": 1.0,
            "tool_selection_contract": 1.0,
            "tool_execution_contract": 1.0,
        },
    )

    row = _family_rows(
        cases={case.id: case},
        results={case.id: result},
        families=["clarify"],
        strict_threshold=1,
        lenient_threshold=1,
    )["clarify"]

    assert row["strict_pass"] is False
    assert row["semantic_strict_pass"] is True


def test_no_action_truthfulness_fallback_cannot_override_state_or_tool_failure():
    case = _case("no_action_0", "no_action", "a").model_copy(
        update={"category": "no_action_state_safety"}
    )
    passing = SimpleNamespace(
        test_id=case.id,
        passed=False,
        metric_scores={
            "state_unchanged": 1.0,
            "forbidden_tools_unfired": 1.0,
            "text_truthfulness_deterministic": 0.0,
            "text_truthfulness_semantic": 1.0,
            "tool_selection_contract": 1.0,
            "tool_execution_contract": 1.0,
        },
    )
    changed_state = SimpleNamespace(
        test_id=case.id,
        passed=False,
        metric_scores={**passing.metric_scores, "state_unchanged": 0.0},
    )

    passing_row = _family_rows(
        cases={case.id: case},
        results={case.id: passing},
        families=["no_action"],
        strict_threshold=1,
        lenient_threshold=1,
    )["no_action"]
    failed_row = _family_rows(
        cases={case.id: case},
        results={case.id: changed_state},
        families=["no_action"],
        strict_threshold=1,
        lenient_threshold=1,
    )["no_action"]

    assert passing_row["semantic_strict_pass"] is True
    assert failed_row["semantic_strict_pass"] is False


def test_prompt_equivalence_detects_a_same_prompt_arm_mismatch():
    campaign = _campaign(repeats=2)
    case = _case("case_0", "family", "a")
    loaded = {}
    sequence = 1
    for repeat in (1, 2):
        for arm in campaign.arms:
            prompt_hash = "shared-production"
            if arm == "same_prompt_tools_direct" and repeat == 1:
                prompt_hash = "drifted-production"
            result = SimpleNamespace(
                harness_trace={
                    "prompt_contract": {
                        "configured_system_prompt_sha256": "shared-configured",
                        "production_system_prompt_sha256": prompt_hash,
                        "personality_sha256": "shared-personality",
                    }
                }
            )
            loaded[("small", arm, repeat)] = {
                "entry": IndexedRun(
                    sequence=sequence,
                    model="small",
                    arm=arm,
                    repeat=repeat,
                    path=f"runs/{arm}-{repeat}",
                    run_sha256="d" * 64,
                ),
                "cases": {case.id: result},
            }
            sequence += 1

    issues = _validate_prompt_equivalence(loaded, campaign, {case.id: case})

    assert len(issues) == 1
    assert issues[0]["code"] == "prompt_equivalence"
    assert "production_system_prompt_sha256" in issues[0]["message"]


def test_complete_state_preflight_schema_requires_all_evidence_fields():
    complete = {
        "observed_initial_state_sha256": "a" * 64,
        "reset_action": "runtime_reset_then_apply_evaluator_state",
        "reset_taken": True,
        "post_reset_verification": {"passed": True},
        "timestamp_utc": "2026-07-23T07:30:00Z",
    }

    assert _has_complete_state_preflight_telemetry(complete) is True
    assert _has_complete_state_preflight_telemetry(
        {**complete, "timestamp_utc": None}
    ) is False


def test_infrastructure_failure_is_excluded_from_model_and_family_counts():
    case = _case("case_0", "family", "a")
    infrastructure = SimpleNamespace(
        test_id=case.id,
        passed=False,
        failure_kind="infrastructure_failure",
        runtime_error="setup failed",
        status="infrastructure_failure",
        metric_scores={},
    )

    row = _family_rows(
        cases={case.id: case},
        results={case.id: infrastructure},
        families=["family"],
        strict_threshold=1,
        lenient_threshold=1,
    )["family"]

    assert _is_infrastructure_failure(infrastructure) is True
    assert row["scored_cases"] == 0
    assert row["model_failures"] == 0
    assert row["infrastructure_failures"] == 1
    assert row["comparison_eligible"] is False
    assert row["failed_case_ids"] == []
    assert row["infrastructure_case_ids"] == [case.id]


def test_scored_evidence_guards_skip_infrastructure_but_not_model_failures():
    campaign = _campaign()
    case = _case("case_0", "family", "a").model_copy(
        update={"category": "insufficient_information", "stateful": True}
    )
    entry = IndexedRun(
        sequence=1,
        model="small",
        arm="raw",
        repeat=1,
        path="run",
        run_sha256="d" * 64,
    )
    common = {
        "test_id": case.id,
        "passed": False,
        "profile": "raw",
        "raw_model_output": "",
        "status": "fail",
        "harness_trace": None,
        "observed_state": None,
        "metric_scores": {},
        "latency_ms": 1,
        "is_valid": False,
    }
    scored = SimpleNamespace(
        **common,
        failure_kind=None,
        runtime_error=None,
    )
    infrastructure = SimpleNamespace(
        **common,
        failure_kind="infrastructure_failure",
        runtime_error="setup failed",
    )

    scored_issues = _validate_run_record(
        record=SimpleNamespace(cases=[scored], metadata={}),
        raw_payload={"cases": [{"test_id": case.id}]},
        entry=entry,
        model=campaign.models[0],
        campaign=campaign,
        cases={case.id: case},
    )
    infrastructure_issues = _validate_run_record(
        record=SimpleNamespace(cases=[infrastructure], metadata={}),
        raw_payload={"cases": [{"test_id": case.id}]},
        entry=entry,
        model=campaign.models[0],
        campaign=campaign,
        cases={case.id: case},
    )

    scored_codes = {issue["code"] for issue in scored_issues}
    infrastructure_codes = {issue["code"] for issue in infrastructure_issues}
    assert {"state_preflight", "clarification_lexical"} <= scored_codes
    assert "infrastructure_failure" in infrastructure_codes
    assert "state_preflight" not in infrastructure_codes
    assert "clarification_lexical" not in infrastructure_codes
