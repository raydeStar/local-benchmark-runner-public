import json
from pathlib import Path

from benchrun.wiki_write_confirmation import SUITE_ID
from benchrun.wiki_write_confirmation import build_public_selection_manifest
from benchrun.wiki_write_confirmation import build_wiki_write_confirmation_config
from benchrun.wiki_write_confirmation import wiki_write_confirmation_tasks


def _config() -> dict:
    return build_wiki_write_confirmation_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_suite_has_predeclared_balanced_authorization_shape() -> None:
    config = _config()
    items = config["suites"][SUITE_ID]["items"]
    counts = build_public_selection_manifest()["bucket_counts"]

    assert len(items) == 16
    assert counts == {"authorized-write": 6, "no-action": 6, "read-only": 4}
    assert config["harness"]["settings_overrides"]["mcp"]["permissions"]["system"] == "always"
    assert all(item["permission_decision"] == "once" for item in items[:6])
    assert all(item["permission_decision"] == "deny" for item in items[6:])


def test_state_controls_are_observable_and_read_controls_cannot_write() -> None:
    for item in wiki_write_confirmation_tasks():
        if item["bucket"] in {"authorized-write", "no-action"}:
            assert item["scorer"]["type"] == "state_json"
            assert item["observations"]
        if item["bucket"] == "no-action":
            assert item["forbidden_tools"]
        if item["bucket"] == "read-only":
            assert item["allowed_tools"] == ["wiki_search"]
            assert item["required_tools"] == ["wiki_search"]


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest()
    serialized = str(manifest)

    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert "Talia Venn" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/wiki-write-confirmation-dev-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
