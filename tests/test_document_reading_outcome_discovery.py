import json
from pathlib import Path

from benchrun.document_reading_outcome_discovery import COMPUTE_TOOLS
from benchrun.document_reading_outcome_discovery import READ_TOOLS
from benchrun.document_reading_outcome_discovery import SUITE_ID
from benchrun.document_reading_outcome_discovery import build_document_reading_config
from benchrun.document_reading_outcome_discovery import build_public_selection_manifest
from benchrun.document_reading_outcome_discovery import document_reading_source_tasks


def _config() -> dict:
    return build_document_reading_config(
        repo_path=Path("C:/sir-thaddeus"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )


def test_bank_is_balanced_bounded_and_uses_supported_textual_formats() -> None:
    tasks = document_reading_source_tasks()
    assert len(tasks) == 12
    assert {
        category: sum(task["category"] == category for task in tasks)
        for category in {task["category"] for task in tasks}
    } == {
        "document-field-extraction": 4,
        "document-row-selection": 4,
        "document-table-aggregation": 4,
    }
    assert {task["format"] for task in tasks} == {"csv", "rtf"}
    assert sum(task["format"] == "rtf" for task in tasks) == 2
    assert sum(task["format"] == "csv" for task in tasks) == 10


def test_runtime_requires_real_file_read_and_stays_local() -> None:
    config = _config()
    assert config["harness"]["max_cases_per_process"] == 1
    suite = config["suites"][SUITE_ID]
    assert suite["network_policy"] == "local_only"
    for item in suite["items"]:
        assert item["required_tools"] == ["file_read"]
        assert item["allowed_tools"] in (READ_TOOLS, COMPUTE_TOOLS)
        assert not item["forbidden_tools"]
        assert item["integrity_canaries"]
        assert len(item["state_setup"]["files"]) == 1


def test_authored_answers_are_derivable_from_fixtures() -> None:
    tasks = {task["id"]: task for task in document_reading_source_tasks()}
    mariner = tasks["document_field_rtf_owner_mariner"]["state_setup"]["files"][0]["content"]
    orbit = tasks["document_field_rtf_escalation_orbit"]["state_setup"]["files"][0]["content"]
    assert "Mira Venn" in mariner
    assert "ORBIT-61" in orbit
    assert tasks["document_aggregate_total_amount"]["scorer"]["expected"] == sum((17, 28, 35))
    assert tasks["document_aggregate_ready_count"]["scorer"]["expected"] == 3
    assert tasks["document_aggregate_average_duration"]["scorer"]["expected"] == (8 + 12 + 16) / 3
    assert tasks["document_aggregate_range_units"]["scorer"]["expected"] == 53 - 11
    assert all(task["scorer"]["type"] in {"contains", "numeric"} for task in tasks.values())


def test_public_manifest_is_answer_and_fixture_blind() -> None:
    manifest = build_public_selection_manifest()
    serialized = json.dumps(manifest, sort_keys=True)
    assert manifest["contains_expected_answers"] is False
    assert manifest["contains_fixture_content"] is False
    assert manifest["item_count"] == 12
    assert manifest["category_counts"] == {
        "document-field-extraction": 4,
        "document-row-selection": 4,
        "document-table-aggregation": 4,
    }
    assert manifest["format_counts"] == {"csv": 10, "rtf": 2}
    assert all(
        set(item)
        == {"id", "category", "format", "source_family", "prompt_sha256", "fixture_sha256"}
        for item in manifest["items"]
    )
    for secret in ("Mira Venn", "ORBIT-61", "CC-742", "Sequoia", "R-33"):
        assert secret not in serialized
    frozen_path = (
        Path(__file__).parents[1]
        / "experiments/suites/document-reading-outcome-discovery-dev-12-v1.json"
    )
    if frozen_path.exists():
        assert manifest == json.loads(frozen_path.read_text(encoding="utf-8"))
