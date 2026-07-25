from __future__ import annotations

from pathlib import Path

from benchrun.models import CaseDelta, ComparisonReport, write_json


def write_comparison_report(report: ComparisonReport, markdown_path: Path) -> Path:
    markdown_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    json_path = markdown_path.with_suffix(".json")
    write_json(json_path, report)
    return json_path


def render_markdown(report: ComparisonReport) -> str:
    lines = [
        "# Benchmark Comparison",
        "",
        f"- Before: `{report.before_label}`",
        f"- After: `{report.after_label}`",
        f"- Pass rate: {_pct(report.pass_rate_before)} -> {_pct(report.pass_rate_after)} ({_signed_pct(report.pass_rate_delta)})",
        f"- Average score: {_score(report.average_score_before)} -> {_score(report.average_score_after)} ({_signed_score(report.average_score_delta)})",
        f"- Cases: {report.total_before} -> {report.total_after}",
        "",
    ]

    lines.extend(_section("New Failures", report.new_failures))
    lines.extend(_section("Regressions", report.regressions))
    lines.extend(_section("Resolved Failures", report.resolved_failures))
    lines.extend(_section("Improvements", report.improvements))
    lines.extend(_section("Hard Gate Changes", report.hard_gate_changes))
    lines.extend(_section("Added Cases", report.added))
    lines.extend(_section("Removed Cases", report.removed))
    lines.extend(_slowest_section(report))
    return "\n".join(lines).rstrip() + "\n"


def _section(title: str, deltas: list[CaseDelta]) -> list[str]:
    lines = [f"## {title}", ""]
    if not deltas:
        return lines + ["None.", ""]

    lines.extend(["| Case | Before | After | Delta | Notes |", "|---|---:|---:|---:|---|"])
    for delta in deltas:
        before = delta.before
        after = delta.after
        notes = _notes(delta)
        lines.append(
            f"| `{delta.key}` | {_score(before.overall_score if before else None)} "
            f"| {_score(after.overall_score if after else None)} "
            f"| {_signed_score(delta.score_delta)} | {notes} |"
        )
    lines.append("")
    return lines


def _slowest_section(report: ComparisonReport) -> list[str]:
    lines = ["## Slowest Cases", ""]
    if not report.slowest_cases:
        return lines + ["None.", ""]

    lines.extend(["| Case | Latency | Status | Score |", "|---|---:|---|---:|"])
    for case in report.slowest_cases:
        lines.append(
            f"| `{case.key}` | {_latency(case.latency_ms)} | {case.status or ''} | {_score(case.overall_score)} |"
        )
    lines.append("")
    return lines


def _notes(delta: CaseDelta) -> str:
    case = delta.after or delta.before
    if not case:
        return ""
    bits = []
    if case.hard_gates:
        bits.append("hard gates: " + ", ".join(case.hard_gates))
    if case.failure_labels:
        bits.append("labels: " + ", ".join(case.failure_labels))
    if case.problems:
        bits.append("; ".join(case.problems[:2]))
    return "<br>".join(bits)


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _signed_pct(value: float) -> str:
    return f"{value * 100:+.1f}pp"


def _score(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.3f}"


def _signed_score(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}"


def _latency(value: int | None) -> str:
    if value is None:
        return "n/a"
    return f"{value / 1000:.1f}s"
