from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from benchrun.models import RunRecord, read_run_record


COMMONS_FIVE = [
    {
        "benchmark": "MMLU-Pro",
        "lane": "broad knowledge and reasoning",
        "expected_samples": 12032,
        "next_action": "For local iteration run `benchrun reference benchmark mmlu-pro-lfm-hf-sample-140 --config bench-lfm-leaderboard.yml --label lfm-mmlu-pro-sample-140`; use `--allow-long-run` only for the full 12032-sample lane.",
    },
    {
        "benchmark": "GPQA Diamond",
        "lane": "hard science reasoning",
        "expected_samples": 198,
        "next_action": "Run `benchrun reference gpqa-diamond --config bench-lfm-leaderboard.yml --full`.",
    },
    {
        "benchmark": "AIME 2025",
        "lane": "competition math",
        "expected_samples": 30,
        "next_action": "Run `benchrun reference aime25 --config bench-lfm-leaderboard.yml --full`.",
    },
    {
        "benchmark": "SWE-bench Verified",
        "lane": "real issue repair",
        "expected_samples": 500,
        "next_action": "Grow predictions with `benchrun reference swebench-verified-next --config bench-lfm-leaderboard.yml --base-name swebench-verified-lfm-full`, then run official eval.",
    },
    {
        "benchmark": "IFEval",
        "lane": "instruction following",
        "expected_samples": 541,
        "next_action": "Run `benchrun reference benchmark ifeval-lfm-unsloth-full --config bench-lfm-leaderboard.yml --label lfm-ifeval-full`.",
    },
]

BENCHMARK_ORDER = {
    spec["benchmark"]: index
    for index, spec in enumerate(COMMONS_FIVE)
}
BENCHMARK_ORDER.update(
    {
        "MMLU": 100,
        "MMLU (standard)": 100,
        "MMLU high school mathematics": 101,
        "IFBench": 110,
        "Multi-IF": 111,
        "BFCLv3": 112,
    }
)


