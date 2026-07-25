"""End-to-end smoke run over a demo bank against any OpenAI-compatible endpoint.

This exists so the framework is runnable, not just readable. It compiles a
non-sealed bank into an ordinary eval config, runs it, and prints a
family-clustered report.

It deliberately refuses to run against a sealed, unretired bank. Those banks are
judges, and a judge is spent the moment its expected outcomes are exercised
casually.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from benchrun.bank import load_bank_cases, load_bank_spec, validate_bank
from benchrun.bank_eval import compile_bank_eval_config
from benchrun.eval_runner import run_eval_suite
from benchrun.release_guard import bank_is_protected

DEFAULT_BASE_URL = "http://127.0.0.1:1234/v1"
DEFAULT_MODES = ("raw", "harness_full")


class QuickstartRefused(ValueError):
    """Raised when quickstart is pointed at a bank it must not spend."""


@dataclass
class FamilyResult:
    family: str
    category: str
    total: int = 0
    passed: int = 0
    infrastructure_failures: int = 0
    failed_cases: list[str] = field(default_factory=list)

    @property
    def strict(self) -> bool:
        """Every mutation passed. The predeclared primary metric."""
        return self.total > 0 and self.passed == self.total

    @property
    def lenient(self) -> bool:
        return self.total > 0 and self.passed >= self.total - 1

    @property
    def clean(self) -> bool:
        """No infrastructure failure contaminated this family."""
        return self.infrastructure_failures == 0


@dataclass
class QuickstartReport:
    bank_id: str
    bank_sha256: str | None
    model: str
    base_url: str
    mode_results: dict[str, list[FamilyResult]] = field(default_factory=dict)
    run_dirs: list[Path] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "bank_id": self.bank_id,
            "bank_sha256": self.bank_sha256,
            "model": self.model,
            "base_url": self.base_url,
            "run_dirs": [str(path) for path in self.run_dirs],
            "modes": {
                mode: {
                    "strict_family_completion": sum(1 for row in rows if row.strict),
                    "lenient_family_completion": sum(1 for row in rows if row.lenient),
                    "families": len(rows),
                    "cases_passed": sum(row.passed for row in rows),
                    "cases_total": sum(row.total for row in rows),
                    "infrastructure_failures": sum(row.infrastructure_failures for row in rows),
                    "per_family": [
                        {
                            "family": row.family,
                            "category": row.category,
                            "passed": row.passed,
                            "total": row.total,
                            "strict": row.strict,
                            "lenient": row.lenient,
                            "infrastructure_failures": row.infrastructure_failures,
                        }
                        for row in rows
                    ],
                }
                for mode, rows in self.mode_results.items()
            },
        }


def is_infrastructure_failure(case: dict[str, Any]) -> bool:
    """Infrastructure failure is not model failure and must never be scored as one.

    A transport error, an unreachable endpoint or a harness crash says nothing
    about the model. Counting it as a wrong answer silently understates the
    model and corrupts the comparison between arms.
    """

    return bool(
        case.get("failure_kind") == "infrastructure_failure"
        or case.get("status") == "infrastructure_failure"
        or case.get("runtime_error")
    )


def cluster_by_family(run_dir: Path, bank_root: Path) -> list[FamilyResult]:
    """Group a run's case results into family units."""

    spec = load_bank_spec(bank_root)
    by_id = {case.id: case for _path, case in load_bank_cases(bank_root, spec)}

    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8-sig"))
    families: dict[str, FamilyResult] = {}
    for result in record.get("cases", []):
        case_id = result.get("test_id")
        case = by_id.get(case_id)
        if case is None:
            continue
        row = families.setdefault(
            case.family, FamilyResult(family=case.family, category=case.category)
        )
        row.total += 1
        if is_infrastructure_failure(result):
            row.infrastructure_failures += 1
            row.failed_cases.append(f"{case_id} (infrastructure)")
        elif result.get("passed"):
            row.passed += 1
        else:
            row.failed_cases.append(case_id)
    return [families[name] for name in sorted(families)]


def write_quickstart_config(
    bank_root: Path,
    output_dir: Path,
    *,
    base_url: str,
    model: str,
    max_tokens: int,
    timeout_seconds: int,
    provider_type: str = "local",
    mock_responses: dict[str, str] | None = None,
) -> Path:
    """Write a base config for an OpenAI-compatible endpoint, then compile the bank."""

    output_dir.mkdir(parents=True, exist_ok=True)
    base_config = output_dir / "quickstart-base.yaml"
    # `local` is the OpenAI-compatible path: base_url plus model, no API key.
    # Works with LM Studio, llama.cpp, vLLM, Ollama's OpenAI shim, or a hosted
    # endpoint behind a proxy. `mock` is the seam the tests use so the pipeline
    # can be exercised end to end without inference.
    provider: dict[str, Any] = {
        "type": provider_type,
        "base_url": base_url,
        "model": model,
        "temperature": 0,
        "max_tokens": max_tokens,
        "timeout_seconds": timeout_seconds,
        "supports_tools": True,
    }
    if mock_responses is not None:
        provider["responses"] = dict(mock_responses)
    base_config.write_text(
        yaml.safe_dump({"providers": {"endpoint": provider}}, sort_keys=False),
        encoding="utf-8",
    )
    compiled = output_dir / "quickstart-compiled.yaml"
    # allow_draft: the demo bank is intentionally not a sealed judge.
    compile_bank_eval_config(bank_root, base_config, compiled, allow_draft=True)
    return compiled


