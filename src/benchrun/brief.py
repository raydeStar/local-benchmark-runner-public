from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_leaderboard_brief(source: Path, out: Path) -> Path:
    payload = json.loads(source.read_text(encoding="utf-8-sig"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_render_brief(payload, source), encoding="utf-8")
    return out


def _render_brief(payload: dict[str, Any], source: Path) -> str:
    with_harness = payload.get("with_harness") or {}
    without_harness = payload.get("without_harness") or {}
    preflight = payload.get("preflight") or {}
    snapshot = payload.get("leaderboard_snapshot") or []
    scorecard = payload.get("scorecard") or []

    lines = [
        "# Leaderboard Brief",
        "",
        f"Source: `{source}`",
        "",
        "## Harness Impact",
        "",
        "| Lane | Score | Pass rate | Cases | Model |",
        "| --- | ---: | ---: | ---: | --- |",
        _run_row("With harness", with_harness),
        _run_row("Raw model", without_harness),
        "",
        f"- Score delta: `{_signed_delta(_num(with_harness.get('average_score')) - _num(without_harness.get('average_score')))}`",
        f"- Pass-rate delta: `{_signed_pct(_num(with_harness.get('pass_rate')) - _num(without_harness.get('pass_rate')))}`",
        "",
        "## Leaderboard Snapshot",
        "",
        "| Benchmark | Score | Samples | Status | Next action |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    lines.extend(_snapshot_row(row) for row in snapshot)
    lines.extend(
        [
            "",
            "## Machine Readiness",
            "",
            f"- Ready checks: `{preflight.get('ok', 'n/a')}`",
            f"- Warnings: `{preflight.get('warn', 'n/a')}`",
            f"- Blocked: `{preflight.get('blocked', 'n/a')}`",
            "",
            "| Check | Status | Next action |",
            "| --- | --- | --- |",
        ]
    )
    readiness_rows = [
        check
        for check in preflight.get("checks", [])
        if isinstance(check, dict) and check.get("status") != "ok"
    ]
    if readiness_rows:
        lines.extend(_preflight_row(row) for row in readiness_rows)
    else:
        lines.append("| None | ok |  |")

    lines.extend(
        [
            "",
            "## Harness Proxy Rows",
            "",
            "| Proxy | With harness | Raw model | Delta |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    lines.extend(_scorecard_row(row) for row in scorecard)
    lines.extend(
        [
            "",
            "## Recommended Next Steps",
            "",
        ]
    )
    lines.extend(_next_steps(payload))
    return "\n".join(lines) + "\n"


def _run_row(label: str, row: dict[str, Any]) -> str:
    cases = row.get("cases")
    passed = row.get("passed")
    case_text = f"{passed}/{cases}" if passed is not None and cases is not None else "n/a"
    return (
        f"| {label} | {_fmt(row.get('average_score'))} | {_pct(row.get('pass_rate'))} | "
        f"{case_text} | {_cell(row.get('model'))} |"
    )


def _snapshot_row(row: dict[str, Any]) -> str:
    return (
        f"| {_cell(row.get('benchmark'))} | {_cell(row.get('score'))} | {_cell(row.get('samples'))} | "
        f"{_cell(row.get('status'))} | {_cell(row.get('next_action'))} |"
    )


def _preflight_row(row: dict[str, Any]) -> str:
    return (
        f"| {_cell(row.get('name'))} | {_cell(row.get('status'))} | "
        f"{_cell(row.get('next_action') or row.get('detail'))} |"
    )


def _scorecard_row(row: dict[str, Any]) -> str:
    return (
        f"| {_cell(row.get('benchmark'))} | {_fmt(row.get('with_harness_score'))} | "
        f"{_fmt(row.get('without_harness_score'))} | {_signed_delta(row.get('delta'))} |"
    )


def _next_steps(payload: dict[str, Any]) -> list[str]:
    preflight = payload.get("preflight") or {}
    blocked = [
        check
        for check in preflight.get("checks", [])
        if isinstance(check, dict) and check.get("status") == "blocked"
    ]
    warnings = [
        check
        for check in preflight.get("checks", [])
        if isinstance(check, dict) and check.get("status") == "warn"
    ]
    steps = []
    for check in blocked + warnings:
        action = check.get("next_action")
        if action:
            steps.append(f"- {action}")
    if not steps:
        steps.append("- Run the next configured full reference lane and regenerate the dashboard.")
    return steps


def _fmt(value: Any) -> str:
    if not isinstance(value, int | float):
        return "n/a"
    return f"{float(value):.3f}"


def _pct(value: Any) -> str:
    if not isinstance(value, int | float):
        return "n/a"
    return f"{float(value) * 100:.1f}%"


def _signed_pct(value: float) -> str:
    return f"{value * 100:+.1f}pp"


def _signed_delta(value: Any) -> str:
    if not isinstance(value, int | float):
        return "n/a"
    return f"{float(value):+.3f}"


def _num(value: Any) -> float:
    return float(value) if isinstance(value, int | float) else 0.0


def _cell(value: Any) -> str:
    text = "n/a" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ")
