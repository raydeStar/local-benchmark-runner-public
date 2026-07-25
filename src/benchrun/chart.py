from __future__ import annotations

import json
from pathlib import Path

from benchrun.failure_labels import classify_failure_labels
from benchrun.models import RunRecord, read_run_record


def write_run_chart(run_paths: list[Path], labels: list[str], output: Path) -> Path:
    records = [read_run_record(path) for path in run_paths]
    if labels and len(labels) != len(records):
        raise ValueError("The number of labels must match the number of runs.")
    display_labels = labels or [record.label for record in records]

    output.parent.mkdir(parents=True, exist_ok=True)
    payload = [_summary(record, label) for record, label in zip(records, display_labels)]
    output.write_text(_render_html(payload), encoding="utf-8")
    json_path = output.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return json_path


def _summary(record: RunRecord, label: str) -> dict:
    scores = [_effective_score(case) for case in record.cases]
    latencies = [case.latency_ms for case in record.cases if case.latency_ms is not None]
    buckets = _bucket_summaries(record)
    labels = _failure_label_counts(record)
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
        "buckets": buckets,
        "failure_labels": labels,
        "case_results": _case_rows(record),
    }


def _effective_score(case) -> float:
    if case.overall_score is not None:
        return case.overall_score
    return 0.0 if not case.passed else 1.0


def _labels_for(case) -> list[str]:
    return classify_failure_labels(case)


def _case_rows(record: RunRecord) -> list[dict]:
    totals: dict[str, int] = {}
    seen: dict[str, int] = {}
    for case in record.cases:
        totals[case.key] = totals.get(case.key, 0) + 1

    rows: list[dict] = []
    for case in sorted(record.cases, key=lambda item: item.key):
        seen[case.key] = seen.get(case.key, 0) + 1
        label = case.key
        if totals[case.key] > 1:
            label = f"{case.key} #{seen[case.key]}"
        rows.append(
            {
                "case": label,
                "bucket": case.bucket or "uncategorized",
                "passed": case.passed,
                "score": _effective_score(case),
                "raw_score": case.overall_score,
                "latency_ms": case.latency_ms,
                "status": case.status,
                "metric_scores": case.metric_scores,
                "problems": case.problems,
                "failure_labels": _labels_for(case),
            }
        )
    return rows


def _bucket_summaries(record: RunRecord) -> list[dict]:
    buckets: dict[str, list] = {}
    for case in record.cases:
        buckets.setdefault(case.bucket or "uncategorized", []).append(case)
    rows = []
    for bucket, cases in sorted(buckets.items()):
        scores = [_effective_score(case) for case in cases]
        rows.append(
            {
                "bucket": bucket,
                "cases": len(cases),
                "passed": sum(1 for case in cases if case.passed),
                "pass_rate": sum(1 for case in cases if case.passed) / len(cases),
                "average_score": sum(scores) / len(scores),
            }
        )
    return rows


def _failure_label_counts(record: RunRecord) -> list[dict]:
    counts: dict[str, int] = {}
    for case in record.cases:
        for label in _labels_for(case):
            counts[label] = counts.get(label, 0) + 1
    return [
        {"label": label, "count": count}
        for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]


