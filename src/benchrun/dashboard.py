from __future__ import annotations

import json
from pathlib import Path

from benchrun.failure_labels import classify_failure_labels
from benchrun.models import RunRecord, read_run_record


BENCHMARK_ROWS = {
    "aime_style_math": ("AIME-style math", "competition math, exact answer"),
    "aime-style-math": ("AIME-style math", "competition math, exact answer"),
    "frontiermath_style_recurrence": ("FrontierMath-style recurrence", "multi-step symbolic math"),
    "math-reasoning": ("FrontierMath-style recurrence", "multi-step symbolic math"),
    "gpqa_style_science": ("GPQA-style science", "expert science misconception"),
    "gpqa-style-science": ("GPQA-style science", "expert science misconception"),
    "swe_style_code_repair": ("SWE-style code repair", "localized code fix"),
    "swe-style-coding": ("SWE-style code repair", "localized code fix"),
    "tau_style_tool_routing": ("TAU-style tool routing", "tool choice plus JSON contract"),
    "tau-style-tooling": ("TAU-style tool routing", "tool choice plus JSON contract"),
    "instruction_contract": ("Instruction contract", "strict structured output"),
    "instruction-contract": ("Instruction contract", "strict structured output"),
}
BENCHMARK_ORDER = [
    "aime_style_math",
    "aime-style-math",
    "frontiermath_style_recurrence",
    "math-reasoning",
    "gpqa_style_science",
    "gpqa-style-science",
    "swe_style_code_repair",
    "swe-style-coding",
    "tau_style_tool_routing",
    "tau-style-tooling",
    "instruction_contract",
    "instruction-contract",
]
CAPABILITY_SPECS = [
    {
        "benchmark": "AIME 2025",
        "aliases": {"AIME 2025"},
        "lane": "generative exact-match math",
        "missing_reason": "No AIME reference run is captured in this scorecard.",
        "next_action": "Run a full AIME lane, for example `benchrun reference benchmark aime25-lfm-unsloth-full --config bench-lfm-leaderboard.yml`.",
    },
    {
        "benchmark": "MMLU (standard)",
        "aliases": {"MMLU", "MMLU-Pro", "MMLU (standard)", "MMLU high school mathematics"},
        "lane": "multiple-choice loglikelihood",
        "missing_reason": "No standard MMLU reference run is captured in this scorecard.",
        "next_action": "Run an HF/lm-eval MMLU lane, then expand from the current subject slice to the full all-subject aggregate.",
    },
    {
        "benchmark": "GPQA Diamond",
        "aliases": {"GPQA Diamond"},
        "lane": "expert science QA",
        "missing_reason": "No GPQA Diamond reference run is captured in this scorecard.",
        "next_action": "Request gated dataset access, then run the GPQA Diamond reference lane.",
    },
    {
        "benchmark": "SWE-bench Verified",
        "aliases": {"SWE-bench Verified"},
        "lane": "real issue repair",
        "missing_reason": "No SWE-bench Verified scored reference run is captured in this scorecard.",
        "next_action": "Generate predictions, then run the official SWE-bench evaluator.",
    },
]


def write_dashboard(run_paths: list[Path], output: Path, preflight_path: Path | None = None) -> Path:
    if len(run_paths) < 2:
        raise ValueError("Dashboard requires at least with-harness and without-harness runs.")

    with_harness = read_run_record(run_paths[0])
    without_harness = read_run_record(run_paths[1])
    references = [read_run_record(path) for path in run_paths[2:]]

    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "with_harness": _run_summary(with_harness, "With harness"),
        "without_harness": _run_summary(without_harness, "Without harness"),
        "references": [_reference_summary(record) for record in references],
    }
    payload["scorecard"] = _scorecard_rows(payload["with_harness"], payload["without_harness"])
    payload["leaderboard_readiness"] = _leaderboard_readiness_rows(payload["references"])
    payload["leaderboard_snapshot"] = _leaderboard_snapshot_rows(payload["leaderboard_readiness"])
    payload["preflight"] = _preflight_summary(preflight_path)
    payload["benchmark_capabilities"] = _benchmark_capability_rows(
        payload["leaderboard_readiness"],
        payload["preflight"],
    )
    output.write_text(_render_dashboard(payload), encoding="utf-8")
    json_path = output.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return json_path


def _run_summary(record: RunRecord, label: str) -> dict:
    scores = _case_scores(record.cases)
    latencies = [case.latency_ms for case in record.cases if case.latency_ms is not None]
    return {
        "label": label,
        "run_label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "model": record.metadata.get("model") or record.metadata.get("model_name"),
        "cases": len(record.cases),
        "passed": sum(1 for case in record.cases if case.passed),
        "pass_rate": record.pass_rate,
        "average_score": sum(scores) / len(scores) if scores else None,
        "average_latency_ms": sum(latencies) / len(latencies) if latencies else None,
        "buckets": _bucket_rows(record),
        "failure_labels": _failure_label_counts(record),
    }


def _reference_summary(record: RunRecord) -> dict:
    case = record.cases[0] if record.cases else None
    if _is_harness_benchmark_record(record):
        return _harness_benchmark_summary(record)
    if _is_official_swebench_record(record):
        return _official_swebench_reference_summary(record)

    metric_scores = case.metric_scores if case else {}
    expected_samples = record.metadata.get("expected_samples")
    return {
        "label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "role": "raw_reference",
        "model": record.metadata.get("model") or record.metadata.get("model_name"),
        "benchmark_family": record.metadata.get("benchmark_family") or record.target,
        "official_task": record.metadata.get("official_task"),
        "expected_samples": int(expected_samples) if expected_samples is not None else None,
        "score_kind": record.metadata.get("score_kind"),
        "leaderboard_comparable": bool(record.metadata.get("leaderboard_comparable")),
        "methodology": record.metadata.get("methodology"),
        "notes": record.metadata.get("notes"),
        "source_url": record.metadata.get("source_url"),
        "task": case.key if case else record.target,
        "status": case.status if case else "missing",
        "score": case.overall_score if case and case.status != "error" else None,
        "metric_scores": metric_scores,
        "sample_len": int(metric_scores["sample_len"]) if "sample_len" in metric_scores else None,
        "attempts": case.attempts if case else None,
        "failure_labels": case.failure_labels if case else [],
        "problems": case.problems if case else [],
    }


def _is_harness_benchmark_record(record: RunRecord) -> bool:
    return record.adapter == "sir-thaddeus-benchmark"


def _harness_benchmark_summary(record: RunRecord) -> dict:
    scores = _case_scores(record.cases)
    latencies = [case.latency_ms for case in record.cases if case.latency_ms is not None]
    expected_samples = record.metadata.get("expected_samples")
    score = sum(scores) / len(scores) if scores else None
    status = "score" if scores else "error"
    problems = [
        problem
        for case in record.cases
        for problem in case.problems[:2]
    ]
    labels = _unique(
        label
        for case in record.cases
        for label in case.failure_labels
    )
    return {
        "label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "role": "harness_benchmark",
        "model": record.metadata.get("model") or record.metadata.get("model_name"),
        "benchmark_family": record.metadata.get("benchmark_family") or record.target,
        "official_task": record.metadata.get("official_task"),
        "expected_samples": int(expected_samples) if expected_samples is not None else None,
        "score_kind": record.metadata.get("score_kind") or "sir_thaddeus_harness_overall_score",
        "leaderboard_comparable": bool(record.metadata.get("leaderboard_comparable")),
        "methodology": record.metadata.get("methodology"),
        "notes": record.metadata.get("notes"),
        "source_url": record.metadata.get("source_url"),
        "task": record.target,
        "status": status,
        "score": score,
        "metric_scores": {
            "average_score": score or 0.0,
            "pass_rate": record.pass_rate,
            "sample_len": float(len(record.cases)),
            "average_latency_ms": sum(latencies) / len(latencies) if latencies else 0.0,
        },
        "sample_len": len(record.cases),
        "attempts": None,
        "failure_labels": labels,
        "problems": problems,
    }


