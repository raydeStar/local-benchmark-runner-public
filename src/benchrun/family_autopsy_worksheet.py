from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

from benchrun.bank import BenchmarkCase, load_bank_cases, load_bank_spec
from benchrun.family_analysis import load_run_index
from benchrun.models import CaseResult, read_run_record


ARM_ORDER = {
    "harness_full": 0,
    "same_prompt_tools_direct": 1,
    "production_prompt_no_tools": 2,
    "raw": 3,
}
CAUSE_TAXONOMY = (
    "capability_floor",
    "scorer_artifact",
    "harness_defect",
    "fixture_defect",
    "infrastructure",
    "prompt_tax",
    "unknown",
)


def write_family_autopsy_worksheet(
    *,
    bank_root: Path,
    run_index_path: Path,
    family_analysis_path: Path,
    output_path: Path,
) -> Path:
    bank_root = bank_root.resolve()
    run_index_path = run_index_path.resolve()
    family_analysis_path = family_analysis_path.resolve()
    output_path = output_path.resolve()
    spec = load_bank_spec(bank_root)
    cases = {case.id: case for _, case in load_bank_cases(bank_root, spec)}
    by_family: dict[str, list[BenchmarkCase]] = defaultdict(list)
    for case in cases.values():
        by_family[case.family].append(case)
    for family_cases in by_family.values():
        family_cases.sort(key=lambda case: (case.mutation, case.id))

    index = load_run_index(run_index_path)
    analysis = json.loads(family_analysis_path.read_text(encoding="utf-8-sig"))
    missing = analysis.get("missing_failure_autopsies")
    if not isinstance(missing, list):
        raise ValueError("Family analysis lacks missing_failure_autopsies")

    model_order: dict[str, int] = {}
    for entry in sorted((row for row in index.runs if row.accepted), key=lambda row: row.sequence):
        model_order.setdefault(entry.model, len(model_order))

    loaded: dict[tuple[str, str, int], tuple[Path, dict[str, CaseResult]]] = {}
    for entry in index.runs:
        if not entry.accepted:
            continue
        run_path = (run_index_path.parent / entry.path).resolve()
        record = read_run_record(run_path)
        loaded[(entry.model, entry.arm, entry.repeat)] = (
            run_path,
            {case.test_id: case for case in record.cases},
        )

    rows = sorted(
        missing,
        key=lambda row: (
            model_order.get(str(row["model"]), 999),
            ARM_ORDER.get(str(row["arm"]), 999),
            str(row["family"]),
        ),
    )
    lines = [
        "# sealed-2026s3 family autopsy worksheet",
        "",
        f"- Campaign: `{analysis.get('campaign_id', index.campaign_id)}`",
        f"- Failing model/arm/family cells: `{len(rows)}`",
        "- Unit: one row per model / arm / family that failed strict family scoring in either repeat.",
        "- Patterns preserve mutation order `a/b/c/d`; both accepted repeats are shown.",
        "- Frozen run records and scores are read-only.",
        "",
        "Choose exactly one cause:",
        "",
        "`" + " | ".join(CAUSE_TAXONOMY) + "`",
        "",
    ]

    current_model: str | None = None
    current_arm: str | None = None
    for row in rows:
        model = str(row["model"])
        arm = str(row["arm"])
        family = str(row["family"])
        if model != current_model:
            lines.extend([f"## {model}", ""])
            current_model = model
            current_arm = None
        if arm != current_arm:
            lines.extend(
                [
                    f"### {arm}",
                    "",
                    "| Family | Category | Mutation pass pattern | Four per-case traces | Cause |",
                    "|---|---|---|---|---|",
                ]
            )
            current_arm = arm

        patterns: list[str] = []
        trace_groups: list[str] = []
        sqlite_infrastructure = False
        repeats = sorted(
            repeat
            for candidate_model, candidate_arm, repeat in loaded
            if candidate_model == model and candidate_arm == arm
        )
        for repeat in repeats:
            _, run_cases = loaded[(model, arm, repeat)]
            family_cases = by_family.get(family, [])
            pass_pattern: list[str] = []
            traces: list[str] = []
            for case in family_cases:
                result = run_cases.get(case.id)
                pass_pattern.append("P" if result is not None and result.passed else "F")
                if result is not None:
                    traces.append(
                        _trace_link(
                            case=case,
                            result=result,
                            output_path=output_path,
                            workspace_root=bank_root.parents[2],
                        )
                    )
                    sqlite_infrastructure = sqlite_infrastructure or bool(
                        model == "luna"
                        and arm == "same_prompt_tools_direct"
                        and family == "no_action_ambiguous_delete"
                        and result.runtime_error
                        and "SqliteException" in result.runtime_error
                    )
                else:
                    traces.append(f"`{case.mutation}: missing`")
            patterns.append(f"r{repeat}: {'/'.join(pass_pattern)}")
            trace_groups.append(f"r{repeat}: " + " ".join(traces))

        category = by_family[family][0].category if by_family.get(family) else "unknown"
        cause = "cause: infrastructure" if sqlite_infrastructure else "cause: "
        lines.append(
            "| "
            + " | ".join(
                [
                    f"`{family}`",
                    f"`{category}`",
                    "<br>".join(patterns),
                    "<br>".join(trace_groups),
                    cause,
                ]
            )
            + " |"
        )
    lines.append("")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def _trace_link(
    *,
    case: BenchmarkCase,
    result: CaseResult,
    output_path: Path,
    workspace_root: Path,
) -> str:
    candidates: list[Path] = []
    if result.steps_path:
        candidates.append(Path(result.steps_path))
    if result.artifact_path:
        artifact = Path(result.artifact_path)
        candidates.append(artifact / f"{case.id}.json")
        # Preflight infrastructure failures may have no per-case artifact.
        # Their immutable CaseResult is still available in the run record.
        candidates.append(artifact.parent / "run.json")
    if result.score_path:
        candidates.append(Path(result.score_path))
    if result.final_path:
        candidates.append(Path(result.final_path))

    for candidate in candidates:
        resolved = candidate if candidate.is_absolute() else (workspace_root / candidate).resolve()
        if resolved.exists():
            relative = os.path.relpath(resolved, output_path.parent).replace("\\", "/")
            return f"[{case.mutation}]({relative})"
    return f"`{case.mutation}: trace unavailable`"
