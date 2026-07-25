from copy import deepcopy
import json
from pathlib import Path

from benchrun.capability_closure_scorecard import GOLD_SUITE_ID
from benchrun.capability_closure_scorecard import HARNESS_SUITE_ID
from benchrun.capability_closure_scorecard import RAW_SUITE_ID
from benchrun.capability_closure_scorecard import build_capability_closure_config
from benchrun.capability_closure_scorecard import build_public_selection_manifest
from benchrun.capability_closure_scorecard import capability_closure_source_tasks
from benchrun.gold_headroom_screen import compile_gold_support


def test_scorecard_has_matching_arms_and_frozen_category_counts() -> None:
    config = build_capability_closure_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    raw = config["suites"][RAW_SUITE_ID]["items"]
    harness = config["suites"][HARNESS_SUITE_ID]["items"]
    gold = config["suites"][GOLD_SUITE_ID]["items"]
    assert len(raw) == len(harness) == len(gold) == 20
    assert [item["id"] for item in raw] == [item["id"] for item in harness]
    assert [item["id"] for item in raw] == [item["id"] for item in gold]
    assert set(build_public_selection_manifest()["category_counts"].values()) == {4}
    assert all(item["allowed_tools"] == [] for item in raw + gold)


def test_gold_support_is_scorer_blind_and_runtime_only() -> None:
    task = capability_closure_source_tasks()[0]
    mutated = deepcopy(task)
    mutated["scorer"] = {"type": "exact", "expected": "hidden-change"}
    original = compile_gold_support(prompt=task["prompt"], oracle_setup=task["oracle_setup"])
    changed = compile_gold_support(prompt=mutated["prompt"], oracle_setup=mutated["oracle_setup"])
    assert original == changed
    assert "hidden-change" not in original
    config = build_capability_closure_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    assert all(
        "oracle_setup" not in item for suite in config["suites"].values() for item in suite["items"]
    )


def test_harness_capabilities_and_negative_controls_are_explicit() -> None:
    config = build_capability_closure_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    harness = config["suites"][HARNESS_SUITE_ID]["items"]
    by_bucket = {}
    for item in harness:
        by_bucket.setdefault(item["bucket"], []).append(item)
    assert all(item["required_tools"] == ["file_read"] for item in by_bucket["file-extraction"])
    assert all(
        item["wiki_context"]["mode"] == "root" for item in by_bucket["attached-wiki-extraction"]
    )
    assert all(
        item["required_tools"] == ["calculator"]
        for item in by_bucket["explicit-expression-compute"]
        + by_bucket["word-to-expression-compute"]
    )
    assert all(item["forbidden_tools"] for item in by_bucket["no-tool-control"])


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest()
    serialized = str(manifest)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_support_text"] is False
    assert all(
        set(item) == {"id", "category", "prompt_sha256", "support_sha256"}
        for item in manifest["items"]
    )
    assert "MARROW-81" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1] / "experiments/suites/capability-closure-dev-20-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
