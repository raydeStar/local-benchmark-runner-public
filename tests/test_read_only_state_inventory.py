import json
from pathlib import Path
from pathlib import PurePosixPath

from benchrun.fresh_outcome_discovery import fresh_outcome_source_tasks
from benchrun.fresh_outcome_discovery_v3 import fresh_outcome_v3_source_tasks
from benchrun.read_only_state_inventory import READ_ONLY_TOOLS
from benchrun.read_only_state_inventory import SUITE_ID
from benchrun.read_only_state_inventory import build_public_selection_manifest
from benchrun.read_only_state_inventory import build_read_only_state_inventory_config
from benchrun.read_only_state_inventory import read_only_state_inventory_source_tasks


def _config() -> dict:
    return build_read_only_state_inventory_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_bank_is_balanced_and_bounded() -> None:
    tasks = read_only_state_inventory_source_tasks()
    assert len(tasks) == 8
    assert {
        task["category"]: sum(item["category"] == task["category"] for item in tasks)
        for task in tasks
    } == {"file-inventory-extraction": 4, "wiki-inventory-extraction": 4}


def test_runtime_exposes_only_read_only_inventory_tools() -> None:
    config = _config()
    assert config["harness"]["max_cases_per_process"] == 1
    items = config["suites"][SUITE_ID]["items"]
    assert all(item["allowed_tools"] == READ_ONLY_TOOLS for item in items)
    assert all(item["required_tools"] for item in items)
    assert all(set(item["required_tools"]).issubset(READ_ONLY_TOOLS) for item in items)
    assert all(not item["forbidden_tools"] for item in items)
    assert all(item["integrity_canaries"] for item in items)


def test_inventory_bank_is_fresh_against_consumed_discovery_banks() -> None:
    prior = fresh_outcome_source_tasks() + fresh_outcome_v3_source_tasks()
    current = read_only_state_inventory_source_tasks()
    assert {item["id"] for item in prior}.isdisjoint(item["id"] for item in current)
    assert {item["prompt"] for item in prior}.isdisjoint(item["prompt"] for item in current)


def test_authored_fixture_answers_are_unambiguous_and_match_scorers() -> None:
    tasks = {task["id"]: task for task in read_only_state_inventory_source_tasks()}

    def file_paths(item_id: str) -> list[PurePosixPath]:
        return [PurePosixPath(entry["path"]) for entry in tasks[item_id]["state_setup"]["files"]]

    def wiki_roots(item_id: str) -> list[dict]:
        return tasks[item_id]["state_setup"]["wiki_roots"]

    redwood = PurePosixPath("intake/redwood")
    redwood_direct_files = [
        path for path in file_paths("inventory_file_direct_count_redwood") if path.parent == redwood
    ]
    assert (
        len(redwood_direct_files)
        == tasks["inventory_file_direct_count_redwood"]["scorer"]["expected"]
    )

    blueglass_matches = [
        path.name
        for path in file_paths("inventory_file_named_handoff_blueglass")
        if path.parent == PurePosixPath("intake/blueglass") and path.name.startswith("handoff-")
    ]
    assert blueglass_matches == [
        tasks["inventory_file_named_handoff_blueglass"]["scorer"]["expected"]
    ]

    signal_matches = [
        path.parts[1]
        for path in file_paths("inventory_file_locate_signal_project")
        if path.name == "signal-morra.json" and len(path.parts) == 3 and path.parts[0] == "projects"
    ]
    assert signal_matches == [tasks["inventory_file_locate_signal_project"]["scorer"]["expected"]]

    kelp_direct_names = {
        path.name
        for path in file_paths("inventory_file_absence_kelp")
        if path.parent == PurePosixPath("audit/kelp")
    }
    assert ("approval-final.pdf" in kelp_direct_names) is False
    assert tasks["inventory_file_absence_kelp"]["scorer"]["expected"] == "NO"

    root_count = len(wiki_roots("inventory_wiki_root_count"))
    assert root_count == tasks["inventory_wiki_root_count"]["scorer"]["expected"]

    lattice_roots = [
        root
        for root in wiki_roots("inventory_wiki_page_count_lattice")
        if root["name"] == "Lattice Notes"
    ]
    assert len(lattice_roots) == 1
    assert (
        len(lattice_roots[0]["pages"])
        == tasks["inventory_wiki_page_count_lattice"]["scorer"]["expected"]
    )

    handover_matches = [
        page["title"]
        for root in wiki_roots("inventory_wiki_named_handover_page")
        for page in root["pages"]
        if page["title"].startswith("handover-")
    ]
    assert handover_matches == [tasks["inventory_wiki_named_handover_page"]["scorer"]["expected"]]

    relay_roots = [
        root["name"]
        for root in wiki_roots("inventory_wiki_locate_quenched_relay")
        if any(page["title"] == "Quenched Relay" for page in root["pages"])
    ]
    assert relay_roots == [tasks["inventory_wiki_locate_quenched_relay"]["scorer"]["expected"]]


def test_public_manifest_is_answer_blind_and_matches_tracked_selection() -> None:
    manifest = build_public_selection_manifest()
    serialized = json.dumps(manifest, sort_keys=True)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["item_count"] == 8
    assert manifest["category_counts"] == {
        "file-inventory-extraction": 4,
        "wiki-inventory-extraction": 4,
    }
    assert all(
        set(item) == {"id", "category", "source_family", "prompt_sha256", "fixture_sha256"}
        for item in manifest["items"]
    )
    for secret in ("handoff-velin.csv", "solstice", "Mosaic Field", "handover-cirrus"):
        assert secret not in serialized
    frozen = json.loads(
        (
            Path(__file__).parents[1] / "experiments/suites/read-only-state-inventory-dev-8-v1.json"
        ).read_text(encoding="utf-8")
    )
    assert manifest == frozen