def _is_official_swebench_record(record: RunRecord) -> bool:
    if not record.cases:
        return False
    benchmark = str(record.metadata.get("benchmark_family") or "")
    task = str(record.metadata.get("official_task") or "")
    return benchmark == "SWE-bench Verified" and "swebench.harness.run_evaluation" in task


def _official_swebench_reference_summary(record: RunRecord) -> dict:
    expected_samples = record.metadata.get("expected_samples")
    metric_scores = _official_swebench_metrics(record)
    submitted = int(metric_scores.get("submitted_instances") or len(record.cases))
    resolved = sum(1 for case in record.cases if case.passed)
    score = resolved / submitted if submitted else None
    labels = _unique(
        label
        for case in record.cases
        for label in case.failure_labels
    )
    status_counts: dict[str, int] = {}
    for case in record.cases:
        status_counts[case.status] = status_counts.get(case.status, 0) + 1
    problems = [
        f"{count} {status.replace('_', ' ')} case(s)."
        for status, count in sorted(status_counts.items())
        if status != "resolved"
    ]
    return {
        "label": record.label,
        "target": record.target,
        "adapter": record.adapter,
        "role": "raw_reference",
        "model": record.metadata.get("model") or record.metadata.get("model_name"),
        "benchmark_family": record.metadata.get("benchmark_family") or record.target,
        "official_task": record.metadata.get("official_task"),
        "expected_samples": int(expected_samples) if expected_samples is not None else None,
        "score_kind": record.metadata.get("score_kind"),
        "leaderboard_comparable": bool(record.metadata.get("leaderboard_comparable")),
        "methodology": record.metadata.get("methodology"),
        "notes": record.metadata.get("notes"),
        "source_url": record.metadata.get("source_url"),
        "task": record.target,
        "status": "score" if record.exit_code == 0 else "error",
        "score": score if record.exit_code == 0 else None,
        "metric_scores": metric_scores,
        "sample_len": submitted,
        "attempts": None,
        "failure_labels": labels,
        "problems": problems,
    }


def _official_swebench_metrics(record: RunRecord) -> dict:
    first_metrics = record.cases[0].metric_scores if record.cases else {}
    submitted = first_metrics.get("submitted_instances")
    completed = first_metrics.get("completed_instances")
    total = first_metrics.get("total_instances")
    resolved = sum(1 for case in record.cases if case.passed)
    empty = sum(1 for case in record.cases if case.status == "empty_patch")
    unresolved = sum(1 for case in record.cases if case.status == "unresolved")
    errors = sum(1 for case in record.cases if case.status == "error")
    return {
        "resolved": resolved / submitted if submitted else 0.0,
        "sample_len": submitted or len(record.cases),
        "submitted_instances": submitted or len(record.cases),
        "completed_instances": completed or (resolved + unresolved),
        "total_instances": total or len(record.cases),
        "resolved_instances": float(resolved),
        "unresolved_instances": float(unresolved),
        "empty_patch_instances": float(empty),
        "error_instances": float(errors),
    }


def _unique(values) -> list:
    return list(dict.fromkeys(value for value in values if value))


def _score(case) -> float:
    if case.overall_score is not None:
        return case.overall_score
    return 1.0 if case.passed else 0.0


def _case_scores(cases: list) -> list[float]:
    return [
        float(case.overall_score)
        for case in cases
        if case.overall_score is not None
    ]


def _bucket_rows(record: RunRecord) -> list[dict]:
    buckets: dict[str, list] = {}
    for case in record.cases:
        buckets.setdefault(case.bucket or "uncategorized", []).append(case)

    rows = []
    for bucket, cases in sorted(buckets.items()):
        scores = _case_scores(cases)
        rows.append(
            {
                "bucket": bucket,
                "passed": sum(1 for case in cases if case.passed),
                "cases": len(cases),
                "pass_rate": sum(1 for case in cases if case.passed) / len(cases),
                "average_score": sum(scores) / len(scores) if scores else None,
            }
        )
    return rows


def _scorecard_rows(with_harness: dict, without_harness: dict) -> list[dict]:
    with_buckets = {row["bucket"]: row for row in with_harness["buckets"]}
    without_buckets = {row["bucket"]: row for row in without_harness["buckets"]}
    buckets = sorted(
        set(with_buckets) | set(without_buckets),
        key=lambda bucket: (
            BENCHMARK_ORDER.index(bucket) if bucket in BENCHMARK_ORDER else len(BENCHMARK_ORDER),
            bucket,
        ),
    )

    rows = []
    for bucket in buckets:
        with_score = _row_average_score(with_buckets.get(bucket))
        without_score = _row_average_score(without_buckets.get(bucket))
        benchmark, scope = BENCHMARK_ROWS.get(bucket, (_title_bucket(bucket), "local behavior probe"))
        rows.append(
            {
                "bucket": bucket,
                "benchmark": benchmark,
                "scope": scope,
                "with_harness_score": with_score,
                "without_harness_score": without_score,
                "with_harness_cases": with_buckets.get(bucket, {}).get("cases"),
                "without_harness_cases": without_buckets.get(bucket, {}).get("cases"),
                "with_harness_passed": with_buckets.get(bucket, {}).get("passed"),
                "without_harness_passed": without_buckets.get(bucket, {}).get("passed"),
                "delta": (with_score - without_score)
                if with_score is not None and without_score is not None
                else None,
            }
        )
    return rows


def _row_average_score(row: dict | None) -> float | None:
    if row is None:
        return None
    return row["average_score"]


def _title_bucket(bucket: str) -> str:
    return bucket.replace("-", " ").title()


