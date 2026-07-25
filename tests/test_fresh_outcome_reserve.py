import json
from pathlib import Path

from benchrun.fresh_outcome_reserve import LOCAL_FILE_RESERVE_SUITE_ID
from benchrun.fresh_outcome_reserve import build_local_file_reserve_config
from benchrun.fresh_outcome_reserve import build_local_file_reserve_selection_manifest


def _config() -> dict:
    return build_local_file_reserve_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_reserve_config_contains_exactly_one_frozen_local_file_case() -> None:
    config = _config()
    assert set(config["suites"]) == {LOCAL_FILE_RESERVE_SUITE_ID}
    items = config["suites"][LOCAL_FILE_RESERVE_SUITE_ID]["items"]
    assert len(items) == 1
    assert items[0]["bucket"] == "local-file-extraction"
    assert items[0]["required_tools"] == ["file_read"]
    assert items[0]["state_setup"]["files"]


def test_reserve_selection_is_answer_blind_and_matches_frozen_file() -> None:
    manifest = build_local_file_reserve_selection_manifest()
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["item_count"] == 1
    assert manifest["items"][0]["stage"] == "reserve"
    assert manifest["items"][0]["category"] == "local-file-extraction"
    serialized = str(manifest)
    assert "ORCHID-55" not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1]
            / "experiments/suites/fresh-outcome-discovery-local-file-reserve-1-v2.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
