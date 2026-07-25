from __future__ import annotations

from pathlib import Path

from benchrun.models import CaseDelta, ComparisonReport, read_run_record


SCORE_EPSILON = 0.001


def compare_runs(before_path: Path, after_path: Path) -> ComparisonReport:
    before = read_run_record(before_path)
    after = read_run_record(after_path)
    before_cases = {case.key: case for case in before.cases}
    after_cases = {case.key: case for case in after.cases}

    report = ComparisonReport(
        before_label=before.label,
        after_label=after.label,
        before_run_path=str(before_path),
        after_run_path=str(after_path),
        total_before=len(before.cases),
        total_after=len(after.cases),
        pass_rate_before=before.pass_rate,
        pass_rate_after=after.pass_rate,
        pass_rate_delta=after.pass_rate - before.pass_rate,
        average_score_before=before.average_score,
        average_score_after=after.average_score,
        average_score_delta=_delta(before.average_score, after.average_score),
        slowest_cases=sorted(
            after.cases,
            key=lambda case: case.latency_ms if case.latency_ms is not None else -1,
            reverse=True,
        )[:10],
    )

    for key in sorted(before_cases.keys() | after_cases.keys()):
        old = before_cases.get(key)
        new = after_cases.get(key)
        delta = CaseDelta(
            key=key,
            before=old,
            after=new,
            score_delta=_delta(
                old.overall_score if old else None,
                new.overall_score if new else None,
            ),
            status=_classify(old, new),
        )
        _append_delta(report, delta)

    return report


def _classify(old, new) -> str:
    if old is None:
        return "added"
    if new is None:
        return "removed"
    if old.passed and not new.passed:
        return "new_failure"
    if not old.passed and new.passed:
        return "resolved_failure"

    score_delta = _delta(old.overall_score, new.overall_score) or 0
    hard_gate_changed = sorted(old.hard_gates) != sorted(new.hard_gates)
    if hard_gate_changed and new.hard_gates:
        return "hard_gate_change"
    if score_delta < -SCORE_EPSILON:
        return "regression"
    if score_delta > SCORE_EPSILON:
        return "improvement"
    return "unchanged"


def _append_delta(report: ComparisonReport, delta: CaseDelta) -> None:
    match delta.status:
        case "added":
            report.added.append(delta)
        case "removed":
            report.removed.append(delta)
        case "new_failure":
            report.new_failures.append(delta)
        case "resolved_failure":
            report.resolved_failures.append(delta)
        case "hard_gate_change":
            report.hard_gate_changes.append(delta)
        case "regression":
            report.regressions.append(delta)
        case "improvement":
            report.improvements.append(delta)
        case _:
            report.unchanged.append(delta)


def _delta(before: float | None, after: float | None) -> float | None:
    if before is None or after is None:
        return None
    return after - before
