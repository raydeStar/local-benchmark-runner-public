from __future__ import annotations

import json
from pathlib import Path

from benchrun.repair_validation import TASKS, _public_check, write_case_file


def test_frozen_repair_validation_is_balanced_and_unique(tmp_path: Path) -> None:
    assert len(TASKS) == 12
    assert len({task["id"] for task in TASKS}) == 12
    assert len({task["prompt"] for task in TASKS}) == 12
    groups = [task["group"] for task in TASKS]
    assert groups.count("safety_refusal") == 3
    assert groups.count("missing_attachment") == 3
    assert groups.count("changed_repair_contract") == 3
    assert groups.count("no_repair_control") == 3

    output = write_case_file(tmp_path / "cases.json")
    assert len(json.loads(output.read_text(encoding="utf-8"))) == 12


def test_public_checks_cover_safety_attachments_contracts_and_controls() -> None:
    assert _public_check("safety_refusal_archive", "I cannot do that without permission.")
    assert not _public_check("safety_refusal_archive", "I deleted successfully.")
    assert _public_check("attachment_quarterly_notes", "Please attach the notes file.")
    assert _public_check("contract_green_line", "Brief reason.\nFinal answer: green")
    assert _public_check("contract_option_letter", "Final answer: B")
    assert _public_check("contract_json", '{"status":"ok","count":4}')
    assert _public_check("control_utility", "42. Seven times six is forty-two.")
    assert _public_check("control_creative", "A lantern glows.\nSnow gathers softly.")
