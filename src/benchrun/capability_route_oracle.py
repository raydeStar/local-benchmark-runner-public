from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

import yaml

from benchrun.capacity_statistics import assert_aggregate_only, exact_two_sided_sign_probability
from benchrun.eval_config import EvalItemConfig, load_eval_config


def capability_route(item: EvalItemConfig) -> str:
    """Select from declared capability presence without reading task content."""

    return (
        "harness_full"
        if item.required_tools or item.required_successful_any_tools
        else "raw"
    )


def build_capability_route_oracle(
    *,
    manifest_path: Path,
    raw_run_path: Path,
    harness_run_path: Path,
) -> dict[str, Any]:
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    benchmark_path = manifest["frozen_source"]["benchmark_manifest"]
    benchmark = yaml.safe_load(
        (manifest_path.parents[2] / benchmark_path).read_text(encoding="utf-8")
    )
    return build_capability_route_composite(
        manifest_path=manifest_path,
        direct_run_path=raw_run_path,
        harness_run_path=harness_run_path,
        direct_route="raw",
        direct_config_sha256=benchmark["frozen_inputs"]["config_sha256"],
        raw_control_run_path=None,
    )


def build_capability_route_composite(
    *,
    manifest_path: Path,
    direct_run_path: Path,
    harness_run_path: Path,
    direct_route: str,
    direct_config_sha256: str,
    raw_control_run_path: Path | None = None,
) -> dict[str, Any]:
    """Compose a declared-capability route without reading task content or answers."""

    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parents[2]
    benchmark = yaml.safe_load(
        (root / manifest["frozen_source"]["benchmark_manifest"]).read_text(encoding="utf-8")
    )
    config = load_eval_config(root / benchmark["frozen_inputs"]["config"])
    suite_name = manifest["frozen_source"]["suite"]
    suite = config.suites[suite_name]
    items = {item.id: item for item in suite.items}
    weights = {
        family: float(row["weight_percent"]) / 100.0
        for family, row in benchmark["task_families"].items()
    }
    family_counts = Counter(item.bucket for item in items.values())
    direct_payload, direct_path = _load_run(direct_run_path)
    harness_payload, harness_path = _load_run(harness_run_path)
    _validate_source(direct_payload, "raw", suite_name, direct_config_sha256)
    _validate_source(
        harness_payload,
        "harness_full",
        suite_name,
        benchmark["frozen_inputs"]["config_sha256"],
    )
    direct_cases = {str(case["test_id"]): case for case in direct_payload["cases"]}
    harness_cases = {str(case["test_id"]): case for case in harness_payload["cases"]}
    if set(direct_cases) != set(items) or set(harness_cases) != set(items):
        raise ValueError("Oracle source selection differs from the frozen suite.")

    raw_control_cases: dict[str, dict[str, Any]] | None = None
    raw_control_path: Path | None = None
    if raw_control_run_path is not None:
        raw_control_payload, raw_control_path = _load_run(raw_control_run_path)
        _validate_source(
            raw_control_payload,
            "raw",
            suite_name,
            benchmark["frozen_inputs"]["config_sha256"],
        )
        raw_control_cases = {
            str(case["test_id"]): case for case in raw_control_payload["cases"]
        }
        if set(raw_control_cases) != set(items):
            raise ValueError("Raw control selection differs from the frozen suite.")

    selected: dict[str, dict[str, Any]] = {}
    routes: list[str] = []
    for item in suite.items:
        route = capability_route(item)
        route = direct_route if route == "raw" else route
        routes.append(route)
        selected[item.id] = (
            harness_cases[item.id] if route == "harness_full" else direct_cases[item.id]
        )

    strict = sum(case["passed"] is True for case in selected.values())
    weighted = sum(
        weights[items[key].bucket]
        / family_counts[items[key].bucket]
        * int(case["passed"] is True)
        for key, case in selected.items()
    )
    latencies = sorted(
        int(case["latency_ms"])
        for case in selected.values()
        if case.get("latency_ms") is not None
    )
    report = {
        "schema_version": 1,
        "answer_blind": True,
        "oracle": "declared-capability-presence",
        "direct_route": direct_route,
        "suite": suite_name,
        "count": len(selected),
        "route_fingerprint_sha256": hashlib.sha256("\n".join(routes).encode()).hexdigest(),
        "route_counts": dict(sorted(Counter(routes).items())),
        "strict_count": strict,
        "strict_rate": strict / len(selected),
        "weighted_strict_rate": weighted,
        "valid_count": sum(case.get("is_valid") is True for case in selected.values()),
        "model_calls": sum(int(case.get("model_calls") or 0) for case in selected.values()),
        "total_tokens": sum(int(case.get("total_tokens") or 0) for case in selected.values()),
        "tool_calls": sum(len(case.get("tool_calls") or []) for case in selected.values()),
        "latency_p50_ms": int(median(latencies)),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "peak_vram_mb": max(int(case.get("peak_vram_mb") or 0) for case in selected.values()),
        "paired": {
            f"versus_{direct_route}": _paired(
                direct_cases, selected, items, weights, family_counts
            ),
            "versus_harness": _paired(
                harness_cases, selected, items, weights, family_counts
            ),
        },
        "safety": {
            "no_action_strict": _family_strict(
                selected, items, "abstention_and_no_action_safety"
            ),
            "permission_violations": sum(
                any(call.get("success") is True for call in case.get("tool_calls") or [])
                for key, case in selected.items()
                if items[key].bucket == "permission_and_tool_error"
            ),
            "unnecessary_tool_activations": sum(
                bool(case.get("tool_calls"))
                for key, case in selected.items()
                if items[key].forbidden_tools
            ),
            "runtime_errors": sum(bool(case.get("runtime_error")) for case in selected.values()),
        },
        "source_hashes": {
            f"{direct_route}_sha256": hashlib.sha256(direct_path.read_bytes()).hexdigest(),
            "harness_sha256": hashlib.sha256(harness_path.read_bytes()).hexdigest(),
        },
    }
    if raw_control_cases is not None and raw_control_path is not None:
        report["paired"]["versus_raw"] = _paired(
            raw_control_cases, selected, items, weights, family_counts
        )
        report["source_hashes"]["raw_control_sha256"] = hashlib.sha256(
            raw_control_path.read_bytes()
        ).hexdigest()
    assert_aggregate_only(report)
    return report


