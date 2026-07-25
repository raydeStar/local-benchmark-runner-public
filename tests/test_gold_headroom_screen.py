from copy import deepcopy
import json
from pathlib import Path

from benchrun.gold_headroom_screen import GOLD_SUITE_ID
from benchrun.gold_headroom_screen import RAW_SUITE_ID
from benchrun.gold_headroom_screen import build_gold_headroom_config
from benchrun.gold_headroom_screen import build_public_selection_manifest
from benchrun.gold_headroom_screen import compile_gold_support
from benchrun.gold_headroom_screen import gold_headroom_source_tasks


def test_screen_has_two_items_in_each_category_and_matching_arms() -> None:
    config = build_gold_headroom_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    raw = config["suites"][RAW_SUITE_ID]["items"]
    gold = config["suites"][GOLD_SUITE_ID]["items"]
    assert len(raw) == len(gold) == 12
    assert [item["id"] for item in raw] == [item["id"] for item in gold]
    counts = build_public_selection_manifest()["category_counts"]
    assert len(counts) == 6
    assert set(counts.values()) == {2}
    assert all(item["allowed_tools"] == [] for item in raw + gold)


def test_gold_compiler_is_scorer_blind() -> None:
    task = gold_headroom_source_tasks()[0]
    mutated = deepcopy(task)
    mutated["scorer"] = {"type": "exact", "expected": "hidden-change"}
    original = compile_gold_support(prompt=task["prompt"], oracle_setup=task["oracle_setup"])
    changed = compile_gold_support(prompt=mutated["prompt"], oracle_setup=mutated["oracle_setup"])
    assert original == changed
    assert "hidden-change" not in original


def test_public_manifest_contains_hashes_not_support_or_answers() -> None:
    manifest = build_public_selection_manifest()
    serialized = str(manifest)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_support_text"] is False
    assert all(
        set(item) == {"id", "category", "prompt_sha256", "support_sha256"}
        for item in manifest["items"]
    )
    assert "KESTREL-ARCHIVE" not in serialized
    assert len({item["id"] for item in manifest["items"]}) == 12
    frozen = json.loads(
        (
            Path(__file__).parents[1] / "experiments/suites/gold-headroom-screen-dev-12-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
