from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from benchrun.capacity_statistics import build_aggregate_report
from benchrun.capacity_timing import estimate_phase_b_invocations
from benchrun.integrity import (
    assert_clean_git_worktrees,
    assert_production_integrity,
    sha256_file,
)
from benchrun.learning_capacity_suites import (
    CANARY_MARKERS,
    build_phase_a_manifests,
    load_frozen_datasets,
    load_prior_exclusions,
    validate_frozen_manifests,
    write_manifests,
)


V1_SUMMARY_SHA256 = "2c27bf3a6668760f56d2bb37d82f872fbf8f141a60bb5a77fe33457ecfdb1b6e"
V2_SUMMARY_SHA256 = "fda23eba03e3deff9544576e330a2e0b91b753a8bfa5be2d89c700dc1b103dae"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build and verify evaluator-only learning-capacity Phase A assets."
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--product-repo", type=Path, required=True)
    parser.add_argument("--write-manifests", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument(
        "--aggregate-output",
        type=Path,
        default=Path("runs/reports/learning-capacity-phase-a/aggregate.json"),
    )
    parser.add_argument(
        "--timing-output",
        type=Path,
        default=Path("runs/reports/learning-capacity-phase-a/timing-estimate.json"),
    )
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    product_repo = args.product_repo.resolve()
    suites_root = repo_root / "experiments" / "suites"
    exclusions = load_prior_exclusions(repo_root, suites_root)
    datasets = load_frozen_datasets(local_files_only=True)
    manifests = build_phase_a_manifests(datasets, exclusions)

    if args.write_manifests:
        write_manifests(manifests, suites_root)
    if args.verify:
        validate_frozen_manifests(manifests, suites_root)
        assert_production_integrity(product_repo, CANARY_MARKERS)
        assert_clean_git_worktrees({"evaluator": repo_root, "product": product_repo})

    aggregate = _aggregate_consumed_evidence(repo_root)
    timing = estimate_phase_b_invocations()
    _write_json(repo_root / args.aggregate_output, aggregate)
    _write_json(repo_root / args.timing_output, timing)

    summary = {
        "schema_version": 1,
        "mode": "verify" if args.verify else "build",
        "model_calls": 0,
        "holdout_outcomes_consumed": 0,
        "suite_fingerprints": {
            suite: manifest["fingerprint_sha256"] for suite, manifest in sorted(manifests.items())
        },
        "aggregate_output": {
            "path": str(args.aggregate_output),
            "sha256": sha256_file(repo_root / args.aggregate_output),
        },
        "timing_output": {
            "path": str(args.timing_output),
            "sha256": sha256_file(repo_root / args.timing_output),
            "passes": timing["passes"],
        },
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    if not timing["passes"]:
        raise SystemExit("Dry timing sentinel failed; Phase B remains unauthorized")


def _aggregate_consumed_evidence(repo_root: Path) -> dict[str, Any]:
    v1_path = repo_root / "runs/support-rationale-distillation-v1/r2/summary.json"
    v2_path = repo_root / "runs/concise-evidence-rationale-distillation-v2/r2/summary.json"
    _assert_hash(v1_path, V1_SUMMARY_SHA256)
    _assert_hash(v2_path, V2_SUMMARY_SHA256)
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    v2 = json.loads(v2_path.read_text(encoding="utf-8"))
    arms = {
        "support_v1_native_base": v1["development"]["native_base"],
        "support_v1_answer_only": v1["development"]["answer_only"],
        "support_v1_full_support": v1["development"]["support_rationale"],
        "concise_v2_native_base": v2["development"]["results"]["native_base"],
        "concise_v2_concise_evidence": v2["development"]["results"]["concise_evidence"],
    }
    report = build_aggregate_report(
        arms,
        pairs=(
            ("support_v1_native_base", "support_v1_answer_only"),
            ("support_v1_native_base", "support_v1_full_support"),
            ("concise_v2_native_base", "concise_v2_concise_evidence"),
        ),
    )
    report["input_artifacts"] = [
        {"role": "v1", "sha256": V1_SUMMARY_SHA256},
        {"role": "v2", "sha256": V2_SUMMARY_SHA256},
    ]
    return report


def _assert_hash(path: Path, expected: str) -> None:
    if not path.is_file():
        raise ValueError(f"Required historical summary is missing: {path}")
    if sha256_file(path) != expected:
        raise ValueError(f"Historical summary drifted: {path}")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