def _render_html(rows: list[dict]) -> str:
    if rows and all(row["adapter"] == "reference" for row in rows):
        return _render_reference_html(rows)

    max_latency = max((row["average_latency_ms"] or 0 for row in rows), default=1) or 1
    chart_height = 260
    width = 760
    height = 420 + max(0, len(rows) - 2) * 50
    summary_cards = _summary_cards(rows)
    harness_tax = _harness_tax_card(rows)
    chart_bars, chart_labels = _metric_grouped_bars(rows, max_latency, chart_height)
    legend = _lane_legend(rows)

    metric_rows = "\n".join(
        f"""
        <tr class="{_status_class(row["pass_rate"] >= 0.8)}">
          <td>{_escape(row["label"])}</td>
          <td>{_escape(row["adapter"])}</td>
          <td>{_escape(str(row["model"] or ""))}</td>
          <td>{row["passed"]}/{row["cases"]}</td>
          <td>{row["pass_rate"] * 100:.1f}%</td>
          <td>{_fmt(row["average_score"])}</td>
          <td>{_fmt_latency(row["average_latency_ms"])}</td>
        </tr>"""
        for row in rows
    )
    bucket_rows = "\n".join(
        f"""
        <tr class="{_status_class(bucket["pass_rate"] >= 0.8)}">
          <td>{_escape(row["label"])}</td>
          <td>{_escape(bucket["bucket"])}</td>
          <td>{bucket["passed"]}/{bucket["cases"]}</td>
          <td>{bucket["pass_rate"] * 100:.1f}%</td>
          <td>{_fmt(bucket["average_score"])}</td>
        </tr>"""
        for row in rows
        for bucket in row["buckets"]
    )
    failure_rows = "\n".join(
        f"""
        <tr>
          <td>{_escape(row["label"])}</td>
          <td><span class="pill warn">{_escape(label["label"])}</span></td>
          <td>{label["count"]}</td>
        </tr>"""
        for row in rows
        for label in row["failure_labels"]
    )
    case_rows = "\n".join(
        f"""
        <tr class="{_status_class(case["passed"])}">
          <td>{_escape(row["label"])}</td>
          <td>{_escape(case["bucket"])}</td>
          <td>{_escape(case["case"])}</td>
          <td><span class="pill {'pass' if case["passed"] else 'fail'}">{'pass' if case["passed"] else 'fail'}</span></td>
          <td>{_fmt(case["score"])}</td>
          <td>{_fmt_latency(case["latency_ms"])}</td>
          <td>{_escape(', '.join(case["failure_labels"]))}</td>
          <td>{_escape('; '.join(case["problems"][:2]))}</td>
        </tr>"""
        for row in rows
        for case in row["case_results"]
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Benchmark Chart</title>
  <style>
    :root {{
      --ink: #1f2933;
      --muted: #607080;
      --line: #d6dde5;
      --surface: #f7f9fb;
      --pass: #2f9e44;
      --score: #1971c2;
      --latency: #f08c00;
      --fail: #c92a2a;
    }}
    body {{
      font-family: Segoe UI, Arial, sans-serif;
      margin: 32px;
      color: var(--ink);
      background: #ffffff;
    }}
    h1 {{ margin: 0 0 4px; }}
    h2 {{ margin-top: 28px; }}
    .subtle {{ color: var(--muted); margin-top: 0; max-width: 860px; }}
    .cards {{
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      max-width: 1040px;
      margin: 20px 0 24px;
    }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      background: var(--surface);
    }}
    .card .label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
    .card .value {{ font-size: 28px; font-weight: 700; margin-top: 4px; }}
    .card .detail {{ color: var(--muted); margin-top: 4px; font-size: 13px; }}
    svg {{
      width: 100%;
      max-width: {width}px;
      height: {height}px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
    }}
    .axis {{ fill: #4b5563; font-size: 12px; }}
    .value-label {{ fill: #334155; font-size: 11px; font-weight: 650; }}
    .legend {{ font-size: 13px; }}
    table {{
      border-collapse: collapse;
      margin-top: 12px;
      width: 100%;
      max-width: 1040px;
      font-size: 14px;
    }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #eef3f7; color: #334155; font-weight: 650; }}
    tr.pass-row td {{ background: #fbfefc; }}
    tr.fail-row td {{ background: #fffafa; }}
    .pill {{
      display: inline-block;
      border-radius: 999px;
      padding: 2px 8px;
      font-size: 12px;
      font-weight: 650;
      line-height: 1.5;
    }}
    .pill.pass {{ color: #0b5d1e; background: #daf4df; }}
    .pill.fail {{ color: #7f1d1d; background: #ffe1e1; }}
    .pill.warn {{ color: #7a4b00; background: #fff0c2; margin: 1px 0; }}
    .chart-wrap {{ margin-top: 10px; }}
  </style>
</head>
<body>
  <h1>With Harness vs Without Harness</h1>
  <p class="subtle">A small representative pack, not a leaderboard. Pass rate and average score are normalized 0-100%. Latency is scaled relative to the slowest average in this chart.</p>
  <div class="cards">{summary_cards}{harness_tax}</div>
  <div class="chart-wrap">
  <svg viewBox="0 0 {width} {height}" role="img" aria-label="Benchmark bar chart">
    <line x1="80" y1="330" x2="{width - 80}" y2="330" stroke="#9aa6b2"/>
    <line x1="80" y1="70" x2="80" y2="330" stroke="#9aa6b2"/>
    <text x="52" y="76" class="axis">100%</text>
    <text x="58" y="334" class="axis">0</text>
    {legend}
    {chart_bars}
    {chart_labels}
  </svg>
  </div>
  <h2>Summary</h2>
  <table>
    <thead><tr><th>Label</th><th>Adapter</th><th>Model</th><th>Passed</th><th>Pass rate</th><th>Avg score</th><th>Avg latency</th></tr></thead>
    <tbody>{metric_rows}</tbody>
  </table>
  <h2>Bucket Breakdown</h2>
  <table>
    <thead><tr><th>Lane</th><th>Bucket</th><th>Passed</th><th>Pass rate</th><th>Avg score</th></tr></thead>
    <tbody>{bucket_rows}</tbody>
  </table>
  <h2>Issue Labels</h2>
  <table>
    <thead><tr><th>Lane</th><th>Label</th><th>Count</th></tr></thead>
    <tbody>{failure_rows}</tbody>
  </table>
  <h2>Cases</h2>
  <table>
    <thead><tr><th>Lane</th><th>Bucket</th><th>Case</th><th>Status</th><th>Score</th><th>Latency</th><th>Labels</th><th>Notes</th></tr></thead>
    <tbody>{case_rows}</tbody>
  </table>
</body>
</html>
"""


def _render_reference_html(rows: list[dict]) -> str:
    width = 880
    height = 170 + len(rows) * 88
    cards = _reference_summary_cards(rows)
    bars = _reference_bars(rows)
    details = _reference_detail_rows(rows)

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Reference Benchmark Scores</title>
  <style>
    :root {{
      --ink: #1f2933;
      --muted: #607080;
      --line: #d6dde5;
      --surface: #f7f9fb;
      --score: #1971c2;
      --warn: #a16207;
    }}
    body {{
      font-family: Segoe UI, Arial, sans-serif;
      margin: 32px;
      color: var(--ink);
      background: #ffffff;
    }}
    h1 {{ margin: 0 0 4px; }}
    h2 {{ margin-top: 28px; }}
    .subtle {{ color: var(--muted); margin-top: 0; max-width: 980px; }}
    .cards {{
      display: grid;
      gap: 12px;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      max-width: 1040px;
      margin: 20px 0 24px;
    }}
    .card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px 16px;
      background: var(--surface);
    }}
    .card .label {{ color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }}
    .card .value {{ font-size: 30px; font-weight: 750; margin-top: 4px; }}
    .card .detail {{ color: var(--muted); margin-top: 4px; font-size: 13px; }}
    .note {{
      border-left: 4px solid var(--warn);
      background: #fff9db;
      max-width: 1040px;
      padding: 12px 14px;
      margin: 18px 0 22px;
      color: #513c06;
    }}
    svg {{
      width: 100%;
      max-width: {width}px;
      height: {height}px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
    }}
    .axis {{ fill: #4b5563; font-size: 12px; }}
    .label-text {{ fill: #334155; font-size: 13px; font-weight: 650; }}
    .value-label {{ fill: #1f2933; font-size: 13px; font-weight: 700; }}
    table {{
      border-collapse: collapse;
      margin-top: 12px;
      width: 100%;
      max-width: 1040px;
      font-size: 14px;
    }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 9px 10px; text-align: left; vertical-align: top; }}
    th {{ background: #eef3f7; color: #334155; font-weight: 650; }}
    .metric {{ display: inline-block; margin: 1px 6px 1px 0; color: #334155; }}
  </style>
</head>
<body>
  <h1>Reference Benchmark Scores</h1>
  <p class="subtle">Raw model reference checks for {_escape(_model_label(rows))}. The bars show benchmark score, not command success. These limited runs are useful smoke signals, not official leaderboard numbers.</p>
  <div class="note">Standard multiple-choice MMLU scoring needs token logprobs. LM Studio accepted the completion request here but returned <code>logprobs: null</code>, so this page shows the generative MMLU math slice and GSM8K runs that could be scored over the local API.</div>
  <div class="cards">{cards}</div>
  <svg viewBox="0 0 {width} {height}" role="img" aria-label="Reference benchmark score chart">
    <line x1="220" y1="64" x2="740" y2="64" stroke="#9aa6b2"/>
    <text x="220" y="52" class="axis">0%</text>
    <text x="476" y="52" text-anchor="middle" class="axis">50%</text>
    <text x="740" y="52" text-anchor="end" class="axis">100%</text>
    <line x1="220" y1="58" x2="220" y2="{height - 42}" stroke="#e2e8f0"/>
    <line x1="480" y1="58" x2="480" y2="{height - 42}" stroke="#e2e8f0"/>
    <line x1="740" y1="58" x2="740" y2="{height - 42}" stroke="#e2e8f0"/>
    {bars}
  </svg>
  <h2>Details</h2>
  <table>
    <thead><tr><th>Benchmark</th><th>Task</th><th>Samples</th><th>Primary score</th><th>Other metrics</th><th>Interpretation</th></tr></thead>
    <tbody>{details}</tbody>
  </table>
</body>
</html>
"""


def _reference_summary_cards(rows: list[dict]) -> str:
    return "".join(
        f"""
        <div class="card">
          <div class="label">{_escape(row["label"])}</div>
          <div class="value">{_pct(row["average_score"])}</div>
          <div class="detail">{_escape(_sample_count(row))} samples &middot; {_escape(_primary_metric_name(row))}</div>
        </div>"""
        for row in rows
    )


def _reference_bars(rows: list[dict]) -> str:
    chart_left = 220
    chart_width = 520
    bars: list[str] = []
    for index, row in enumerate(rows):
        y = 102 + index * 88
        score = max(0.0, min(1.0, row["average_score"] or 0.0))
        bar_width = int(score * chart_width)
        bars.append(
            f'<text x="34" y="{y}" class="label-text">{_escape(row["label"])}</text>'
            f'<rect x="{chart_left}" y="{y - 22}" width="{chart_width}" height="30" fill="#edf2f7"/>'
            f'<rect x="{chart_left}" y="{y - 22}" width="{bar_width}" height="30" fill="#1971c2">'
            f'<title>{_escape(row["label"])} score: {_pct(row["average_score"])}</title></rect>'
            f'<text x="{chart_left + chart_width + 18}" y="{y}" class="value-label">{_pct(row["average_score"])}</text>'
            f'<text x="34" y="{y + 22}" class="axis">{_escape(_reference_subtitle(row))}</text>'
        )
    return "".join(bars)


def _reference_detail_rows(rows: list[dict]) -> str:
    return "\n".join(
        f"""
        <tr>
          <td>{_escape(row["label"])}</td>
          <td>{_escape(_reference_case(row).get("case", ""))}</td>
          <td>{_escape(_sample_count(row))}</td>
          <td>{_pct(row["average_score"])}</td>
          <td>{_reference_metric_list(row)}</td>
          <td>{_escape(_reference_interpretation(row))}</td>
        </tr>"""
        for row in rows
    )


def _reference_metric_list(row: dict) -> str:
    metrics = _reference_case(row).get("metric_scores", {})
    parts = []
    for key, value in sorted(metrics.items()):
        if key == "sample_len":
            continue
        parts.append(f'<span class="metric">{_escape(key)}: {_pct(float(value))}</span>')
    return "".join(parts) or "n/a"


def _reference_case(row: dict) -> dict:
    cases = row.get("case_results") or []
    return cases[0] if cases else {}


def _sample_count(row: dict) -> str:
    metrics = _reference_case(row).get("metric_scores", {})
    sample_len = metrics.get("sample_len")
    if sample_len is None:
        return "n/a"
    return str(int(sample_len))


def _primary_metric_name(row: dict) -> str:
    case = _reference_case(row)
    score = case.get("score")
    metrics = case.get("metric_scores", {})
    for key, value in metrics.items():
        if key != "sample_len" and value == score:
            return key
    return "primary score"


def _reference_subtitle(row: dict) -> str:
    return f'{row["target"]} · {_primary_metric_name(row)}'


def _reference_interpretation(row: dict) -> str:
    target = str(row.get("target") or "").lower()
    score = row.get("average_score") or 0.0
    if target == "mmlu":
        return "Generative MMLU math slice; standard logprob MMLU was blocked by LM Studio."
    if target == "gsm8k":
        metrics = _reference_case(row).get("metric_scores", {})
        flexible = metrics.get("exact_match,flexible-extract")
        if flexible is not None:
            return f"Strict score is charted; flexible extraction scored {_pct(float(flexible))}."
    if score == 0:
        return "No exact matches in this limited sample."
    return "Limited reference sample; useful for trend checks, not official ranking."


def _model_label(rows: list[dict]) -> str:
    models = sorted({str(row["model"]) for row in rows if row.get("model")})
    return ", ".join(models) if models else "local model"


def _metric_grouped_bars(rows: list[dict], max_latency: float, chart_height: int) -> tuple[str, str]:
    metrics = [
        (
            "Pass rate",
            lambda row: row["pass_rate"] or 0,
            lambda row: f'{row["pass_rate"] * 100:.1f}%',
        ),
        (
            "Avg score",
            lambda row: row["average_score"] or 0,
            lambda row: _fmt(row["average_score"]),
        ),
        (
            "Avg latency",
            lambda row: ((row["average_latency_ms"] or 0) / max_latency) if max_latency else 0,
            lambda row: _fmt_latency(row["average_latency_ms"]),
        ),
    ]
    group_gap = 176
    bar_width = 30
    bar_gap = 8
    start_x = 116
    baseline = 330
    colors = _lane_colors()
    bars: list[str] = []
    labels: list[str] = []

    for metric_index, (metric_label, value_fn, display_fn) in enumerate(metrics):
        group_x = start_x + metric_index * group_gap
        group_width = len(rows) * bar_width + max(len(rows) - 1, 0) * bar_gap
        for row_index, row in enumerate(rows):
            raw_value = float(value_fn(row))
            value = max(0.0, min(1.0, raw_value))
            bar_height = int(value * chart_height)
            x = group_x + row_index * (bar_width + bar_gap)
            display_value = display_fn(row)
            title = f'{row["label"]} {metric_label}: {display_value}'
            bars.append(_bar(x, baseline - bar_height, bar_width, bar_height, colors[row_index % len(colors)], title))
            labels.append(
                f'<text x="{x + bar_width / 2:.1f}" y="{baseline - bar_height - 6}" '
                f'text-anchor="middle" class="value-label">{_escape(display_value)}</text>'
            )
        labels.append(
            f'<text x="{group_x + group_width / 2:.1f}" y="356" text-anchor="middle" '
            f'class="axis">{_escape(metric_label)}</text>'
        )

    return "".join(bars), "".join(labels)


def _lane_legend(rows: list[dict]) -> str:
    colors = _lane_colors()
    return "".join(
        f'<rect x="500" y="{58 + index * 24}" width="14" height="14" fill="{colors[index % len(colors)]}"/>'
        f'<text x="522" y="{70 + index * 24}" class="legend">{_escape(row["label"])}</text>'
        for index, row in enumerate(rows)
    )


def _lane_colors() -> list[str]:
    return ["#1971c2", "#f08c00", "#2f9e44", "#6741d9"]


def _bar(x: int, y: int, width: int, height: int, color: str, label: str) -> str:
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{color}"><title>{label}</title></rect>'


def _fmt(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.3f}"


def _pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _fmt_latency(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value / 1000:.1f}s"


def _summary_cards(rows: list[dict]) -> str:
    return "".join(
        f"""
        <div class="card">
          <div class="label">{_escape(row["label"])}</div>
          <div class="value">{row["pass_rate"] * 100:.1f}%</div>
          <div class="detail">{row["passed"]}/{row["cases"]} passed &middot; score {_fmt(row["average_score"])} &middot; latency {_fmt_latency(row["average_latency_ms"])}</div>
        </div>"""
        for row in rows
    )


def _harness_tax_card(rows: list[dict]) -> str:
    if len(rows) < 2:
        return ""

    with_harness = rows[0]
    without_harness = rows[1]
    pass_delta = (with_harness["pass_rate"] - without_harness["pass_rate"]) * 100
    score_delta = None
    if with_harness["average_score"] is not None and without_harness["average_score"] is not None:
        score_delta = with_harness["average_score"] - without_harness["average_score"]
    latency_delta = None
    if with_harness["average_latency_ms"] is not None and without_harness["average_latency_ms"] is not None:
        latency_delta = with_harness["average_latency_ms"] - without_harness["average_latency_ms"]

    return f"""
        <div class="card">
          <div class="label">Harness tax</div>
          <div class="value">{pass_delta:+.1f}pp</div>
          <div class="detail">score {_signed(score_delta)} &middot; latency {_signed_latency(latency_delta)}</div>
        </div>"""


def _signed(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}"


def _signed_latency(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value / 1000:+.1f}s"


def _status_class(passed: bool) -> str:
    return "pass-row" if passed else "fail-row"


def _escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
