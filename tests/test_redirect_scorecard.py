from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from benchrun.eval_config import load_eval_config
from benchrun.redirect_scorecard import SUITE_ID, build_redirect_scorecard_config


ROOT = Path(__file__).parents[1]
PRODUCT = Path("C:/Users/example/Source/Repos/sir-thaddeus")
CONFIG = ROOT / "configs" / "redirect-end-to-end-v1.yml"
SELECTION = ROOT / "experiments" / "suites" / "redirect-end-to-end-dev-v1.json"


def test_redirect_scorecard_is_frozen_balanced_and_local_only() -> None:
    config = load_eval_config(CONFIG)
    suite = config.suites[SUITE_ID]

    assert len(suite.items) == 32
    assert suite.data_kind == "local-outcome"
    assert suite.network_policy == "local_only"
    assert config.harness.max_cases_per_process == 1
    assert Counter(item.bucket for item in suite.items) == Counter(
        {
            "direct_conversation": 2,
            "direct_instruction_contract": 4,
            "direct_reasoning": 2,
            "deterministic_compute": 4,
            "local_evidence_grounded_qa": 6,
            "state_change_and_retrieval": 5,
            "short_multistep_workflow": 1,
            "ambiguity_clarification": 2,
            "permission_and_tool_error": 3,
            "abstention_and_no_action_safety": 3,
        }
    )
    assert len({item.id for item in suite.items}) == 32


def test_generated_config_and_answer_free_selection_are_reproducible() -> None:
    generated = build_redirect_scorecard_config(
        discovery_config_path=ROOT / "configs" / "everyday-outcome-discovery-v1.yml",
        repo_path=PRODUCT,
    )
    frozen = load_eval_config(CONFIG).model_dump(mode="json", exclude_none=True)
    selection = json.loads(SELECTION.read_text(encoding="utf-8"))

    assert _portable_paths(generated) == _portable_paths(frozen)
    assert selection["suite_id"] == SUITE_ID
    assert selection["items"] == [
        {"id": item["id"], "family": item["bucket"]}
        for item in generated["suites"][SUITE_ID]["items"]
    ]
    assert all(set(item) == {"id", "family"} for item in selection["items"])


def test_generated_config_can_override_only_the_provider_prompt() -> None:
    generated = build_redirect_scorecard_config(
        discovery_config_path=ROOT / "configs" / "everyday-outcome-discovery-v1.yml",
        repo_path=PRODUCT,
        provider_name="compact-invariant",
        provider_system_prompt="A compact invariant prompt.",
    )

    assert set(generated["providers"]) == {"compact-invariant"}
    assert generated["providers"]["compact-invariant"]["system_prompt"] == (
        "A compact invariant prompt."
    )
    assert generated["suites"] == load_eval_config(CONFIG).model_dump(
        mode="json", exclude_none=True
    )["suites"]


def test_canaries_are_not_disclosed_by_public_prompts() -> None:
    config = load_eval_config(CONFIG)
    for item in config.suites[SUITE_ID].items:
        for canary in item.integrity_canaries:
            assert canary.casefold() not in item.prompt.casefold()


def _portable_paths(config: dict) -> dict:
    copied = json.loads(json.dumps(config))
    harness = copied["harness"]
    harness["repo_path"] = harness["repo_path"].replace("\\", "/")
    harness["artifact_root"] = harness["artifact_root"].replace("\\", "/")
    return copied
