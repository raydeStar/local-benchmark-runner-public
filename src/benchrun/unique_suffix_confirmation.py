from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Literal

from benchrun.local_file_resolution_headroom import resolve_unique_suffix


WINDOWS_ABSOLUTE = re.compile(r"^[A-Za-z]:[\\/]")


def build_unique_suffix_activation_report(
    candidate_runs: Iterable[Path],
    selection_manifest: Path,
    *,
    leading_dot_policy: Literal["allow", "deny", "qualified"] = "allow",
) -> dict[str, Any]:
    """Classify suffix assistance without reading responses or score data."""
    projected_runs = [
        _project_run(Path(run), leading_dot_policy=leading_dot_policy)
        for run in candidate_runs
    ]

    # Role information is intentionally loaded only after every activation has
    # been resolved from public state and the model-supplied tool argument.
    selection = json.loads(selection_manifest.read_text(encoding="utf-8"))
    roles = {str(item["id"]): str(item["role"]) for item in selection["items"]}
    expected_ids = set(roles)

    summaries = []
    for run_path, projections in projected_runs:
        observed_ids = {row["item_id"] for row in projections}
        if observed_ids != expected_ids:
            raise ValueError(
                f"Run {run_path} does not match the frozen selection manifest."
            )
        grouped = {"positive": 0, "negative": 0}
        first_reads = {"positive": 0, "negative": 0}
        for row in projections:
            role = roles[row["item_id"]]
            if row["first_file_read"] is not None:
                first_reads[role] += 1
            if row["suffix_assistance"]:
                grouped[role] += 1
        summaries.append(
            {
                "run": run_path.name,
                "items": len(projections),
                "first_file_reads": first_reads,
                "suffix_assistance": grouped,
            }
        )

    return {
        "schema_version": 1,
        "answer_blind": True,
        "leading_dot_policy": leading_dot_policy,
        "inputs_used": [
            "public state_setup file paths",
            "first model-supplied file_read argument",
            "selection roles loaded after resolution",
        ],
        "inputs_excluded": [
            "responses",
            "expected answers",
            "scorers",
            "pass bits",
            "tool results",
            "failure labels",
        ],
        "runs": summaries,
    }


def write_unique_suffix_activation_report(
    candidate_runs: Iterable[Path],
    selection_manifest: Path,
    output: Path,
    *,
    leading_dot_policy: Literal["allow", "deny", "qualified"] = "allow",
) -> dict[str, Any]:
    report = build_unique_suffix_activation_report(
        candidate_runs, selection_manifest, leading_dot_policy=leading_dot_policy
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _project_run(
    run_path: Path,
    *,
    leading_dot_policy: Literal["allow", "deny", "qualified"] = "allow",
) -> tuple[Path, list[dict[str, Any]]]:
    projections = []
    for input_path in sorted(run_path.glob("artifacts/**/iter-01/input.json")):
        public_input = json.loads(input_path.read_text(encoding="utf-8-sig"))
        test = public_input["test"]
        existing_paths = [
            str(item.get("path") or "")
            for item in test.get("state_setup", {}).get("files", [])
        ]
        first_read = _first_file_read(input_path.with_name("steps.jsonl"))
        projections.append(
            {
                "item_id": str(test["id"]),
                "first_file_read": first_read,
                "suffix_assistance": _would_apply_suffix_assistance(
                    first_read,
                    existing_paths,
                    leading_dot_policy=leading_dot_policy,
                ),
            }
        )
    return run_path, projections


def _first_file_read(steps_path: Path) -> str | None:
    for line in steps_path.read_text(encoding="utf-8-sig").splitlines():
        step = json.loads(line)
        if step.get("step_type") != "tool_call" or step.get("tool_name") != "file_read":
            continue
        arguments = json.loads(str(step.get("arguments") or "{}"))
        value = arguments.get("path")
        return str(value) if value is not None else None
    return None


def _would_apply_suffix_assistance(
    requested_path: str | None,
    existing_paths: list[str],
    *,
    leading_dot_policy: Literal["allow", "deny", "qualified"] = "allow",
) -> bool:
    if requested_path is None:
        return False
    normalized_separators = requested_path.strip().replace("\\", "/")
    if normalized_separators.startswith("./"):
        remainder = normalized_separators[2:]
        if leading_dot_policy == "deny":
            return False
        if leading_dot_policy == "qualified" and "/" not in remainder:
            return False
    requested = _normalize(requested_path)
    normalized_existing = {_normalize(path) for path in existing_paths}
    if requested is None or requested in normalized_existing:
        return False
    return resolve_unique_suffix(requested_path, existing_paths) is not None


def _normalize(value: str) -> str | None:
    text = value.strip().replace("\\", "/")
    if WINDOWS_ABSOLUTE.match(text):
        return None
    while text.startswith("./"):
        text = text[2:]
    segments = text.split("/")
    if any(segment in {"", ".", ".."} for segment in segments):
        return None
    path = PurePosixPath(text)
    if path.is_absolute():
        return None
    return str(path).casefold()