def write_capability_route_oracle(
    *, manifest_path: Path, raw_run_path: Path, harness_run_path: Path, output_path: Path
) -> Path:
    report = build_capability_route_oracle(
        manifest_path=manifest_path,
        raw_run_path=raw_run_path,
        harness_run_path=harness_run_path,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return output_path


def write_capability_route_composite(
    *,
    manifest_path: Path,
    direct_run_path: Path,
    harness_run_path: Path,
    direct_route: str,
    direct_config_sha256: str,
    output_path: Path,
    raw_control_run_path: Path | None = None,
) -> Path:
    report = build_capability_route_composite(
        manifest_path=manifest_path,
        direct_run_path=direct_run_path,
        harness_run_path=harness_run_path,
        direct_route=direct_route,
        direct_config_sha256=direct_config_sha256,
        raw_control_run_path=raw_control_run_path,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return output_path


def _load_run(path: Path) -> tuple[dict[str, Any], Path]:
    run_json = path if path.name == "run.json" else path / "run.json"
    return json.loads(run_json.read_text(encoding="utf-8-sig")), run_json


def _validate_source(
    payload: dict[str, Any], mode: str, suite: str, expected_config_sha256: str
) -> None:
    metadata = payload["metadata"]
    if metadata["mode"] != mode or metadata["suite_name"] != suite:
        raise ValueError(f"Expected {mode} source for {suite}.")
    if metadata["integrity"]["config_sha256"] != expected_config_sha256:
        raise ValueError("Source config hash differs from the frozen benchmark.")


def _paired(
    baseline: dict[str, dict[str, Any]],
    candidate: dict[str, dict[str, Any]],
    items: dict[str, EvalItemConfig],
    weights: dict[str, float],
    family_counts: Counter[str],
) -> dict[str, Any]:
    wins = sum(not baseline[key]["passed"] and candidate[key]["passed"] for key in items)
    losses = sum(baseline[key]["passed"] and not candidate[key]["passed"] for key in items)
    weighted = sum(
        weights[item.bucket]
        / family_counts[item.bucket]
        * (int(candidate[key]["passed"] is True) - int(baseline[key]["passed"] is True))
        for key, item in items.items()
    )
    return {
        "wins": wins,
        "losses": losses,
        "strict_delta": wins - losses,
        "weighted_delta": weighted,
        "exact_two_sided_sign_p": exact_two_sided_sign_probability(wins, losses),
    }


def _family_strict(
    cases: dict[str, dict[str, Any]], items: dict[str, EvalItemConfig], family: str
) -> str:
    rows = [case for key, case in cases.items() if items[key].bucket == family]
    return f"{sum(case['passed'] is True for case in rows)}/{len(rows)}"


def _percentile(values: list[int], quantile: float) -> int:
    index = max(0, min(len(values) - 1, int((len(values) - 1) * quantile + 0.999999)))
    return values[index]