def run_quickstart(
    bank_root: Path,
    *,
    base_url: str = DEFAULT_BASE_URL,
    model: str,
    modes: list[str] | None = None,
    runs_dir: Path = Path("runs"),
    work_dir: Path | None = None,
    max_tokens: int = 512,
    timeout_seconds: int = 120,
    label: str = "quickstart",
    provider_type: str = "local",
    mock_responses: dict[str, str] | None = None,
) -> QuickstartReport:
    bank_root = Path(bank_root).resolve()
    if bank_is_protected(bank_root):
        raise QuickstartRefused(
            f"Refusing to run quickstart against {bank_root.name!r}: it is a sealed, "
            "unretired bank. Sealed banks are judges and must not be spent on smoke "
            "tests. Use banks/demo instead."
        )

    report_validation = validate_bank(bank_root)
    errors = [issue for issue in report_validation.issues if issue.severity == "error"]
    if errors:
        raise QuickstartRefused(
            f"Bank {bank_root.name!r} does not validate: {errors[0].message}"
        )

    spec = load_bank_spec(bank_root)
    modes = list(modes or DEFAULT_MODES)
    work_dir = Path(work_dir or runs_dir / "quickstart-config")
    compiled = write_quickstart_config(
        bank_root,
        work_dir,
        base_url=base_url,
        model=model,
        max_tokens=max_tokens,
        timeout_seconds=timeout_seconds,
        provider_type=provider_type,
        mock_responses=mock_responses,
    )

    report = QuickstartReport(
        bank_id=spec.id,
        bank_sha256=report_validation.bank_sha256,
        model=model,
        base_url=base_url,
    )
    for mode in modes:
        run_dirs = run_eval_suite(
            config_path=compiled,
            suite_name=spec.id,
            provider_name="endpoint",
            modes=[mode],
            label=f"{label}-{mode}",
            runs_dir=runs_dir,
        )
        for run_dir in run_dirs:
            report.run_dirs.append(run_dir)
            report.mode_results[mode] = cluster_by_family(run_dir, bank_root)
    return report


def render_report(report: QuickstartReport) -> str:
    """Family-clustered text report. Families are the unit, not cases."""

    lines = [
        "",
        f"Quickstart: bank `{report.bank_id}` against {report.base_url}",
        f"Model: {report.model}",
        f"Bank SHA-256: {report.bank_sha256}",
        "",
    ]
    for mode, rows in report.mode_results.items():
        strict = sum(1 for row in rows if row.strict)
        lenient = sum(1 for row in rows if row.lenient)
        cases_passed = sum(row.passed for row in rows)
        cases_total = sum(row.total for row in rows)
        infra = sum(row.infrastructure_failures for row in rows)

        lines.append(f"--- arm: {mode} ---")
        lines.append("")
        header = f"{'family':<24} {'category':<24} {'cases':>7}  {'strict':>6}  {'lenient':>7}"
        lines.append(header)
        lines.append("-" * len(header))
        for row in rows:
            lines.append(
                f"{row.family:<24} {row.category:<24} "
                f"{f'{row.passed}/{row.total}':>7}  "
                f"{'yes' if row.strict else 'no':>6}  "
                f"{'yes' if row.lenient else 'no':>7}"
            )
        lines.append("")
        lines.append(
            f"  strict family completion : {strict}/{len(rows)} "
            f"(all mutations correct)"
        )
        lines.append(f"  lenient family completion: {lenient}/{len(rows)}")
        lines.append(f"  case completion          : {cases_passed}/{cases_total}")
        if infra:
            lines.append(
                f"  infrastructure failures  : {infra}  "
                "<- NOT model failures; these invalidate the affected families"
            )
        failed = [name for row in rows for name in row.failed_cases]
        if failed:
            lines.append(f"  failed cases             : {', '.join(failed)}")
        lines.append("")

    lines.extend(
        [
            "Families, not cases, are the unit of analysis: four mutations of one",
            "archetype are four measurements of one capability. With 3 families this",
            "run has no statistical power whatsoever - it is a smoke test that proves",
            "the pipeline works end to end. See docs/METHODOLOGY.md.",
            "",
        ]
    )
    for run_dir in report.run_dirs:
        lines.append(f"run artifacts: {run_dir}")
    return "\n".join(lines)
