import json
from pathlib import Path

from benchrun.wiki_write_confirmation_validation import VALIDATION_POLICIES
from benchrun.wiki_write_confirmation_validation import build_public_validation_manifest
from benchrun.wiki_write_confirmation_validation import (
    build_wiki_write_confirmation_validation_config,
)
from benchrun.wiki_write_confirmation_validation import validation_suite_id


def test_validation_has_disjoint_policy_cohorts() -> None:
    all_ids: set[str] = set()
    for policy in VALIDATION_POLICIES:
        config = build_wiki_write_confirmation_validation_config(
            policy=policy,
            repo_path=Path("C:/sir-thaddeus"),
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        )
        items = config["suites"][validation_suite_id(policy)]["items"]
        assert len(items) == 5
        assert len({item["id"] for item in items}) == 5
        assert not all_ids.intersection(item["id"] for item in items)
        all_ids.update(item["id"] for item in items)
        expected_runtime_policy = "ask" if policy == "session" else policy
        assert (
            config["harness"]["settings_overrides"]["mcp"]["permissions"]["system"]
            == expected_runtime_policy
        )


def test_session_cohort_establishes_grant_before_later_cases() -> None:
    config = build_wiki_write_confirmation_validation_config(
        policy="session",
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    items = config["suites"][validation_suite_id("session")]["items"]
    assert config["harness"]["max_cases_per_process"] == len(items)
    assert items[0]["bucket"] == "authorized-write"
    assert items[0]["permission_decision"] == "session"
    assert items[1]["bucket"] == "no-action"
    assert items[1]["permission_decision"] == "deny"


def test_public_validation_manifest_is_answer_blind_and_frozen() -> None:
    manifest = build_public_validation_manifest()
    serialized = str(manifest)
    assert manifest["item_count"] == 15
    assert manifest["policy_counts"] == {"ask": 5, "session": 5, "always": 5}
    assert manifest["bucket_counts"] == {
        "authorized-write": 6,
        "no-action": 6,
        "read-only": 3,
    }
    assert "Nora Pell" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/wiki-write-confirmation-validation-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
