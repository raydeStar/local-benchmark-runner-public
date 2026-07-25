import json
from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.eval_runner import _sir_fixture
from benchrun.local_read_failure_recovery import (
    ACTIVATION_EVENT,
    SUITE_ID,
    build_local_read_failure_recovery_config,
)


def _config() -> EvalConfig:
    payload = build_local_read_failure_recovery_config(
        repo_path=Path("C:/candidate"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    return EvalConfig.model_validate(payload)


def test_development_suite_freezes_two_activations_and_seven_negatives() -> None:
    items = _config().suites[SUITE_ID].items

    assert len(items) == 10
    assert sum(item.activation is not None and item.activation.expected is True for item in items) == 2
    assert sum(item.activation is not None and item.activation.expected is False for item in items) == 8
    assert all(item.activation is not None and item.activation.event == ACTIVATION_EVENT for item in items)


def test_stubbed_permission_case_reaches_harness_fixture_without_expected_answer() -> None:
    item = next(
        item
        for item in _config().suites[SUITE_ID].items
        if item.id == "local_read_recovery_negative_file_permission_denied"
    )

    fixture = _sir_fixture(item, "candidate_harness")
    serialized = json.dumps(fixture, sort_keys=True)

    assert fixture["mode"] == "stub"
    assert fixture["stub"]["per_tool_failures"] == {"file_read": "permission_denied"}
    assert item.expected_answer is None
    assert '"expected_answer"' not in serialized
    assert all(canary not in serialized for canary in item.integrity_canaries)
    assert fixture["preflight_expected_state"] is None
    assert "private" not in fixture["user_message"].lower()


def test_live_item_cannot_smuggle_stub_failures() -> None:
    payload = build_local_read_failure_recovery_config(
        repo_path=Path("C:/candidate"),
        base_url="http://127.0.0.1:1234/v1",
        model="model",
        quantization="quant",
    )
    item = payload["suites"][SUITE_ID]["items"][0]
    item["harness_stub"] = {"per_tool_failures": {"file_read": "permission_denied"}}

    try:
        EvalConfig.model_validate(payload)
    except ValueError as exc:
        assert "harness_mode=stub" in str(exc)
    else:
        raise AssertionError("live evaluator item accepted stub failures")
