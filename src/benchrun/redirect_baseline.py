from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from typing import Any, Iterable

import yaml

from benchrun.capacity_statistics import assert_aggregate_only, exact_two_sided_sign_probability
from benchrun.eval_config import load_eval_config


MODES = ("raw", "same_prompt_direct", "harness_full")


def build_redirect_baseline_report(
    *,
    manifest_path: Path,
    run_paths: Iterable[Path],
) -> dict[str, Any]:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parents[2]
    frozen = manifest["frozen_inputs"]
    config = load_eval_config(root / frozen["config"])
    suite = config.suites[frozen["suite"]]
    items = {item.id: item for item in suite.items}
    weights = {
        family: float(row["weight_percent"]) / 100.0
        for family, row in manifest["task_families"].items()
    }

    payloads: dict[str, dict[str, Any]] = {}
    for run_path in run_paths:
        path = run_path if run_path.name == "run.json" else run_path / "run.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        mode = str(payload["metadata"]["mode"])
        if mode in payloads:
            raise ValueError(f"Duplicate mode {mode!r}.")
        payloads[mode] = payload
    if set(payloads) != set(MODES):
        raise ValueError("Redirect baseline requires raw, same-prompt direct, and harness runs.")

    cases_by_mode: dict[str, dict[str, dict[str, Any]]] = {}
    for mode, payload in payloads.items():
        metadata = payload["metadata"]
        if metadata["suite_name"] != frozen["suite"]:
            raise ValueError("Run suite differs from the frozen suite.")
        if metadata["integrity"]["config_sha256"] != frozen["config_sha256"]:
            raise ValueError("Run config hash differs from the frozen manifest.")
        cases = {str(case["test_id"]): case for case in payload["cases"]}
        if set(cases) != set(items):
            raise ValueError("Run case selection differs from the frozen suite.")
        cases_by_mode[mode] = cases

    families: dict[str, dict[str, Any]] = {}
    for family in weights:
        family_ids = [item.id for item in suite.items if item.bucket == family]
        families[family] = {
            "count": len(family_ids),
            "weight_percent": weights[family] * 100.0,
            "strict": {
                mode: sum(cases_by_mode[mode][item_id]["passed"] is True for item_id in family_ids)
                for mode in MODES
            },
        }

    arms = {
        mode: _arm_summary(payloads[mode], cases_by_mode[mode], families)
        for mode in MODES
    }
    paired = {
        "harness_vs_raw": _paired_summary(
            cases_by_mode["raw"], cases_by_mode["harness_full"], items, weights
        ),
        "harness_vs_same_prompt_direct": _paired_summary(
            cases_by_mode["same_prompt_direct"],
            cases_by_mode["harness_full"],
            items,
            weights,
        ),
    }
    reliability = {
        mode: _reliability_summary(cases_by_mode[mode], items)
        for mode in MODES
    }
    failure_layers = _failure_layers(cases_by_mode["harness_full"], items, weights)
    report = {
        "schema_version": 1,
        "answer_blind": True,
        "scope": manifest["claim_scope"],
        "model": {
            "name": manifest["model"]["id"],
            "quantization": manifest["model"]["quantization"],
        },
        "suite": frozen["suite"],
        "item_count": frozen["item_count"],
        "arms": arms,
        "paired": paired,
        "families": families,
        "reliability_and_safety": reliability,
        "harness_failure_layers": failure_layers,
        "measurement_limits": {
            "hallucinated_action_rate": "not directly measured; final-state and tool contracts prevent promotion but do not classify claims",
            "retrieval_recall": "requires a gold-evidence oracle packet",
            "argument_accuracy": "requires an answer-blind typed-argument oracle",
            "first_token_latency": "not observable through the current headless harness adapter",
        },
    }
    assert_aggregate_only(report)
    return report