def write_leaderboard_scorecard(
    run_paths: list[Path],
    output: Path,
    *,
    preflight_path: Path | None = None,
    comparison_path: Path | None = None,
    title: str = "LFM 2.5 1.2B Real Benchmark Scorecard",
) -> Path:
    records = [read_run_record(path) for path in run_paths]
    rows = [_reference_row(record) for record in records]
    rows = sorted(rows, key=lambda row: (BENCHMARK_ORDER.get(row["benchmark"], 999), row["benchmark"]))
    headline_rows = _headline_rows(rows)
    diagnostic_rows = [
        row
        for row in rows
        if row["benchmark"] not in {spec["benchmark"] for spec in COMMONS_FIVE}
    ]
    preflight = _load_preflight(preflight_path)
    payload = {
        "title": title,
        "rows": rows,
        "headline_rows": headline_rows,
        "diagnostic_rows": diagnostic_rows,
        "preflight": preflight,
        "comparison": _load_comparison(comparison_path),
        "summary": _summary(headline_rows, preflight),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(_render(payload), encoding="utf-8")
    json_path = output.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return json_path


def _reference_row(record: RunRecord) -> dict[str, Any]:
    case = _primary_case(record)
    metadata = record.metadata
    expected = _as_int(metadata.get("expected_samples"))
    sample_len = _sample_len(record, case)
    score = case.overall_score if case and case.overall_score is not None else None
    benchmark = str(metadata.get("benchmark_family") or record.target)
    status = _status(record, sample_len, expected, score)
    return {
        "label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "role": _row_role(record),
        "benchmark": benchmark,
        "task": metadata.get("official_task") or (case.test_id if case else record.target),
        "dataset": metadata.get("dataset"),
        "model": metadata.get("model_name") or metadata.get("model"),
        "score": score,
        "score_kind": metadata.get("score_kind"),
        "samples": sample_len,
        "expected_samples": expected,
        "coverage": sample_len / expected if sample_len is not None and expected else None,
        "status": status,
        "leaderboard_comparable": bool(metadata.get("leaderboard_comparable")),
        "methodology": metadata.get("methodology"),
        "notes": metadata.get("notes"),
        "source_url": metadata.get("source_url"),
        "exit_code": record.exit_code,
        "case_status": case.status if case else "missing",
        "metric_scores": case.metric_scores if case else {},
        "problems": case.problems if case else [],
        "failure_labels": case.failure_labels if case else [],
        "run_path": str(record.artifact_path or ""),
    }


def _headline_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    headline = []
    for spec in COMMONS_FIVE:
        base = _best_row_for_benchmark(rows, str(spec["benchmark"]), role="base")
        harness = _best_row_for_benchmark(rows, str(spec["benchmark"]), role="harness")
        row = dict(base if base else _missing_row(spec))
        if harness:
            row.update(
                {
                    "harness_score": harness.get("score"),
                    "harness_status": harness.get("status"),
                    "harness_samples": harness.get("samples"),
                    "harness_expected_samples": harness.get("expected_samples"),
                    "harness_coverage": harness.get("coverage"),
                    "harness_methodology": harness.get("methodology"),
                    "harness_notes": harness.get("notes"),
                    "harness_label": harness.get("label"),
                    "harness_model": harness.get("model"),
                }
            )
        else:
            row.update(
                {
                    "harness_score": None,
                    "harness_status": "not run",
                    "harness_samples": None,
                    "harness_expected_samples": spec["expected_samples"],
                    "harness_coverage": None,
                    "harness_methodology": None,
                    "harness_notes": "Run the matching Sir Thaddeus benchmark adapter for this row.",
                    "harness_label": None,
                    "harness_model": None,
                }
            )
        headline.append(row)
    return headline


def _best_row_for_benchmark(rows: list[dict[str, Any]], benchmark: str, *, role: str) -> dict[str, Any] | None:
    candidates = [row for row in rows if row["benchmark"] == benchmark and row.get("role") == role]
    if not candidates:
        return None
    return sorted(candidates, key=_row_rank)[0]


def _row_role(record: RunRecord) -> str:
    if record.adapter == "sir-thaddeus-benchmark":
        return "harness"
    return "base"


def _row_rank(row: dict[str, Any]) -> tuple[int, float]:
    status_rank = {
        "ready": 0,
        "methodology check": 1,
        "pilot": 2,
        "error": 3,
        "not run": 4,
    }
    coverage = row.get("coverage")
    return (status_rank.get(str(row.get("status")), 99), -(float(coverage) if coverage else 0.0))


def _missing_row(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "label": None,
        "target": None,
        "adapter": None,
        "role": "base",
        "benchmark": spec["benchmark"],
        "task": spec["lane"],
        "dataset": None,
        "model": None,
        "score": None,
        "score_kind": None,
        "samples": None,
        "expected_samples": spec["expected_samples"],
        "coverage": None,
        "status": "not run",
        "leaderboard_comparable": False,
        "methodology": "Commons headline benchmark is configured as a required row, but no run artifact was supplied.",
        "notes": spec["next_action"],
        "source_url": None,
        "exit_code": None,
        "case_status": "missing",
        "metric_scores": {},
        "problems": [spec["next_action"]],
        "failure_labels": [],
        "run_path": "",
    }


def _primary_case(record: RunRecord):
    if not record.cases:
        return None
    if record.adapter == "sir-thaddeus-benchmark":
        return _sir_benchmark_case(record)
    task = str(record.metadata.get("official_task") or "")
    family = str(record.metadata.get("benchmark_family") or "")
    if family in {"MMLU", "MMLU-Pro"}:
        aggregate_id = "mmlu_pro" if family == "MMLU-Pro" else "mmlu"
        aggregate = next((case for case in record.cases if case.test_id == aggregate_id), None)
        if aggregate:
            return aggregate
    if "swebench.harness.run_evaluation" in task:
        return _official_swebench_case(record)
    return record.cases[0]


def _sir_benchmark_case(record: RunRecord):
    family = str(record.metadata.get("benchmark_family") or "")
    if family == "IFEval":
        aggregate = _sir_ifeval_case(record)
        if aggregate:
            return aggregate
    scored = [case for case in record.cases if case.overall_score is not None]
    first = record.cases[0]
    if not scored:
        return first
    score = sum(float(case.overall_score) for case in scored) / len(scored)
    first.overall_score = score
    first.passed = all(case.passed for case in scored)
    first.status = "pass" if first.passed else "score"
    first.metric_scores = {
        **first.metric_scores,
        "case_count": float(len(record.cases)),
        "scored_cases": float(len(scored)),
        "pass_rate": sum(1 for case in scored if case.passed) / len(scored),
        "average_harness_score": score,
    }
    return first


def _sir_ifeval_case(record: RunRecord):
    scored = [case for case in record.cases if case.metric_scores]
    if not scored:
        return record.cases[0] if record.cases else None
    first = record.cases[0]
    metric_names = [
        "prompt_level_strict_acc,none",
        "inst_level_strict_acc,none",
        "prompt_level_loose_acc,none",
        "inst_level_loose_acc,none",
    ]
    metric_scores = {
        name: sum(float(case.metric_scores.get(name) or 0.0) for case in scored) / len(scored)
        for name in metric_names
    }
    metric_scores["ifeval_average"] = sum(metric_scores.values()) / len(metric_scores)
    metric_scores["case_count"] = float(len(record.cases))
    metric_scores["scored_cases"] = float(len(scored))
    first.overall_score = metric_scores["ifeval_average"]
    first.passed = False
    first.status = "score"
    first.profile = "ifeval"
    first.metric_scores = metric_scores
    return first


def _official_swebench_case(record: RunRecord):
    submitted = 0.0
    resolved = 0.0
    total = 0.0
    completed = 0.0
    for case in record.cases:
        metrics = case.metric_scores
        submitted = max(submitted, float(metrics.get("submitted_instances") or 0))
        total = max(total, float(metrics.get("total_instances") or 0))
        completed = max(completed, float(metrics.get("completed_instances") or 0))
        resolved += 1.0 if case.passed else 0.0
    score = resolved / submitted if submitted else 0.0
    first = record.cases[0]
    first.overall_score = score
    first.metric_scores = {
        **first.metric_scores,
        "resolved": score,
        "submitted_instances": submitted or float(len(record.cases)),
        "completed_instances": completed,
        "total_instances": total or submitted or float(len(record.cases)),
    }
    return first


def _sample_len(record: RunRecord, case) -> int | None:
    if case is None:
        return None
    metrics = case.metric_scores
    if "submitted_instances" in metrics:
        return int(float(metrics["submitted_instances"]))
    if "sample_len" in metrics:
        return int(float(metrics["sample_len"]))
    return len(record.cases)


def _status(record: RunRecord, sample_len: int | None, expected: int | None, score: float | None) -> str:
    if score is None:
        return "error"
    if record.exit_code != 0 and record.adapter != "sir-thaddeus-benchmark":
        return "error"
    if expected and sample_len is not None and sample_len < expected:
        return "pilot"
    if not record.metadata.get("leaderboard_comparable"):
        return "methodology check"
    return "ready"


def _summary(rows: list[dict[str, Any]], preflight: dict[str, Any] | None) -> dict[str, Any]:
    complete_pairs = sum(1 for row in rows if _has_complete_pair(row))
    leaderboard_ready_pairs = sum(
        1 for row in rows if row["status"] == "ready" and row.get("harness_status") == "ready"
    )
    total = len(rows)
    return {
        "total": total,
        "ready": sum(1 for row in rows if row["status"] == "ready"),
        "pilot": sum(1 for row in rows if row["status"] == "pilot"),
        "methodology_check": sum(1 for row in rows if row["status"] == "methodology check"),
        "error": sum(1 for row in rows if row["status"] == "error"),
        "not_run": sum(1 for row in rows if row["status"] == "not run"),
        "complete_pairs": complete_pairs,
        "leaderboard_ready_pairs": leaderboard_ready_pairs,
        "incomplete_pairs": total - complete_pairs,
        "harness_ready": sum(1 for row in rows if row.get("harness_status") == "ready"),
        "harness_partial": sum(1 for row in rows if row.get("harness_status") in {"pilot", "methodology check"}),
        "harness_missing": sum(1 for row in rows if row.get("harness_status") == "not run"),
        "preflight_warn": 0 if not preflight else sum(1 for check in preflight["checks"] if check["status"] == "warn"),
        "preflight_blocked": 0 if not preflight else sum(1 for check in preflight["checks"] if check["status"] == "blocked"),
    }


def _has_complete_pair(row: dict[str, Any]) -> bool:
    return (
        row.get("score") is not None
        and row.get("harness_score") is not None
        and _coverage_complete(row.get("samples"), row.get("expected_samples"))
        and _coverage_complete(row.get("harness_samples"), row.get("harness_expected_samples"))
        and row.get("status") not in {"error", "not run"}
        and row.get("harness_status") not in {"error", "not run"}
    )


def _coverage_complete(samples: Any, expected: Any) -> bool:
    sample_count = _as_int(samples)
    expected_count = _as_int(expected)
    return sample_count is not None and expected_count is not None and sample_count >= expected_count


def _load_preflight(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    checks = payload.get("checks") if isinstance(payload.get("checks"), list) else []
    return {
        "path": str(path),
        "checks": [
            {
                "name": str(check.get("name", "check")),
                "status": str(check.get("status", "blocked")),
                "detail": str(check.get("detail", "")),
                "next_action": check.get("next_action"),
            }
            for check in checks
            if isinstance(check, dict)
        ],
    }


def _load_comparison(path: Path | None) -> dict[str, Any] | None:
    if path is None or not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    rollups = payload.get("rollups") if isinstance(payload.get("rollups"), list) else []
    raw = _rollup(rollups, "raw")
    full = _rollup(rollups, "harness_full")
    no_tools = _rollup(rollups, "harness_no_tools")
    rows = payload.get("comparisons") if isinstance(payload.get("comparisons"), list) else []
    full_rows = [row for row in rows if row.get("harness_mode") == "harness_full"]
    return {
        "path": str(path),
        "target": (raw or full or {}).get("target") or (raw or full or {}).get("suite_id"),
        "raw_score": _score_from_rollup(raw),
        "harness_full_score": _score_from_rollup(full),
        "harness_no_tools_score": _score_from_rollup(no_tools),
        "paired_n": int((full or {}).get("n") or 0),
        "data_kind": (raw or full or {}).get("data_kind"),
        "rows": [
            {
                "suite": str(row.get("suite_id") or ""),
                "raw_score": row.get("raw_score"),
                "harness_score": row.get("harness_score"),
                "delta": row.get("delta"),
                "paired_n": row.get("paired_n"),
                "delta_ci": row.get("delta_ci"),
            }
            for row in full_rows
        ],
    }


def _rollup(rollups: list[dict[str, Any]], mode: str) -> dict[str, Any] | None:
    return next((row for row in rollups if row.get("mode") == mode), None)


def _score_from_rollup(row: dict[str, Any] | None) -> float | None:
    if not row:
        return None
    value = row.get("score")
    return float(value) if value is not None else None


def _render(payload: dict[str, Any]) -> str:
    title = _escape(payload["title"])
    rows = payload["headline_rows"]
    diagnostic_rows = payload.get("diagnostic_rows", [])
    comparison = payload.get("comparison")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    :root {{ color-scheme: light; --ink:#172033; --muted:#5d6b82; --line:#d7e0ea; --panel:#ffffff; --bg:#f6f8fb; --blue:#1f6fb2; --teal:#0f766e; --green:#087f5b; --amber:#b66b00; --red:#c92a2a; --slate:#475569; --violet:#6d5bd0; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; font:14px/1.5 Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif; color:var(--ink); background:var(--bg); }}
    main {{ max-width:1180px; margin:0 auto; padding:30px 22px 54px; }}
    header {{ display:grid; grid-template-columns:minmax(0,1fr) 260px; gap:28px; align-items:end; padding:10px 0 22px; border-bottom:1px solid var(--line); }}
    h1 {{ margin:0; font-size:38px; line-height:1.05; letter-spacing:0; max-width:840px; }}
    h2 {{ margin:34px 0 12px; font-size:20px; }}
    p {{ margin:8px 0 0; color:var(--muted); max-width:820px; }}
    .stamp {{ color:var(--muted); text-align:right; min-width:180px; }}
    .hero-stat {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px; text-align:right; }}
    .hero-stat .value {{ font-size:28px; color:var(--amber); }}
    .gate {{ margin:22px 0; background:#fff9db; border:1px solid #ffe8a3; border-radius:8px; padding:16px; }}
    .gate strong {{ display:block; font-size:18px; color:var(--amber); }}
    .gate ul {{ margin:10px 0 0; padding-left:18px; color:var(--muted); }}
    .cards {{ display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:12px; margin:22px 0; }}
    .card {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:14px; }}
    .label {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.04em; }}
    .value {{ font-size:26px; font-weight:750; margin-top:4px; }}
    .score-wall {{ margin:22px 0; }}
    .panel {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:16px; }}
    .panel h2 {{ margin:0 0 4px; }}
    .panel p {{ margin-bottom:14px; }}
    .bench-bars {{ display:grid; gap:14px; margin-top:14px; }}
    .bench-row {{ display:grid; grid-template-columns:150px minmax(0,1fr); gap:12px; align-items:center; }}
    .bench-name {{ font-weight:780; }}
    .bench-lines {{ display:grid; gap:5px; }}
    .bench-line {{ display:grid; grid-template-columns:88px minmax(0,1fr) 58px 104px; gap:8px; align-items:center; color:var(--muted); font-size:12px; }}
    .bench-line small {{ display:block; color:var(--muted); font-size:11px; }}
    .bench-line b {{ color:var(--ink); font-variant-numeric:tabular-nums; text-align:right; }}
    .track {{ height:14px; background:#e8eef5; border-radius:999px; overflow:hidden; }}
    .track-fill {{ height:100%; background:linear-gradient(90deg,var(--blue),var(--teal)); }}
    .track-fill.base {{ background:linear-gradient(90deg,var(--blue),var(--teal)); }}
    .track-fill.harness {{ background:var(--blue); }}
    .track-fill.pending {{ background:transparent; }}
    .score-num {{ font-weight:780; font-variant-numeric:tabular-nums; text-align:right; }}
    .paired-chart {{ display:grid; gap:12px; margin-top:14px; }}
    .pair-row {{ display:grid; grid-template-columns:144px minmax(0,1fr); gap:12px; align-items:center; }}
    .pair-label {{ font-weight:740; }}
    .pair-bars {{ display:grid; gap:5px; }}
    .pair-line {{ display:grid; grid-template-columns:72px minmax(0,1fr) 54px; gap:8px; align-items:center; color:var(--muted); font-size:12px; }}
    .pair-track {{ height:9px; background:#edf2f7; border-radius:999px; overflow:hidden; }}
    .pair-fill.base {{ height:100%; background:var(--amber); }}
    .pair-fill.harness {{ height:100%; background:var(--blue); }}
    .ceiling-risk {{ display:inline-block; color:var(--amber); font-weight:780; margin-left:8px; }}
    .proxy-flags {{ display:flex; flex-wrap:wrap; gap:6px; margin-top:3px; }}
    .proxy-flag {{ display:inline-block; border-radius:999px; padding:2px 7px; font-size:11px; font-weight:760; background:#edf2f7; color:var(--slate); }}
    .proxy-flag.warn {{ background:#fff2cc; color:var(--amber); }}
    .proxy-flag.bad {{ background:#ffe3e3; color:var(--red); }}
    .delta-pos {{ color:var(--green); font-weight:780; }}
    .delta-neg {{ color:var(--red); font-weight:780; }}
    .legend {{ display:flex; gap:14px; align-items:center; color:var(--muted); font-size:12px; margin-top:10px; }}
    .swatch {{ display:inline-block; width:22px; height:8px; border-radius:999px; margin-right:5px; vertical-align:middle; }}
    .swatch.base {{ background:var(--amber); }}
    .swatch.harness {{ background:var(--blue); }}
    details.proxy-diagnostics {{ background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:14px 16px; margin-top:10px; }}
    details.proxy-diagnostics summary {{ cursor:pointer; font-weight:780; }}
    table {{ width:100%; border-collapse:collapse; background:var(--panel); border:1px solid var(--line); border-radius:8px; overflow:hidden; }}
    th, td {{ padding:13px 14px; border-bottom:1px solid var(--line); vertical-align:top; text-align:left; }}
    th {{ background:#eaf0f6; color:#2e3c50; font-size:12px; text-transform:uppercase; letter-spacing:.04em; }}
    tr:last-child td {{ border-bottom:0; }}
    .bench {{ font-weight:760; font-size:15px; }}
    .sub {{ color:var(--muted); font-size:12px; margin-top:2px; }}
    .score {{ font-weight:780; font-size:18px; }}
    .bar {{ height:8px; background:#edf2f7; border-radius:999px; overflow:hidden; margin-top:7px; min-width:132px; }}
    .fill {{ height:100%; background:var(--blue); }}
    .badge {{ display:inline-flex; align-items:center; border-radius:999px; padding:3px 9px; font-size:12px; font-weight:700; }}
    .ready {{ background:#d3f9d8; color:var(--green); }}
    .pilot {{ background:#fff3bf; color:var(--amber); }}
    .methodology-check {{ background:#e7f5ff; color:var(--blue); }}
    .error {{ background:#ffe3e3; color:var(--red); }}
    .not-run {{ background:#e2e8f0; color:var(--slate); }}
    .metrics {{ display:flex; flex-wrap:wrap; gap:6px; }}
    .pill {{ border:1px solid var(--line); border-radius:999px; padding:3px 8px; color:#334155; background:#f8fafc; font-size:12px; }}
    .note {{ color:var(--muted); max-width:330px; }}
    .warnings td:first-child {{ font-weight:700; }}
    footer {{ color:var(--muted); margin-top:24px; font-size:12px; }}
    @media (max-width: 920px) {{ header {{ display:block; }} .hero-stat, .stamp {{ text-align:left; margin-top:12px; }} .cards {{ grid-template-columns:repeat(2, minmax(0,1fr)); }} .bench-row {{ grid-template-columns:1fr; gap:5px; }} .bench-line {{ grid-template-columns:78px minmax(0,1fr) 58px; }} .bench-line .badge {{ display:none; }} .score-num {{ text-align:left; }} table {{ display:block; overflow-x:auto; }} }}
  </style>
</head>
<body>
<main>
  <header>
    <div>
      <h1>{title}</h1>
      <p>The headline is the commons five: MMLU-Pro, GPQA Diamond, AIME 2025, SWE-bench Verified, and IFEval. These are broad, recognizable rows that appear across modern model cards often enough to be useful without turning the report into benchmark soup.</p>
    </div>
    {_hero_stat(payload["summary"])}
  </header>
  {_readiness_banner(rows, payload["summary"])}
  {_score_wall(rows, comparison, payload["summary"])}
  <h2>Commons Five</h2>
  {_result_table(rows)}
  {_diagnostic_section(diagnostic_rows)}
  <h2>Harness Diagnostics</h2>
  {_comparison_section(payload.get("comparison"))}
  <h2>Readiness</h2>
  {_preflight_table(payload.get("preflight"))}
  <footer>Scores are local measurements for the configured model/runtime. SWE-bench remains pilot-only until the 500-instance prediction file is generated and evaluated.</footer>
</main>
</body>
</html>
"""


def _hero_stat(summary: dict[str, Any]) -> str:
    gate = "Ready" if summary["complete_pairs"] == summary["total"] and summary["preflight_blocked"] == 0 else "Not ready"
    return (
        '<aside class="hero-stat">'
        '<div class="label">Benchmark gate</div>'
        f'<div class="value">{_escape(gate)}</div>'
        f'<div class="sub">{summary["complete_pairs"]}/{summary["total"]} full before/after rows</div>'
        '</aside>'
    )


def _readiness_banner(rows: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    if summary["complete_pairs"] == summary["total"] and summary["preflight_blocked"] == 0:
        return (
            '<section class="gate">'
            '<div class="label">Decision</div>'
            '<strong>Ready as a benchmark gate</strong>'
            '<p>All commons rows have full before/after coverage. Remaining warnings should still be reviewed before public claims.</p>'
            '</section>'
        )
    blockers = [_row_blocker(row) for row in rows if _row_blocker(row)]
    items = "".join(f"<li>{_escape(blocker)}</li>" for blocker in blockers[:4])
    return (
        '<section class="gate">'
        '<div class="label">Decision</div>'
        '<strong>Not ready as a final benchmark gate</strong>'
        '<p>The report is useful for engineering direction, but it should not be presented as the complete commons benchmark suite yet.</p>'
        f'<ul>{items}</ul>'
        '</section>'
    )


def _row_blocker(row: dict[str, Any]) -> str | None:
    benchmark = str(row.get("benchmark") or "row")
    if not _coverage_complete(row.get("samples"), row.get("expected_samples")):
        return f"{benchmark}: base lane is partial ({_coverage(row.get('samples'), row.get('expected_samples'))})."
    if row.get("harness_score") is None:
        return f"{benchmark}: with-harness lane has not run."
    if not _coverage_complete(row.get("harness_samples"), row.get("harness_expected_samples")):
        return f"{benchmark}: with-harness lane is partial ({_coverage(row.get('harness_samples'), row.get('harness_expected_samples'))})."
    if row.get("status") == "methodology check" or row.get("harness_status") == "methodology check":
        return f"{benchmark}: scoring is full but still marked methodology check."
    return None


def _score_wall(
    rows: list[dict[str, Any]],
    comparison: dict[str, Any] | None,
    summary: dict[str, Any],
) -> str:
    return (
        '<section class="score-wall">'
        '<div class="panel"><h2>Headline Scores</h2>'
        '<p>Leaderboard-style base scores plus matching Sir Thaddeus harness lanes. Harness cells stay marked not run until that exact benchmark-derived adapter has run.</p>'
        + _benchmark_bar_chart(rows)
        + '</div>'
        '</section>'
        + _summary_cards(summary)
    )


def _benchmark_bar_chart(rows: list[dict[str, Any]]) -> str:
    body = "".join(_benchmark_pair_row(row) for row in rows)
    return f'<div class="bench-bars">{body}</div>'


def _benchmark_pair_row(row: dict[str, Any]) -> str:
    harness_score = row.get("harness_score")
    harness_status = str(row.get("harness_status") or "not run")
    harness_label = _score(harness_score) if harness_score is not None else "not run"
    base_coverage = _coverage(row.get("samples"), row.get("expected_samples"))
    harness_coverage = _coverage(row.get("harness_samples"), row.get("harness_expected_samples"))
    harness_marker = _ceiling_marker(harness_score)
    return (
        '<div class="bench-row">'
        f'<div><div class="bench-name">{_escape(row["benchmark"])}</div><div class="sub">{_escape(row["status"])}</div></div>'
        '<div class="bench-lines">'
        '<div class="bench-line">'
        f'<span>Base<small>{_escape(base_coverage)}</small></span>'
        f'<div class="track"><div class="track-fill base" style="width:{_percent(row.get("score"))}%"></div></div>'
        f'<b>{_score(row.get("score"))}</b>'
        f'<div>{_badge(row["status"])}</div>'
        '</div>'
        '<div class="bench-line">'
        f'<span>With harness<small>{_escape(harness_coverage)}</small></span>'
        f'<div class="track"><div class="track-fill harness{"" if harness_score is not None else " pending"}" style="width:{_percent(harness_score)}%"></div></div>'
        f'<b>{_escape(harness_label)}</b>'
        f'<div>{_badge(harness_status)}{harness_marker}</div>'
        '</div>'
        '</div></div>'
    )


def _paired_bar_chart(comparison: dict[str, Any] | None) -> str:
    if not comparison:
        return '<p>No before/after harness comparison supplied.</p>'
    rows = comparison.get("rows") or []
    if not rows:
        return '<p>No paired proxy rows are available.</p>'
    body = "".join(_paired_row(row) for row in rows)
    return (
        '<div class="legend"><span><i class="swatch base"></i>Base</span>'
        '<span><i class="swatch harness"></i>With harness</span></div>'
        f'<div class="paired-chart">{body}</div>'
    )


def _paired_row(row: dict[str, Any]) -> str:
    raw = row.get("raw_score")
    harness = row.get("harness_score")
    delta = row.get("delta")
    delta_class = "delta-pos" if (delta or 0) >= 0 else "delta-neg"
    flags = _proxy_flags(row)
    return (
        '<div class="pair-row">'
        f'<div><div class="pair-label">{_escape(_suite_label(row.get("suite")))}</div><div class="sub">n={_escape(row.get("paired_n"))}</div></div>'
        '<div class="pair-bars">'
        f'<div class="pair-line"><span>Base</span><div class="pair-track"><div class="pair-fill base" style="width:{_proxy_percent(raw)}%"></div></div><b>{_score(raw)}</b></div>'
        f'<div class="pair-line"><span>Harness</span><div class="pair-track"><div class="pair-fill harness" style="width:{_proxy_percent(harness)}%"></div></div><b>{_score(harness)}</b></div>'
        f'<div><span class="{delta_class}">{_signed(delta)}</span>{flags}</div>'
        '</div></div>'
    )


def _summary_cards(summary: dict[str, Any]) -> str:
    cards = [
        ("Full pairs", f'{summary["complete_pairs"]}/{summary["total"]}', "full sample count on base and harness"),
        ("Ready pairs", f'{summary["leaderboard_ready_pairs"]}/{summary["total"]}', "full coverage and comparable config"),
        ("Incomplete", summary["incomplete_pairs"], "headline rows still not final"),
        ("Harness missing", summary["harness_missing"], "headline harness rows still not run"),
        ("Warnings", summary["preflight_warn"], "preflight items to finish"),
    ]
    return '<section class="cards">' + "".join(
        f'<article class="card"><div class="label">{_escape(label)}</div><div class="value">{value}</div><div class="sub">{_escape(detail)}</div></article>'
        for label, value, detail in cards
    ) + "</section>"


def _result_table(rows: list[dict[str, Any]]) -> str:
    body = "".join(_result_row(row) for row in rows)
    return (
        "<table><thead><tr><th>Benchmark</th><th>Score</th><th>Coverage</th>"
        "<th>Status</th><th>Metrics</th><th>Methodology</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _diagnostic_section(rows: list[dict[str, Any]]) -> str:
    if not rows:
        return ""
    return (
        "<h2>Secondary Diagnostics</h2>"
        "<p>These rows are useful context, but they are not part of the five-number headline.</p>"
        + _result_table(rows)
    )


def _result_row(row: dict[str, Any]) -> str:
    score = row["score"]
    coverage = row["coverage"]
    metric_html = "".join(
        f'<span class="pill">{_escape(key)}: {_metric_value(value)}</span>'
        for key, value in sorted(row["metric_scores"].items())
        if key != "sample_len"
    )
    return (
        "<tr>"
        f'<td><div class="bench">{_escape(row["benchmark"])}</div><div class="sub">{_escape(row["task"] or "")}</div><div class="sub">{_escape(row["model"] or "")}</div></td>'
        f'<td><div class="score">{_score(score)}</div>{_bar(score)}</td>'
        f'<td>{_coverage(row["samples"], row["expected_samples"])}{_bar(coverage)}</td>'
        f'<td>{_badge(row["status"])}</td>'
        f'<td><div class="metrics">{metric_html or "n/a"}</div></td>'
        f'<td><div class="note">{_escape(row["methodology"] or row["notes"] or "")}</div>{_problems(row)}{_source(row)}</td>'
        "</tr>"
    )


def _comparison_section(comparison: dict[str, Any] | None) -> str:
    if not comparison:
        return (
            "<p>No before/after harness comparison supplied. This page is currently a raw real-benchmark scorecard.</p>"
        )
    raw = comparison.get("raw_score")
    full = comparison.get("harness_full_score")
    no_tools = comparison.get("harness_no_tools_score")
    tool_delta = None if full is None or no_tools is None else full - no_tools
    headline = (
        '<div class="cards">'
        f'<article class="card"><div class="label">Raw proxy score</div><div class="value">{_score(raw)}</div><div class="sub">{_escape(comparison.get("target") or "proxy suite")}</div></article>'
        f'<article class="card"><div class="label">With harness</div><div class="value">{_score(full)}</div><div class="sub">same-item proxy comparison</div></article>'
        f'<article class="card"><div class="label">No-tools harness</div><div class="value">{_score(no_tools)}</div><div class="sub">ablation control</div></article>'
        f'<article class="card"><div class="label">Tool-specific lift</div><div class="value">{_signed(tool_delta)}</div><div class="sub">full minus no-tools</div></article>'
        "</div>"
    )
    note = (
        "<p>These are collapsed because they are small-N proxy diagnostics, not leaderboard evidence. "
        "Use them to spot harness regressions; do not use them as model-quality scores.</p>"
    )
    rows = "".join(
        f'<tr><td>{_escape(row["suite"])}</td><td>{_score(row.get("raw_score"))}</td><td>{_score(row.get("harness_score"))}</td><td>{_signed(row.get("delta"))}</td><td>{_escape(row.get("paired_n"))}</td></tr>'
        for row in comparison.get("rows", [])
    )
    table = (
        "<table><thead><tr><th>Proxy suite</th><th>Before: raw</th><th>After: with harness</th><th>Delta</th><th>Paired N</th></tr></thead><tbody>"
        + rows
        + "</tbody></table>"
    )
    return (
        '<details class="proxy-diagnostics">'
        '<summary>Show non-leaderboard proxy diagnostics</summary>'
        + note
        + headline
        + table
        + "</details>"
    )


def _preflight_table(preflight: dict[str, Any] | None) -> str:
    if not preflight:
        return '<p>No preflight data supplied.</p>'
    rows = [check for check in preflight["checks"] if check["status"] != "ok"]
    if not rows:
        return '<p>All preflight checks are green.</p>'
    body = "".join(
        f'<tr><td>{_escape(row["name"])}</td><td>{_badge(row["status"])}</td><td>{_escape(row["detail"])}</td><td>{_escape(row.get("next_action") or "")}</td></tr>'
        for row in rows
    )
    return "<table class=\"warnings\"><thead><tr><th>Check</th><th>Status</th><th>Detail</th><th>Next action</th></tr></thead><tbody>" + body + "</tbody></table>"


def _badge(status: str) -> str:
    css = status.replace(" ", "-")
    return f'<span class="badge {css}">{_escape(status)}</span>'


def _bar(value: float | None) -> str:
    return f'<div class="bar"><div class="fill" style="width:{_percent(value)}%"></div></div>'


def _score(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.3f}"


def _signed(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):+.3f}"


def _coverage(samples: int | None, expected: int | None) -> str:
    if samples is None:
        return "n/a"
    if expected:
        return f"{samples} / {expected}"
    return str(samples)


def _source(row: dict[str, Any]) -> str:
    url = row.get("source_url")
    if not url:
        return ""
    return f'<div class="sub"><a href="{_escape(url)}">source</a></div>'


def _problems(row: dict[str, Any]) -> str:
    problems = row.get("problems") or []
    if not problems:
        return ""
    return "".join(f'<div class="sub">{_escape(problem)}</div>' for problem in problems[:2])


def _metric_value(value: Any) -> str:
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.3f}"
    return _escape(str(value))


def _percent(value: float | None) -> float:
    if value is None:
        return 0.0
    return round(max(0.0, min(1.0, float(value))) * 100, 2)


def _proxy_percent(value: float | None) -> float:
    if value is None:
        return 0.0
    if float(value) >= 0.95:
        return 95.0
    return round(max(0.0, min(1.0, float(value))) * 100, 2)


def _ceiling_marker(*values: float | None) -> str:
    if any(value is not None and float(value) >= 0.95 for value in values):
        return '<span class="ceiling-risk">ceiling risk</span>'
    return ""


def _proxy_flags(row: dict[str, Any]) -> str:
    flags: list[tuple[str, str]] = []
    paired_n = _as_int(row.get("paired_n")) or 0
    raw = _as_float(row.get("raw_score"))
    harness = _as_float(row.get("harness_score"))
    if paired_n and paired_n < 30:
        flags.append(("small n", "warn"))
    if _ci_crosses_zero(row.get("delta_ci")):
        flags.append(("uncertain", "warn"))
    if any(value is not None and value >= 0.95 for value in (raw, harness)):
        flags.append(("not discriminative", "bad"))
    if not flags:
        return ""
    return '<div class="proxy-flags">' + "".join(
        f'<span class="proxy-flag {css}">{_escape(label)}</span>'
        for label, css in flags
    ) + "</div>"


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _ci_crosses_zero(value: Any) -> bool:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    low = _as_float(value[0])
    high = _as_float(value[1])
    return low is not None and high is not None and low <= 0.0 <= high


def _suite_label(value: Any) -> str:
    return str(value or "").replace("_", " ").replace("-", " ").title()


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _escape(value: Any) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