def _failure_label_counts(record: RunRecord) -> list[dict]:
    counts: dict[str, int] = {}
    for case in record.cases:
        for label in classify_failure_labels(case):
            counts[label] = counts.get(label, 0) + 1
    return [
        {"label": label, "count": count}
        for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _render_dashboard(payload: dict) -> str:
    with_harness = payload["with_harness"]
    without_harness = payload["without_harness"]
    references = payload["references"]
    scorecard = payload["scorecard"]
    readiness = payload["leaderboard_readiness"]
    capabilities = payload["benchmark_capabilities"]
    preflight = payload.get("preflight")
    score_delta = (with_harness["average_score"] or 0) - (without_harness["average_score"] or 0)
    ready_count = sum(1 for row in capabilities if row["status"] == "ready")
    partial_count = sum(1 for row in capabilities if row["status"] == "partial")
    blocked_count = sum(1 for row in capabilities if row["status"] == "blocked")
    harness_lane_count = _harness_lane_count(capabilities, references)
    comparable_count = sum(
        1
        for row in capabilities
        if _industry_harness_is_comparable(_harness_reference_for_benchmark(row["benchmark"], references))
    )
    preflight_issues = (preflight["warn"] + preflight["blocked"]) if preflight else None
    ceiling_note = _ceiling_note(with_harness)
    model_note = _model_note(with_harness, without_harness)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Sir Thaddeus Benchmark Scorecard</title>
  <style>
    :root {{
      --ink: #18202d;
      --muted: #65758a;
      --line: #d8e0ea;
      --surface: #f5f7fa;
      --surface-2: #eaf0f6;
      --surface-3: #f9fbfd;
      --panel: #ffffff;
      --blue: #165f9f;
      --teal: #0d766c;
      --orange: #bd6b00;
      --green: #1f7a3f;
      --red: #b42318;
      --purple: #6654c8;
      --gold-bg: #fff7e6;
      --gold-ink: #5f3f00;
      --shadow: 0 18px 45px rgba(24, 32, 45, .08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      font-family: Segoe UI, Arial, sans-serif;
      margin: 0;
      color: var(--ink);
      background: var(--surface);
      line-height: 1.45;
    }}
    main {{ max-width: 1180px; margin: 0 auto; padding: 34px 28px 58px; }}
    header.hero {{
      padding: 22px 0 24px;
      border-bottom: 1px solid var(--line);
    }}
    .hero-layout {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 330px;
      gap: 30px;
      align-items: end;
    }}
    h1 {{ margin: 0 0 14px; font-size: 46px; line-height: 1.05; max-width: 860px; }}
    h2 {{ margin: 0; font-size: 21px; }}
    h3 {{ margin: 0; font-size: 15px; }}
    .eyebrow {{ color: var(--blue); font-size: 12px; font-weight: 750; letter-spacing: 0; text-transform: uppercase; }}
    .subtle {{ color: var(--muted); margin-top: 0; max-width: 980px; }}
    .hero .subtle {{ font-size: 17px; max-width: 860px; }}
    .hero-score {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 20px 22px;
      box-shadow: var(--shadow);
    }}
    .hero-score-label {{
      color: var(--muted);
      font-size: 12px;
      font-weight: 750;
      text-transform: uppercase;
    }}
    .hero-score-main {{
      font-size: 50px;
      line-height: 1;
      font-weight: 780;
      color: var(--blue);
      font-variant-numeric: tabular-nums;
      margin: 8px 0 14px;
    }}
    .score-split {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      border-top: 1px solid var(--line);
      padding-top: 13px;
    }}
    .score-split b {{
      display: block;
      font-size: 22px;
      font-variant-numeric: tabular-nums;
    }}
    .score-split span {{ color: var(--muted); font-size: 12px; }}
    .outcome-band {{
      display: grid;
      grid-template-columns: 1.1fr .9fr .9fr;
      gap: 14px;
      margin: 20px 0 10px;
    }}
    .outcome-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 17px 18px;
      min-height: 126px;
    }}
    .outcome-card.primary {{
      border-color: #9fc5ed;
      box-shadow: var(--shadow);
    }}
    .outcome-card.warning {{
      border-color: #f0cf91;
      background: #fffaf1;
    }}
    .outcome-title {{
      color: var(--muted);
      font-size: 12px;
      font-weight: 750;
      letter-spacing: 0;
      text-transform: uppercase;
    }}
    .outcome-main {{
      font-size: 34px;
      line-height: 1.1;
      font-weight: 780;
      margin-top: 7px;
      font-variant-numeric: tabular-nums;
    }}
    .outcome-main .arrow {{ color: var(--muted); margin: 0 6px; }}
    .outcome-detail {{
      color: var(--muted);
      font-size: 13px;
      margin-top: 8px;
    }}
    .proof-strip {{
      display: grid;
      gap: 10px;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      margin: 14px 0 20px;
    }}
    .proof-item {{
      border-left: 3px solid var(--blue);
      background: var(--panel);
      padding: 11px 13px;
      font-size: 13px;
    }}
    .proof-item strong {{ display: block; margin-bottom: 2px; }}
    .landing-callout {{
      display: flex;
      justify-content: space-between;
      gap: 18px;
      align-items: center;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      margin: 16px 0 2px;
    }}
    .landing-callout .subtle {{ margin: 3px 0 0; }}
    .section {{
      border-top: 1px solid var(--line);
      padding: 28px 0 4px;
      margin-top: 16px;
    }}
    .section-head {{
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      margin-bottom: 14px;
    }}
    .section-head .subtle {{ margin: 7px 0 0; }}
    .kicker-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin: 18px 0 2px;
    }}
    .cards {{
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      margin: 20px 0 22px;
    }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      background: var(--panel);
    }}
    .label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0; }}
    .value {{ font-size: 31px; font-weight: 760; margin-top: 4px; }}
    .detail {{ color: var(--muted); margin-top: 4px; font-size: 13px; }}
    .note {{
      border-left: 4px solid var(--orange);
      background: var(--gold-bg);
      color: var(--gold-ink);
      padding: 12px 14px;
      margin: 18px 0 22px;
    }}
    .section.primary-section {{ border-top: 0; padding-top: 18px; }}
    .confidence {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 12px;
      margin-top: 14px;
    }}
    .confidence-item {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
    }}
    .confidence-item strong {{ display: block; margin-bottom: 4px; }}
    .score-label {{ color: var(--muted); font-size: 12px; font-weight: 700; }}
    .score-sub {{
      color: var(--muted);
      font-size: 12px;
      margin-top: 6px;
    }}
    details.audit {{
      margin-top: 18px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: var(--panel);
      padding: 0 18px 18px;
    }}
    details.audit summary {{
      cursor: pointer;
      font-weight: 760;
      padding: 16px 0;
    }}
    table {{
      border-collapse: collapse;
      margin-top: 12px;
      width: 100%;
      font-size: 14px;
      border: 1px solid var(--line);
    }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 10px 12px; text-align: left; vertical-align: top; }}
    th {{ background: var(--surface-2); color: #334155; font-weight: 700; }}
    tbody tr:last-child td {{ border-bottom: 0; }}
    .comparison-table {{
      background: var(--panel);
      box-shadow: var(--shadow);
      border-radius: 8px;
      overflow: hidden;
    }}
    .comparison-table table {{ margin: 0; border: 0; }}
    .comparison-table th, .comparison-table td {{ padding: 14px 16px; }}
    .leaderboard-table th:nth-child(2),
    .leaderboard-table th:nth-child(3),
    .leaderboard-table th:nth-child(4),
    .leaderboard-table td:nth-child(2),
    .leaderboard-table td:nth-child(3),
    .leaderboard-table td:nth-child(4) {{
      width: 160px;
    }}
    .evidence-cell {{ min-width: 260px; }}
    .evidence-line {{
      color: var(--muted);
      font-size: 12px;
      margin-top: 5px;
    }}
    .evidence-line strong {{ color: var(--ink); }}
    .benchmark-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(245px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }}
    .benchmark-card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      box-shadow: 0 10px 28px rgba(24, 32, 45, .05);
      display: flex;
      flex-direction: column;
      min-height: 242px;
    }}
    .benchmark-head {{
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: flex-start;
      margin-bottom: 14px;
    }}
    .benchmark-scores {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 12px;
    }}
    .mini-score {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      min-width: 0;
      background: var(--surface-3);
    }}
    .mini-label {{ color: var(--muted); font-size: 12px; font-weight: 700; }}
    .mini-value {{
      font-size: 25px;
      line-height: 1.05;
      margin-top: 5px;
      font-weight: 780;
      font-variant-numeric: tabular-nums;
    }}
    .mini-value.pending {{ color: var(--orange); font-size: 20px; }}
    .card-note {{
      color: var(--muted);
      font-size: 12px;
      margin-top: auto;
      padding-top: 10px;
    }}
    .delta-chip {{
      display: inline-block;
      border-radius: 6px;
      background: #edf2f7;
      color: #405168;
      font-size: 12px;
      font-weight: 720;
      padding: 4px 7px;
      margin-top: 6px;
    }}
    .delta-chip.ready {{ color: var(--blue); background: #e8f1fb; }}
    .pill {{
      display: inline-block;
      border-radius: 999px;
      padding: 2px 8px;
      margin: 1px 4px 1px 0;
      background: #e7edf5;
      color: #405168;
      font-size: 12px;
      font-weight: 650;
    }}
    .pill.ready {{ background: #e7f6eb; color: var(--green); }}
    .pill.partial, .pill.pilot, .pill.methodology-check, .pill.needs-evaluation {{ background: #fff0d6; color: #875200; }}
    .pill.blocked, .pill.missing-score, .pill.regressed {{ background: #ffe8e5; color: var(--red); }}
    .pill.not-comparable {{ background: #e7edf5; color: #405168; }}
    .pill.good {{ background: #e8f1fb; color: var(--blue); }}
    .pill.neutral {{ background: #eeeaf9; color: var(--purple); }}
    .bench-name {{ font-weight: 740; }}
    .bench-scope {{ color: var(--muted); font-size: 12px; margin-top: 2px; max-width: 320px; }}
    .method-note {{ color: var(--muted); font-size: 12px; margin-top: 8px; max-width: 420px; }}
    .score-track {{
      height: 8px;
      background: #edf2f7;
      border-radius: 2px;
      overflow: hidden;
      min-width: 120px;
      margin-top: 5px;
    }}
    .score-fill {{
      height: 100%;
      border-radius: 2px;
    }}
    .score-fill.with {{ background: var(--blue); }}
    .score-fill.raw {{ background: var(--orange); }}
    .score-fill.ref {{ background: var(--teal); }}
    .score-num {{
      font-variant-numeric: tabular-nums;
      font-weight: 720;
      white-space: nowrap;
    }}
    .delta {{
      color: var(--blue);
      font-variant-numeric: tabular-nums;
      font-weight: 720;
      white-space: nowrap;
    }}
    .legend {{
      display: flex;
      flex-wrap: wrap;
      gap: 18px;
      color: var(--muted);
      font-size: 13px;
      margin: 12px 0 4px;
    }}
    .swatch {{
      display: inline-block;
      width: 22px;
      height: 10px;
      margin-right: 6px;
      border-radius: 2px;
    }}
    .swatch.with {{ background: var(--blue); }}
    .swatch.raw {{ background: var(--orange); }}
    .swatch.ref {{ background: var(--teal); }}
    .summary-grid {{
      display: grid;
      gap: 14px;
      grid-template-columns: 1.15fr .85fr;
      align-items: start;
      margin-top: 18px;
    }}
    @media (max-width: 860px) {{
      main {{ padding: 22px 16px 40px; }}
      h1 {{ font-size: 32px; }}
      .hero-layout {{ grid-template-columns: 1fr; }}
      .outcome-band, .proof-strip {{ grid-template-columns: 1fr; }}
      .landing-callout {{ display: block; }}
      .section-head {{ display: block; }}
      .summary-grid {{ grid-template-columns: 1fr; }}
      .benchmark-scores {{ grid-template-columns: 1fr; }}
      table {{ font-size: 13px; }}
      th, td {{ padding: 8px; }}
    }}
  </style>
</head>
<body>
<main>
  <header class="hero">
    <div class="hero-layout">
      <div>
        <div class="eyebrow">Local model evaluation</div>
        <h1>LFM 2.5 1.2B harness scorecard</h1>
        <p class="subtle">A clean readout for one question: does Sir Thaddeus make the same small local model more reliable, and which public-style benchmark lanes are ready for real before-and-after claims?</p>
        <div class="kicker-row">
          <span class="pill good">same-model comparison</span>
          <span class="pill partial">benchmark deltas gated</span>
          <span class="pill neutral">audit trail preserved</span>
        </div>
      </div>
      <aside class="hero-score" aria-label="Pilot harness lift">
        <div class="hero-score-label">Smoke-pack lift</div>
        <div class="hero-score-main">{_signed_score(score_delta)}</div>
        <div class="score-split">
          <span><b>{_fmt(without_harness["average_score"])}</b>Before: raw model</span>
          <span><b>{_fmt(with_harness["average_score"])}</b>After: harness</span>
        </div>
      </aside>
    </div>
  </header>
  <section class="outcome-band" aria-label="Executive summary">
    <div class="outcome-card primary">
      <div class="outcome-title">Controlled harness lift</div>
      <div class="outcome-main">{_fmt(without_harness["average_score"])} <span class="arrow">to</span> {_fmt(with_harness["average_score"])}</div>
      <div class="outcome-detail">Raw local lane versus the Sir Thaddeus lane on controlled local checks.</div>
    </div>
    <div class="outcome-card warning">
      <div class="outcome-title">Comparable benchmark deltas</div>
      <div class="outcome-main">{comparable_count}/{len(capabilities)}</div>
      <div class="outcome-detail">Harness-after benchmark scores stay hidden until coverage and scoring match the raw lane.</div>
    </div>
    <div class="outcome-card">
      <div class="outcome-title">Run readiness</div>
      <div class="outcome-main">{ready_count}/{len(capabilities)}</div>
      <div class="outcome-detail">{partial_count} partial lane(s), {blocked_count} blocked lane(s), {preflight_issues if preflight_issues is not None else "n/a"} machine issue(s).</div>
    </div>
  </section>
  <div class="landing-callout">
    <div>
      <h3>Current interpretation</h3>
      <p class="subtle">The harness clearly helps the local smoke pack. The AIME, MMLU, GPQA, and SWE-bench lanes are useful readiness probes, but they are not public before-and-after benchmark claims until the harness lane is fully equivalent.</p>
    </div>
    <span class="pill neutral">claim-safe</span>
  </div>
  {model_note}
  {ceiling_note}
  <section class="section primary-section">
    <div class="section-head">
      <div>
        <h2>Industry Benchmark Lanes</h2>
        <p class="subtle">The four rows people expect to see, with useless detail removed from the first pass. A delta appears only when the raw and harness lanes are actually comparable.</p>
      </div>
      <span class="pill pilot">{harness_lane_count}/{len(capabilities)} harness probes populated</span>
    </div>
    {_industry_benchmark_cards(capabilities, references)}
  </section>
  <section class="section">
    <div class="section-head">
      <div>
        <h2>Same-Model Smoke Lift</h2>
        <p class="subtle">This is the clean local harness comparison. Each row compares the raw local model against the same behavior category after Sir Thaddeus adds planning, formatting, tool behavior, and response checks.</p>
      </div>
    </div>
    <div class="legend"><span><span class="swatch raw"></span>Before: raw model</span><span><span class="swatch with"></span>After: with harness</span></div>
    {_scorecard(scorecard)}
  </section>
  <section class="section">
    <div class="section-head">
      <div>
        <h2>How To Read It</h2>
        <p class="subtle">The page separates current proof from future claim material. The main result should be easy to scan, and the caveats should be hard to miss.</p>
      </div>
    </div>
    <div class="confidence">
      <div class="confidence-item"><strong>Use now</strong><div class="detail">Smoke-pack harness vs raw local score: {_fmt(with_harness["average_score"])} vs {_fmt(without_harness["average_score"])}.</div></div>
      <div class="confidence-item"><strong>Do not use yet</strong><div class="detail">One-sample AIME/GPQA/SWE harness probes are not benchmark deltas, even when they produce decimal quality scores.</div></div>
      <div class="confidence-item"><strong>Next upgrade</strong><div class="detail">Run full equivalent harness adapters before putting after scores beside official-style raw rows.</div></div>
    </div>
  </section>
  <details class="audit">
    <summary>Audit trail, machine readiness, and raw detail</summary>
    <div class="summary-grid">
      <section>
        <h2>Machine Readiness</h2>
        <p class="subtle">Whether this workstation can produce the benchmark numbers again.</p>
        {_preflight_section(preflight)}
      </section>
      <section>
        <h2>Raw Failure Shape</h2>
        <p class="subtle">The main failure modes from the raw baseline before Sir Thaddeus wraps it.</p>
        {_failure_summary(without_harness)}
      </section>
    </div>
    <h2>Bucket Detail</h2>
    {_bucket_table(with_harness, without_harness)}
    <h2>Run Artifacts</h2>
    <p class="subtle">Every captured reference run remains visible here for auditability and next-step planning.</p>
    {_readiness_table(readiness)}
    <h2>Next Difficulty Ladder</h2>
    {_difficulty_ladder()}
  </details>
</main>
</body>
</html>
"""


def _scorecard(rows: list[dict]) -> str:
    if not rows:
        return '<p class="subtle">No benchmark rows available.</p>'
    body = []
    for row in rows:
        with_score = row["with_harness_score"]
        raw_score = row["without_harness_score"]
        delta = row["delta"]
        raw_detail = _case_count_text(row.get("without_harness_passed"), row.get("without_harness_cases"))
        harness_detail = _case_count_text(row.get("with_harness_passed"), row.get("with_harness_cases"))
        body.append(
            "<tr>"
            f'<td><div class="bench-name">{_escape(row["benchmark"])}</div>'
            f'<div class="bench-scope">{_escape(row["scope"])}</div></td>'
            f'<td>{_score_cell(raw_score, "raw", raw_detail)}</td>'
            f'<td>{_score_cell(with_score, "with", harness_detail)}</td>'
            f'<td class="delta">{_signed_score(delta) if delta is not None else "n/a"}</td>'
            f"<td>{_score_verdict(delta)}</td>"
            "</tr>"
        )
    return (
        '<div class="comparison-table">'
        "<table><thead><tr><th>Evaluation</th><th>Before: raw model</th>"
        "<th>After: with harness</th><th>Delta</th><th>Verdict</th></tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def _score_cell(value: float | None, kind: str, detail: str | None = None) -> str:
    detail_html = f'<div class="score-sub">{_escape(detail)}</div>' if detail else ""
    return f'<div class="score-num">{_fmt(value)}</div>{_score_bar(value, kind)}{detail_html}'


def _case_count_text(passed: int | None, cases: int | None) -> str:
    if cases is None:
        return "not run"
    passed_text = "n/a" if passed is None else str(passed)
    return f"{passed_text} / {cases} passed"


def _score_verdict(delta: float | None) -> str:
    if delta is None:
        return _status_badge("not comparable")
    if delta > 0.025:
        return '<span class="pill good">improved</span>'
    if delta < -0.025:
        return _status_badge("regressed")
    return '<span class="pill neutral">flat</span>'


def _score_bar(value: float | None, kind: str) -> str:
    width = 0 if value is None else int(max(0, min(1, value)) * 100)
    return (
        '<div class="score-track">'
        f'<div class="score-fill {kind}" style="width: {width}%"></div>'
        "</div>"
    )


def _industry_benchmark_cards(rows: list[dict], references: list[dict]) -> str:
    if not rows:
        return '<p class="subtle">No industry benchmark capability rows available.</p>'
    cards = []
    for row in sorted(rows, key=lambda item: _benchmark_sort_key(item["benchmark"])):
        harness = _harness_reference_for_benchmark(row["benchmark"], references)
        cards.append(_industry_benchmark_card(row, harness))
    return '<div class="benchmark-grid">' + "".join(cards) + "</div>"


def _industry_benchmark_card(row: dict, harness: dict | None) -> str:
    raw_score = row.get("score_decimal")
    raw_samples = row.get("samples") or "n/a"
    harness_value, harness_detail, delta_text, delta_ready, card_note = _industry_card_values(row, harness)
    return (
        '<article class="benchmark-card">'
        '<div class="benchmark-head">'
        "<div>"
        f'<div class="bench-name">{_escape(row["benchmark"])}</div>'
        f'<div class="bench-scope">{_escape(row["lane"])}</div>'
        "</div>"
        f'{_status_badge(row["status"])}'
        "</div>"
        '<div class="benchmark-scores">'
        '<div class="mini-score">'
        '<div class="mini-label">Before: raw reference</div>'
        f'<div class="mini-value">{_fmt(raw_score)}</div>'
        f'<div class="score-sub">{_escape(raw_samples)} scored</div>'
        f'{_score_bar(raw_score, "ref")}'
        "</div>"
        '<div class="mini-score">'
        '<div class="mini-label">After: harness benchmark</div>'
        f'<div class="mini-value{_pending_class(harness_value)}">{_escape(harness_value)}</div>'
        f'<div class="score-sub">{_escape(harness_detail)}</div>'
        f'{_industry_card_bar(harness)}'
        "</div>"
        "</div>"
        f'<div class="delta-chip{" ready" if delta_ready else ""}">Comparable delta: {_escape(delta_text)}</div>'
        f'<div class="card-note">{_escape(card_note)}</div>'
        "</article>"
    )


def _industry_card_values(row: dict, harness: dict | None) -> tuple[str, str, str, bool, str]:
    raw_score = row.get("score_decimal")
    if not harness:
        return (
            "not run",
            "needs equivalent adapter",
            "pending",
            False,
            _compact_text(row.get("evidence"), 150) or "No harness benchmark lane has been captured yet.",
        )
    sample_text = _sample_coverage_text(harness.get("sample_len"), harness.get("expected_samples"))
    if _industry_harness_is_comparable(harness):
        score = harness.get("score")
        delta = _industry_delta(raw_score, score)
        return (
            _fmt(score),
            f"{sample_text} scored",
            delta,
            True,
            f"Comparable harness benchmark run over {sample_text}.",
        )
    status, _ = _readiness_status(harness)
    return (
        status,
        f"{sample_text} captured",
        "pending",
        False,
        "Pilot score is kept in the audit trail and excluded from benchmark deltas.",
    )


def _pending_class(value: str) -> str:
    return " pending" if value in {"not run", "pending", "pilot", "methodology check", "needs evaluation"} else ""


def _industry_card_bar(harness: dict | None) -> str:
    if _industry_harness_is_comparable(harness):
        return _score_bar(harness.get("score"), "with")
    return _score_bar(None, "with")


def _industry_scorecard_table(rows: list[dict], references: list[dict]) -> str:
    if not rows:
        return '<p class="subtle">No industry benchmark capability rows available.</p>'
    body = []
    for row in sorted(rows, key=lambda item: _benchmark_sort_key(item["benchmark"])):
        raw_score = row.get("score_decimal")
        harness = _harness_reference_for_benchmark(row["benchmark"], references)
        after = harness.get("score") if _industry_harness_is_comparable(harness) else None
        raw_detail = f'{row["samples"]} scored'
        body.append(
            "<tr>"
            f'<td><div class="bench-name">{_escape(row["benchmark"])}</div>'
            f'<div class="bench-scope">{_escape(row["lane"])}</div>'
            f"</td><td>{_score_cell(raw_score, 'ref', raw_detail)}</td>"
            f"<td>{_industry_harness_cell(harness)}</td>"
            f'<td class="delta">{_industry_delta(raw_score, after)}</td>'
            f'<td class="evidence-cell">{_industry_evidence(row, harness)}</td>'
            "</tr>"
        )
    return (
        '<div class="comparison-table leaderboard-table">'
        "<table><thead><tr><th>Benchmark</th><th>Before: raw accuracy</th>"
        "<th>Harness benchmark status</th><th>Comparable delta</th><th>Evidence</th></tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
    )


def _industry_harness_cell(harness: dict | None) -> str:
    if not harness:
        return '<div class="score-num">not run</div><div class="score-sub">needs equivalent harness adapter</div>'
    status, _ = _readiness_status(harness)
    sample_text = _sample_coverage_text(harness.get("sample_len"), harness.get("expected_samples"))
    if _industry_harness_is_comparable(harness):
        return _score_cell(harness.get("score"), "with", f"{sample_text} scored")
    return (
        f'<div class="score-num">{_escape(status)}</div>'
        f'{_score_bar(None, "with")}'
        f'<div class="score-sub">{_escape(sample_text)} captured</div>'
        '<div class="method-note">Score kept in audit, not shown as a benchmark delta.</div>'
    )


def _industry_harness_is_comparable(harness: dict | None) -> bool:
    if not harness:
        return False
    status, _ = _readiness_status(harness)
    return status == "ready" and harness.get("score") is not None


def _industry_evidence(row: dict, harness: dict | None) -> str:
    raw_line = (
        '<div class="evidence-line"><strong>Raw:</strong> '
        f'{_escape(row["samples"])} scored {_status_badge(row["status"])}</div>'
    )
    if not harness:
        return (
            raw_line
            + '<div class="evidence-line"><strong>Harness:</strong> not run</div>'
            + f'<div class="method-note">{_escape(_compact_text(row["evidence"], 170))}</div>'
        )
    harness_status, _ = _readiness_status(harness)
    harness_line = (
        '<div class="evidence-line"><strong>Harness:</strong> '
        f'{_escape(_sample_coverage_text(harness.get("sample_len"), harness.get("expected_samples")))} captured '
        f'{_status_badge(harness_status)}</div>'
    )
    return raw_line + harness_line + f'<div class="method-note">{_industry_note(row, harness)}</div>'


def _harness_lane_count(rows: list[dict], references: list[dict]) -> int:
    return sum(1 for row in rows if _harness_reference_for_benchmark(row["benchmark"], references))


def _harness_reference_for_benchmark(benchmark: str, references: list[dict]) -> dict | None:
    aliases = next((set(spec["aliases"]) for spec in CAPABILITY_SPECS if spec["benchmark"] == benchmark), {benchmark})
    candidates = [
        ref
        for ref in references
        if ref.get("role") == "harness_benchmark"
        and ref.get("benchmark_family") in aliases
        and ref.get("score") is not None
    ]
    if not candidates:
        return None
    return sorted(
        candidates,
        key=lambda ref: (
            -(ref.get("sample_len") or 0),
            -(ref.get("score") or 0),
        ),
    )[0]


def _industry_coverage(row: dict, harness: dict | None) -> str:
    raw = f'raw {_escape(row["samples"])}'
    if not harness:
        return raw
    return raw + "<br>" + f'harness {_escape(_sample_coverage_text(harness.get("sample_len"), harness.get("expected_samples")))} sampled'


def _industry_note(row: dict, harness: dict | None) -> str:
    if not harness:
        return _escape(_compact_text(row["evidence"], 180))
    sample_text = _sample_coverage_text(harness.get("sample_len"), harness.get("expected_samples"))
    raw_context = _compact_text(row["evidence"], 120)
    if not _industry_harness_is_comparable(harness):
        return _escape(
            f"Harness probe exists over {sample_text}, but it is not comparable to the raw benchmark score yet. {raw_context}"
        )
    return _escape(
        f"Comparable harness benchmark score over {sample_text}. {raw_context}"
    )


def _industry_delta(before: float | None, after: float | None) -> str:
    if before is None or after is None:
        return "n/a"
    return _signed_score(after - before)


def _impact_bar(label: str, with_value: float, without_value: float, y: int) -> str:
    left = 220
    width = 560
    with_width = int(max(0, min(1, with_value)) * width)
    without_width = int(max(0, min(1, without_value)) * width)
    return (
        f'<text x="36" y="{y}" class="bar-label">{_escape(label)}</text>'
        f'<rect x="{left}" y="{y - 32}" width="{width}" height="24" fill="#edf2f7"/>'
        f'<rect x="{left}" y="{y - 32}" width="{with_width}" height="24" fill="#1971c2"/>'
        f'<text x="{left + width + 18}" y="{y - 14}" class="bar-value">With {_pct(with_value)}</text>'
        f'<rect x="{left}" y="{y + 2}" width="{width}" height="24" fill="#edf2f7"/>'
        f'<rect x="{left}" y="{y + 2}" width="{without_width}" height="24" fill="#f08c00"/>'
        f'<text x="{left + width + 18}" y="{y + 20}" class="bar-value">Raw {_pct(without_value)}</text>'
    )


def _failure_summary(run: dict) -> str:
    if not run["failure_labels"]:
        return "<p class=\"subtle\">No classified failures.</p>"
    pills = "".join(
        f'<span class="pill">{_escape(item["label"])}: {item["count"]}</span>'
        for item in run["failure_labels"]
    )
    return f"<p>{pills}</p>"


def _bucket_table(with_harness: dict, without_harness: dict) -> str:
    with_buckets = {row["bucket"]: row for row in with_harness["buckets"]}
    without_buckets = {row["bucket"]: row for row in without_harness["buckets"]}
    buckets = sorted(set(with_buckets) | set(without_buckets))
    rows = []
    for bucket in buckets:
        w = with_buckets.get(bucket)
        r = without_buckets.get(bucket)
        rows.append(
            f"<tr><td>{_escape(bucket)}</td>"
            f"<td>{_bucket_score(r)}</td>"
            f"<td>{_bucket_score(w)}</td>"
            f"<td>{_bucket_delta(w, r)}</td></tr>"
        )
    return (
        "<table><thead><tr><th>Bucket</th><th>Before: raw model</th><th>After: with harness</th>"
        "<th>Delta</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _bucket_score(row: dict | None) -> str:
    if row is None:
        return "n/a"
    return f'{row["passed"]}/{row["cases"]} ({_pct(row["pass_rate"])})'


def _bucket_delta(with_row: dict | None, without_row: dict | None) -> str:
    if with_row is None or without_row is None:
        return "n/a"
    return _signed_pct(with_row["pass_rate"] - without_row["pass_rate"])


def _reference_table(references: list[dict]) -> str:
    if not references:
        return "<p class=\"subtle\">No reference benchmark runs supplied.</p>"
    rows = []
    for ref in references:
        metrics = "".join(
            f'<span class="pill">{_escape(key)}: {_metric_value(key, float(value))}</span>'
            for key, value in sorted(ref["metric_scores"].items())
            if key != "sample_len"
        )
        comparable = "yes" if ref["leaderboard_comparable"] else "no"
        sample_text = _sample_text(ref["sample_len"], ref["expected_samples"])
        notes = ref["methodology"] or ref["notes"] or "n/a"
        rows.append(
            f"<tr><td>{_escape(ref['benchmark_family'])}</td>"
            f"<td>{_escape(ref['official_task'] or ref['task'])}</td>"
            f"<td>{sample_text}</td>"
            f"<td>{_reference_score(ref)}</td>"
            f"<td>{_escape(comparable)}</td>"
            f"<td>{metrics or 'n/a'}</td>"
            f"<td>{_reference_details(ref)}</td>"
            f"<td>{_escape(notes)}</td></tr>"
        )
    return (
        "<table><thead><tr><th>Benchmark</th><th>Task</th><th>Samples</th>"
        "<th>Primary score</th><th>Leaderboard comparable</th><th>Metrics</th><th>Status details</th><th>Methodology</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _preflight_summary(preflight_path: Path | None) -> dict | None:
    if preflight_path is None:
        return None
    try:
        payload = json.loads(preflight_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {
            "path": str(preflight_path),
            "ok": 0,
            "warn": 0,
            "blocked": 1,
            "checks": [
                {
                    "name": "preflight",
                    "status": "blocked",
                    "detail": f"Could not read preflight JSON at {preflight_path}.",
                    "next_action": "Run `benchrun preflight leaderboard`.",
                }
            ],
        }
    checks = payload.get("checks") if isinstance(payload.get("checks"), list) else []
    normalized = [
        {
            "name": str(check.get("name", "check")),
            "status": str(check.get("status", "blocked")),
            "detail": str(check.get("detail", "")),
            "next_action": check.get("next_action"),
        }
        for check in checks
        if isinstance(check, dict)
    ]
    return {
        "path": str(preflight_path),
        "ok": sum(1 for check in normalized if check["status"] == "ok"),
        "warn": sum(1 for check in normalized if check["status"] == "warn"),
        "blocked": sum(1 for check in normalized if check["status"] == "blocked"),
        "checks": normalized,
    }


def _preflight_section(preflight: dict | None) -> str:
    if preflight is None:
        return '<p class="subtle">No preflight report supplied.</p>'
    return (
        '<div class="cards">'
        f'<div class="card"><div class="label">Ready checks</div><div class="value">{preflight["ok"]}</div><div class="detail">ok</div></div>'
        f'<div class="card"><div class="label">Warnings</div><div class="value">{preflight["warn"]}</div><div class="detail">needs attention before full runs</div></div>'
        f'<div class="card"><div class="label">Blocked</div><div class="value">{preflight["blocked"]}</div><div class="detail">must resolve for all lanes</div></div>'
        "</div>"
        + _preflight_table(preflight)
    )


def _preflight_table(preflight: dict) -> str:
    rows = [
        check
        for check in preflight.get("checks", [])
        if check.get("status") in {"warn", "blocked"}
    ]
    if not rows:
        return '<p class="subtle">No preflight warnings or blockers.</p>'
    body = "".join(
        f"<tr><td>{_escape(row['name'])}</td>"
        f"<td>{_status_badge(str(row['status']))}</td>"
        f"<td>{_escape(row['detail'])}</td>"
        f"<td>{_escape(row.get('next_action') or '')}</td></tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Check</th><th>Status</th><th>Detail</th><th>Next action</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _leaderboard_readiness_rows(references: list[dict]) -> list[dict]:
    rows = []
    for ref in references:
        status, reason = _readiness_status(ref)
        rows.append(
            {
                "benchmark": ref["benchmark_family"],
                "score": _reference_score(ref),
                "score_decimal": ref.get("score") if ref.get("status") != "error" else None,
                "samples": _sample_text(ref["sample_len"], ref["expected_samples"]),
                "status": status,
                "role": ref.get("role", "raw_reference"),
                "adapter": ref.get("adapter"),
                "reason": reason,
                "next_action": _readiness_next_action(ref, status),
            }
        )
    return rows


def _leaderboard_snapshot_rows(readiness_rows: list[dict]) -> list[dict]:
    best_by_benchmark: dict[str, dict] = {}
    for row in readiness_rows:
        benchmark = row["benchmark"]
        current = best_by_benchmark.get(benchmark)
        if current is None or _snapshot_rank(row) < _snapshot_rank(current):
            best_by_benchmark[benchmark] = row
    return [
        best_by_benchmark[benchmark]
        for benchmark in sorted(best_by_benchmark, key=_benchmark_sort_key)
    ]


def _snapshot_rank(row: dict) -> tuple[int, int]:
    status_order = {
        "ready": 0,
        "pilot": 1,
        "methodology check": 2,
        "needs evaluation": 3,
        "missing score": 4,
        "blocked": 5,
    }
    has_score = 0 if row.get("score") not in (None, "n/a", "error") else 1
    return (status_order.get(str(row.get("status")), 99), has_score)


def _benchmark_sort_key(benchmark: str) -> tuple[int, str]:
    order = {
        "AIME 2025": 0,
        "MMLU (standard)": 1,
        "MMLU high school mathematics": 1,
        "GPQA Diamond": 2,
        "SWE-bench Verified": 3,
        "MMMU": 4,
        "TAU-bench": 5,
        "Terminal-Bench": 6,
    }
    return (order.get(benchmark, 99), benchmark)


def _readiness_status(ref: dict) -> tuple[str, str]:
    if ref.get("status") == "error":
        return "blocked", _first_problem(ref) or "The benchmark command failed."
    if ref.get("status") == "generated":
        return "needs evaluation", "A prediction artifact exists, but no scored benchmark result exists yet."
    if ref.get("score") is None:
        return "missing score", "No primary score was extracted from the run artifacts."

    sample_len = ref.get("sample_len")
    expected = ref.get("expected_samples")
    if expected is not None and (sample_len is None or sample_len < expected):
        return "pilot", f"Only {sample_len or 0} of {expected} expected samples were scored."
    if not ref.get("leaderboard_comparable"):
        return "methodology check", "The run is scored, but the config says it is not leaderboard-comparable."
    return "ready", "Full expected sample count scored with a leaderboard-comparable configuration."


def _readiness_next_action(ref: dict, status: str) -> str:
    task = str(ref.get("official_task") or "")
    benchmark = str(ref.get("benchmark_family") or "")
    if status == "ready":
        return "Use this row as the current local leaderboard-style number."
    if benchmark == "GPQA Diamond":
        return "Accept Hugging Face dataset access, run `hf auth login`, then run `benchrun reference gpqa-diamond --full`."
    if benchmark == "SWE-bench Verified" and "mini-extra" in task:
        return "Evaluate generated predictions with `benchrun reference swebench-verified-official-eval --full`."
    if benchmark == "SWE-bench Verified":
        return "Continue with `benchrun reference swebench-verified-next`, then rerun `benchrun reference swebench-verified-official-eval --full`."
    if benchmark == "AIME 2025":
        return "Run `benchrun reference aime25 --full` when the model or prompt changes."
    return "Rerun the configured reference benchmark with the full official sample set."


def _benchmark_capability_rows(readiness_rows: list[dict], preflight: dict | None) -> list[dict]:
    rows = []
    for spec in CAPABILITY_SPECS:
        readiness = _best_readiness_for_spec(readiness_rows, spec)
        preflight_status, preflight_reason, preflight_action = _capability_preflight_status(
            preflight,
            str(spec["benchmark"]),
        )
        if readiness:
            status = _capability_status(readiness["status"])
            score = readiness["score"]
            score_decimal = readiness.get("score_decimal")
            samples = readiness["samples"]
            reason = readiness["reason"]
            next_action = readiness["next_action"]
        else:
            status = "blocked"
            score = "n/a"
            score_decimal = None
            samples = "n/a"
            reason = str(spec["missing_reason"])
            next_action = str(spec["next_action"])

        if preflight_status is not None and readiness is None:
            status = preflight_status
            reason = preflight_reason or reason
            next_action = preflight_action or next_action
        elif preflight_reason and status != "ready":
            reason = f"{reason} Preflight: {preflight_reason}"
            next_action = _combine_actions(next_action, preflight_action)

        rows.append(
            {
                "benchmark": spec["benchmark"],
                "lane": spec["lane"],
                "score": score,
                "score_decimal": score_decimal,
                "samples": samples,
                "status": status,
                "evidence": _compact_text(reason, 520),
                "next_action": _compact_text(next_action, 320),
            }
        )
    return rows


def _best_readiness_for_spec(readiness_rows: list[dict], spec: dict) -> dict | None:
    aliases = set(spec["aliases"])
    candidates = [
        row
        for row in readiness_rows
        if row["benchmark"] in aliases and row.get("role") != "harness_benchmark"
    ]
    if not candidates:
        return None
    return sorted(candidates, key=_snapshot_rank)[0]


def _capability_preflight_status(
    preflight: dict | None,
    benchmark: str,
) -> tuple[str | None, str | None, str | None]:
    if preflight is None:
        return None, None, None
    checks = [
        check
        for check in preflight.get("checks", [])
        if _preflight_check_matches_benchmark(check, benchmark)
        and check.get("status") in {"warn", "blocked"}
    ]
    if not checks:
        return None, None, None
    status = "blocked" if any(check["status"] == "blocked" for check in checks) else "partial"
    detail = "; ".join(f"{check['name']}: {_compact_text(check['detail'], 180)}" for check in checks)
    next_action = next((check.get("next_action") for check in checks if check.get("next_action")), None)
    return status, detail, next_action


def _preflight_check_matches_benchmark(check: dict, benchmark: str) -> bool:
    name = str(check.get("name", "")).lower()
    detail = str(check.get("detail", "")).lower()
    haystack = f"{name} {detail}"
    if benchmark == "MMLU (standard)":
        return "mmlu" in haystack or "logprob" in haystack
    if benchmark == "GPQA Diamond":
        return "gpqa" in haystack or "hugging face" in haystack
    if benchmark == "SWE-bench Verified":
        return "swe-bench" in haystack or "swebench" in haystack or "wsl swe" in haystack
    if benchmark == "AIME 2025":
        return "aime" in haystack
    return benchmark.lower() in haystack


def _capability_status(readiness_status: str) -> str:
    if readiness_status == "ready":
        return "ready"
    if readiness_status in {"pilot", "methodology check", "needs evaluation"}:
        return "partial"
    return "blocked"


def _capability_rank(status: str) -> int:
    return {"ready": 0, "partial": 1, "blocked": 2}.get(status, 2)


def _combine_actions(primary: str | None, secondary: str | None) -> str:
    if not primary:
        return secondary or ""
    if not secondary or secondary == primary:
        return primary
    return f"{primary} Also: {secondary}"


def _compact_text(value: str | None, max_chars: int = 260) -> str:
    if value is None:
        return ""
    compact = " ".join(str(value).split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 3].rstrip() + "..."


def _capability_table(rows: list[dict]) -> str:
    if not rows:
        return "<p class=\"subtle\">No benchmark capability rows available.</p>"
    body = "".join(
        f"<tr><td>{_escape(row['benchmark'])}</td>"
        f"<td>{_escape(row['lane'])}</td>"
        f"<td>{row['score']}</td>"
        f"<td>{_escape(row['samples'])}</td>"
        f"<td>{_status_badge(row['status'])}</td>"
        f"<td>{_escape(row['evidence'])}</td>"
        f"<td>{_escape(row['next_action'])}</td></tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Benchmark</th><th>Lane</th><th>Current score</th><th>Samples</th>"
        "<th>Capability</th><th>Evidence</th><th>Next action</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _readiness_table(rows: list[dict]) -> str:
    if not rows:
        return "<p class=\"subtle\">No reference benchmark runs supplied.</p>"
    body = "".join(
        f"<tr><td>{_escape(row['benchmark'])}</td>"
        f"<td>{row['score']}</td>"
        f"<td>{_escape(row['samples'])}</td>"
        f"<td>{_status_badge(row['status'])}</td>"
        f"<td>{_escape(row['reason'])}</td>"
        f"<td>{_escape(row['next_action'])}</td></tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Benchmark</th><th>Score</th><th>Samples</th>"
        "<th>Readiness</th><th>Why</th><th>Next action</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _snapshot_table(rows: list[dict]) -> str:
    if not rows:
        return "<p class=\"subtle\">No leaderboard snapshot available.</p>"
    body = "".join(
        f"<tr><td>{_escape(row['benchmark'])}</td>"
        f"<td>{row['score']}</td>"
        f"<td>{_escape(row['samples'])}</td>"
        f"<td>{_status_badge(row['status'])}</td>"
        f"<td>{_escape(row['next_action'])}</td></tr>"
        for row in rows
    )
    return (
        "<table><thead><tr><th>Benchmark</th><th>Current score</th><th>Samples</th>"
        "<th>Status</th><th>Next action</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def _status_badge(status: str) -> str:
    css = status.lower().replace(" ", "-")
    return f'<span class="pill {css}">{_escape(status)}</span>'


def _first_problem(ref: dict) -> str | None:
    problems = ref.get("problems") or []
    return str(problems[-1]) if problems else None


def _ceiling_note(with_harness: dict) -> str:
    if with_harness["pass_rate"] < 0.95:
        return ""
    return (
        '<div class="note">Ceiling warning: the harness smoke pack is saturated. '
        "A 100% pass rate is good evidence that current checks are stable, but weak evidence that the "
        "agent is frontier-competitive. The next useful work is harder evals with decimal scoring and "
        "partial credit, not more polishing against this same pack.</div>"
    )


def _model_note(with_harness: dict, without_harness: dict) -> str:
    with_model = with_harness.get("model") or "unknown"
    raw_model = without_harness.get("model") or "unknown"
    if with_model == raw_model:
        return (
            '<div class="note">Same-model comparison: both lanes used '
            f"<code>{_escape(with_model)}</code>. The delta is measuring harness behavior, "
            "prompting, routing, post-processing, and contracts around the same local model.</div>"
        )
    return (
        '<div class="note">Model mismatch warning: the harness lane used '
        f"<code>{_escape(with_model)}</code>, while the raw lane used <code>{_escape(raw_model)}</code>. "
        "Use this only as directional evidence until both lanes use the same model.</div>"
    )


def _difficulty_ladder() -> str:
    rows = [
        (
            "Current smoke pack",
            "Routing, formatting, simple reasoning, no-tool behavior",
            "Keep as regression gate; expect high scores",
        ),
        (
            "Challenge pack",
            "AIME-style math, GPQA-style science, harder logic, longer instruction following",
            "Use decimal scoring and partial credit; avoid 100% targets",
        ),
        (
            "Agent/tool pack",
            "TAU-bench-style tool use, BFCL-style function calling, multi-turn state",
            "Best match for Sir Thaddeus because it tests behavior, not just raw knowledge",
        ),
        (
            "Coding/repair pack",
            "SWE-bench Verified or a local mini issue-repair suite",
            "Use for code agents; expensive but meaningful",
        ),
    ]
    body = "".join(
        f"<tr><td>{_escape(name)}</td><td>{_escape(scope)}</td><td>{_escape(use)}</td></tr>"
        for name, scope, use in rows
    )
    return (
        "<table><thead><tr><th>Tier</th><th>What it tests</th><th>How to use it</th></tr></thead>"
        f"<tbody>{body}</tbody></table>"
    )


def _fmt(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.3f}"


def _sample_text(sample_len: int | None, expected_samples: int | None) -> str:
    if sample_len is None and expected_samples is None:
        return "n/a"
    if expected_samples is None:
        return str(sample_len)
    if sample_len is None:
        return f"n/a / {expected_samples}"
    return f"{sample_len} / {expected_samples}"


def _sample_coverage_text(sample_len: int | None, expected_samples: int | None) -> str:
    if sample_len is None and expected_samples is None:
        return "n/a"
    if expected_samples is None:
        return str(sample_len)
    if sample_len is None:
        return f"n/a of {expected_samples}"
    return f"{sample_len} of {expected_samples}"


def _reference_score(ref: dict) -> str:
    if ref.get("status") == "error":
        return "error"
    return _pct(ref["score"])


def _metric_value(key: str, value: float) -> str:
    if key in {"patch_exists", "patch_successfully_applied"}:
        return "yes" if value >= 1 else "no"
    if key.endswith("_success") or key.endswith("_failure") or key.endswith("_instances"):
        return str(int(value))
    return _pct(value)


def _reference_details(ref: dict) -> str:
    bits = []
    if ref.get("status") and ref["status"] not in ("score", "pass"):
        bits.append(str(ref["status"]))
    if ref.get("attempts") is not None:
        bits.append(f'{ref["attempts"]} calls')
    bits.extend(ref.get("failure_labels") or [])
    bits.extend((ref.get("problems") or [])[:2])
    if not bits:
        return "n/a"
    return "<br>".join(_escape(bit) for bit in bits)


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _signed_pct(value: float) -> str:
    return f"{value * 100:+.1f}pp"


def _signed_score(value: float) -> str:
    return f"{value:+.3f}"


def _fmt_latency(value: int | float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value / 1000:.1f}s"


def _escape(value: str) -> str:
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
