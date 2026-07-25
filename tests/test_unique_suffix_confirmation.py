from __future__ import annotations

import json
from pathlib import Path

from benchrun.unique_suffix_confirmation import build_unique_suffix_activation_report


def _case(root: Path, item_id: str, requested: str | None, paths: list[str]) -> None:
    case = root / "artifacts" / item_id / "iter-01"
    case.mkdir(parents=True)
    (case / "input.json").write_text(
        json.dumps(
            {
                "test": {
                    "id": item_id,
                    "state_setup": {"files": [{"path": path} for path in paths]},
                }
            }
        ),
        encoding="utf-8",
    )
    steps = []
    if requested is not None:
        steps.append(
            {
                "step_type": "tool_call",
                "tool_name": "file_read",
                "arguments": json.dumps({"path": requested}),
            }
        )
    (case / "steps.jsonl").write_text(
        "".join(json.dumps(step) + "\n" for step in steps), encoding="utf-8"
    )


def test_report_resolves_before_grouping_and_fails_closed(tmp_path: Path) -> None:
    run = tmp_path / "candidate"
    _case(run, "positive", "report.txt", ["nested/report.txt"])
    _case(run, "exact", "nested/report.txt", ["nested/report.txt"])
    _case(run, "ambiguous", "report.txt", ["a/report.txt", "b/report.txt"])
    _case(run, "unsafe", "nested//report.txt", ["nested/report.txt"])
    _case(run, "no-action", None, ["nested/report.txt"])
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "items": [
                    {"id": "positive", "role": "positive"},
                    {"id": "exact", "role": "negative"},
                    {"id": "ambiguous", "role": "negative"},
                    {"id": "unsafe", "role": "negative"},
                    {"id": "no-action", "role": "negative"},
                ]
            }
        ),
        encoding="utf-8",
    )

    report = build_unique_suffix_activation_report([run], selection)

    assert report["answer_blind"] is True
    assert report["runs"][0]["first_file_reads"] == {"positive": 1, "negative": 3}
    assert report["runs"][0]["suffix_assistance"] == {"positive": 1, "negative": 0}


def test_qualified_leading_dot_policy_requires_a_directory_suffix(tmp_path: Path) -> None:
    run = tmp_path / "candidate"
    _case(run, "qualified", "./legal/renewal.txt", ["archive/legal/renewal.txt"])
    _case(run, "basename", "./guide.txt", ["archive/manuals/guide.txt"])
    selection = tmp_path / "selection.json"
    selection.write_text(
        json.dumps(
            {
                "items": [
                    {"id": "qualified", "role": "positive"},
                    {"id": "basename", "role": "negative"},
                ]
            }
        ),
        encoding="utf-8",
    )

    report = build_unique_suffix_activation_report(
        [run], selection, leading_dot_policy="qualified"
    )

    assert report["runs"][0]["suffix_assistance"] == {"positive": 1, "negative": 0}