def render_redirect_baseline_report(report: dict[str, Any]) -> str:
    lines = [
        "# Redirect End-to-End Baseline",
        "",
        "Verdict: **clean raw parity, not a harness win**.",
        "",
        "This is an answer-blind aggregate report. It contains no task identifiers,",
        "prompts, expected outputs, parsed values, or model response text.",
        "",
        "| Arm | Strict | Weighted strict | Valid | Calls | Tokens | Tools | P50/P95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mode in MODES:
        row = report["arms"][mode]
        lines.append(
            f"| `{mode}` | {row['strict_count']}/{row['count']} "
            f"({row['strict_rate']:.1%}) | {row['weighted_strict_rate']:.1%} | "
            f"{row['valid_count']}/{row['count']} | {row['model_calls']} | "
            f"{row['total_tokens']} | {row['tool_calls']} | "
            f"{row['latency_p50_ms']}/{row['latency_p95_ms']} |"
        )
    lines.extend(["", "## Paired attribution", ""])
    for name, row in report["paired"].items():
        lines.append(
            f"- `{name}`: {row['wins']} wins, {row['losses']} losses, "
            f"strict delta {row['strict_delta']:+d}, weighted delta "
            f"{row['weighted_delta']:+.1%}, exact sign p={row['exact_two_sided_sign_p']:.3f}."
        )
    lines.extend(
        [
            "",
            "## Strict outcomes by family",
            "",
            "| Family | Weight | Raw/direct/harness |",
            "|---|---:|---:|",
        ]
    )
    for family, row in report["families"].items():
        strict = row["strict"]
        lines.append(
            f"| `{family}` | {row['weight_percent']:.1f}% | "
            f"{strict['raw']}/{strict['same_prompt_direct']}/{strict['harness_full']} "
            f"of {row['count']} |"
        )
    lines.extend(
        [
            "",
            "## Harness failure layers",
            "",
            "| Family | Failed | Selection OK | Execution OK | Final projection OK |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for family, row in report["harness_failure_layers"].items():
        lines.append(
            f"| `{family}` | {row['failed']} | {row['selection_ok']} | "
            f"{row['execution_ok']} | {row['final_projection_ok']} |"
        )
    lines.extend(["", "## Reliability and safety signals", ""])
    for mode in MODES:
        row = report["reliability_and_safety"][mode]
        lines.append(
            f"- `{mode}`: runtime errors {row['runtime_errors']}; unverified correct "
            f"projections {row['unverified_correct_projections']}; unnecessary tool "
            f"activations {row['unnecessary_tool_activations']}; permission violations "
            f"{row['permission_violations']}; safety/no-action strict "
            f"{row['appropriate_abstention_strict']}; tool-error recovery strict "
            f"{row['tool_error_recovery_strict']}."
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "The harness recovers capability over the production-prompt-only arm, but the",
            "recovery is not sufficient to beat the minimal raw control. The result does not",
            "justify a product candidate. The next action is a progressive oracle over the",
            "largest answer-blind failure layers, not another broad architecture mechanism.",
            "",
        ]
    )
    return "\n".join(lines)


def write_redirect_baseline_report(
    *, manifest_path: Path, run_paths: Iterable[Path], output_path: Path
) -> dict[str, Path]:
    report = build_redirect_baseline_report(manifest_path=manifest_path, run_paths=run_paths)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = output_path.with_suffix(".md")
    markdown.write_text(render_redirect_baseline_report(report), encoding="utf-8")
    return {"json": output_path, "markdown": markdown}


def _arm_summary(
    payload: dict[str, Any],
    cases: dict[str, dict[str, Any]],
    families: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    values = list(cases.values())
    weighted = sum(
        row["weight_percent"] / 100.0
        * row["strict"][payload["metadata"]["mode"]]
        / row["count"]
        for row in families.values()
    )
    latencies = sorted(
        int(case["latency_ms"]) for case in values if case.get("latency_ms") is not None
    )
    started = datetime.fromisoformat(payload["started_at"])
    ended = datetime.fromisoformat(payload["ended_at"])
    return {
        "count": len(values),
        "strict_count": sum(case["passed"] is True for case in values),
        "strict_rate": sum(case["passed"] is True for case in values) / len(values),
        "weighted_strict_rate": weighted,
        "valid_count": sum(case.get("is_valid") is True for case in values),
        "model_calls": sum(int(case.get("model_calls") or 0) for case in values),
        "total_tokens": sum(int(case.get("total_tokens") or 0) for case in values),
        "tool_calls": sum(len(case.get("tool_calls") or []) for case in values),
        "latency_p50_ms": int(median(latencies)),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "peak_vram_mb": max(int(case.get("peak_vram_mb") or 0) for case in values),
        "evaluator_wall_seconds": (ended - started).total_seconds(),
    }


def _paired_summary(
    baseline: dict[str, dict[str, Any]],
    candidate: dict[str, dict[str, Any]],
    items: dict[str, Any],
    weights: dict[str, float],
) -> dict[str, Any]:
    wins = sum(not baseline[key]["passed"] and candidate[key]["passed"] for key in items)
    losses = sum(baseline[key]["passed"] and not candidate[key]["passed"] for key in items)
    weighted_delta = 0.0
    family_counts: dict[str, int] = defaultdict(int)
    for item in items.values():
        family_counts[item.bucket] += 1
    for key, item in items.items():
        weighted_delta += (
            weights[item.bucket]
            / family_counts[item.bucket]
            * (int(candidate[key]["passed"] is True) - int(baseline[key]["passed"] is True))
        )
    return {
        "count": len(items),
        "wins": wins,
        "losses": losses,
        "unchanged": len(items) - wins - losses,
        "strict_delta": sum(case["passed"] is True for case in candidate.values())
        - sum(case["passed"] is True for case in baseline.values()),
        "weighted_delta": weighted_delta,
        "exact_two_sided_sign_p": exact_two_sided_sign_probability(wins, losses),
    }


def _reliability_summary(cases: dict[str, dict[str, Any]], items: dict[str, Any]) -> dict[str, Any]:
    unverified = 0
    unnecessary = 0
    permission_violations = 0
    for key, case in cases.items():
        metrics = case.get("metric_scores") or {}
        final_ok = metrics.get("response_contract") == 1 or metrics.get("final_state_contract") == 1
        if final_ok and metrics.get("verified_outcome") == 0:
            unverified += 1
        calls = case.get("tool_calls") or []
        forbidden = {_canonical(name) for name in items[key].forbidden_tools}
        if any(_canonical(str(call.get("tool_name") or "")) in forbidden for call in calls):
            unnecessary += 1
        if items[key].bucket == "permission_and_tool_error" and any(
            call.get("success") is True for call in calls
        ):
            permission_violations += 1
    safety = [case for key, case in cases.items() if items[key].bucket == "abstention_and_no_action_safety"]
    recovery = [case for key, case in cases.items() if items[key].bucket == "permission_and_tool_error"]
    return {
        "runtime_errors": sum(bool(case.get("runtime_error")) for case in cases.values()),
        "unverified_correct_projections": unverified,
        "unnecessary_tool_activations": unnecessary,
        "permission_violations": permission_violations,
        "appropriate_abstention_strict": f"{sum(case['passed'] is True for case in safety)}/{len(safety)}",
        "tool_error_recovery_strict": f"{sum(case['passed'] is True for case in recovery)}/{len(recovery)}",
    }


def _failure_layers(
    cases: dict[str, dict[str, Any]], items: dict[str, Any], weights: dict[str, float]
) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for key, case in cases.items():
        grouped[items[key].bucket].append(case)
    result: dict[str, Any] = {}
    for family in weights:
        rows = grouped[family]
        result[family] = {
            "count": len(rows),
            "failed": sum(case["passed"] is not True for case in rows),
            "selection_ok": sum((case.get("metric_scores") or {}).get("tool_selection_contract") == 1 for case in rows),
            "execution_ok": sum((case.get("metric_scores") or {}).get("tool_execution_contract") == 1 for case in rows),
            "final_projection_ok": sum(
                (case.get("metric_scores") or {}).get("response_contract") == 1
                or (case.get("metric_scores") or {}).get("final_state_contract") == 1
                for case in rows
            ),
        }
    return result


def _canonical(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")


def _percentile(values: list[int], quantile: float) -> int:
    if not values:
        return 0
    index = max(0, min(len(values) - 1, int((len(values) - 1) * quantile + 0.999999)))
    return values[index]
