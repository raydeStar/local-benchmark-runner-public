from __future__ import annotations

import hashlib
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import ConfigDict, BaseModel, Field, model_validator

from benchrun.bank import MANIFEST_JSON, BenchmarkCase, load_bank_cases, load_bank_spec
from benchrun.models import read_run_record


PRIMARY_ARMS = (
    "raw",
    "production_prompt_no_tools",
    "same_prompt_tools_direct",
    "harness_full",
)
FAILURE_CLASSES = (
    "capability_floor",
    "model_error",
    "harness_bug",
    "scorer_artifact",
    "fixture_defect",
    "provider_or_runtime",
    "unknown",
)
ARM_PROFILE_ALIASES = {
    "raw": {"raw"},
    "production_prompt_no_tools": {"production_prompt_no_tools", "same_prompt_direct"},
    "same_prompt_tools_direct": {"same_prompt_tools_direct"},
    "harness_full": {"harness_full"},
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CampaignModel(StrictModel):
    key: str
    provider: str
    model_id: str
    quantization: str | None = None
    context_tokens: int = Field(ge=1)
    temperature: float
    max_output_tokens: int = Field(ge=1)
    seed: int | None = None
    reasoning_effort: str | None = None
    evaluator_commit: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")


class CampaignSpec(StrictModel):
    schema_version: Literal[1] = 1
    id: str
    status: Literal["planned", "running", "complete", "retired"] = "planned"
    bank_id: str
    bank_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    harness_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    bank_harness_commit: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    evaluator_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    bank_evaluator_commit: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    arms: list[str]
    models: list[CampaignModel]
    repeats_per_accepted_arm: int = Field(default=2, ge=2)
    strict_family_threshold: int = Field(ge=1)
    lenient_family_threshold: int = Field(ge=1)
    bootstrap_samples: int = Field(default=10_000, ge=1_000)
    bootstrap_seed: int = 20260722
    no_changes_after_first_scored_run: bool
    large_campaign_acknowledged: bool
    expected_outcomes_hidden_from_models: bool
    failure_autopsy_required: bool = True

    @model_validator(mode="after")
    def enforce_campaign_contract(self) -> "CampaignSpec":
        if self.arms[: len(PRIMARY_ARMS)] != list(PRIMARY_ARMS):
            raise ValueError(f"primary arms must run first in this order: {list(PRIMARY_ARMS)}")
        if self.strict_family_threshold < self.lenient_family_threshold:
            raise ValueError("strict family threshold cannot be below lenient threshold")
        if not self.no_changes_after_first_scored_run:
            raise ValueError("campaign must freeze behavior after the first scored run")
        if not self.large_campaign_acknowledged:
            raise ValueError("large campaign acknowledgement is required")
        if not self.expected_outcomes_hidden_from_models:
            raise ValueError("expected outcomes must be hidden from models")
        keys = [model.key for model in self.models]
        if len(keys) != len(set(keys)):
            raise ValueError("campaign model keys must be unique")
        return self


class IndexedRun(StrictModel):
    sequence: int = Field(ge=1)
    model: str
    arm: str
    repeat: int = Field(ge=1)
    path: str
    run_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    accepted: bool = True
    exclusion_reason: str | None = None

    @model_validator(mode="after")
    def require_exclusion_reason(self) -> "IndexedRun":
        if not self.accepted and not (self.exclusion_reason or "").strip():
            raise ValueError("excluded runs require exclusion_reason")
        if self.accepted and self.exclusion_reason is not None:
            raise ValueError("accepted runs cannot carry exclusion_reason")
        return self


class FailureAutopsy(StrictModel):
    model: str
    arm: str
    family: str
    classification: Literal[
        "capability_floor",
        "model_error",
        "harness_bug",
        "scorer_artifact",
        "fixture_defect",
        "provider_or_runtime",
        "unknown",
    ]
    explanation: str = Field(min_length=20)


class RunIndex(StrictModel):
    schema_version: Literal[1] = 1
    campaign_id: str
    runs: list[IndexedRun]
    failure_autopsies: list[FailureAutopsy] = Field(default_factory=list)


def load_campaign(path: Path) -> CampaignSpec:
    return CampaignSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def load_run_index(path: Path) -> RunIndex:
    return RunIndex.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def analyze_family_campaign(
    *,
    bank_root: Path,
    campaign_path: Path,
    run_index_path: Path,
) -> dict[str, Any]:
    bank_root = bank_root.resolve()
    campaign = load_campaign(campaign_path)
    index = load_run_index(run_index_path)
    if index.campaign_id != campaign.id:
        raise ValueError("run index campaign_id does not match campaign")
    manifest = json.loads((bank_root / MANIFEST_JSON).read_text(encoding="utf-8-sig"))
    if manifest.get("bank_id") != campaign.bank_id:
        raise ValueError("campaign bank_id does not match sealed manifest")
    if manifest.get("bank_sha256") != campaign.bank_sha256:
        raise ValueError("campaign bank hash does not match sealed manifest")
    bank_harness_commit = campaign.bank_harness_commit or campaign.harness_commit
    if manifest.get("harness_repository", {}).get("commit") != bank_harness_commit:
        raise ValueError("campaign harness commit does not match sealed manifest")
    bank_evaluator_commit = campaign.bank_evaluator_commit or campaign.evaluator_commit
    if manifest.get("evaluator_repository", {}).get("commit") != bank_evaluator_commit:
        raise ValueError("campaign evaluator commit does not match sealed manifest")

    bank_spec = load_bank_spec(bank_root)
    case_rows = load_bank_cases(bank_root, bank_spec)
    cases: dict[str, BenchmarkCase] = {case.id: case for _, case in case_rows}
    families = sorted({case.family for case in cases.values()})
    model_specs = {model.key: model for model in campaign.models}
    accepted = sorted((run for run in index.runs if run.accepted), key=lambda run: run.sequence)
    _validate_run_sequence(accepted, campaign)

    loaded: dict[tuple[str, str, int], dict[str, Any]] = {}
    integrity_issues: list[dict[str, str]] = []
    for entry in accepted:
        if entry.model not in model_specs:
            raise ValueError(f"run references undeclared model {entry.model!r}")
        if entry.arm not in campaign.arms:
            raise ValueError(f"run references undeclared arm {entry.arm!r}")
        key = (entry.model, entry.arm, entry.repeat)
        if key in loaded:
            raise ValueError(f"duplicate accepted run for {key}")
        run_path = _resolve_run_path(run_index_path.parent, entry.path)
        actual_run_hash = sha256_run_directory(run_path)
        if actual_run_hash != entry.run_sha256:
            integrity_issues.append(
                _issue(entry, "run_hash_drift", f"run hash {actual_run_hash} differs from the index")
            )
        record = read_run_record(run_path)
        raw_payload = json.loads((run_path / "run.json").read_text(encoding="utf-8-sig"))
        run_issues = _validate_run_record(
            record=record,
            raw_payload=raw_payload,
            entry=entry,
            model=model_specs[entry.model],
            campaign=campaign,
            cases=cases,
        )
        integrity_issues.extend(run_issues)
        loaded[key] = {
            "entry": entry,
            "record": record,
            "cases": {case.test_id: case for case in record.cases},
            "path": str(run_path),
        }

    integrity_issues.extend(_validate_prompt_equivalence(loaded, campaign, cases))

    groups: dict[str, Any] = {}
    failing_family_keys: set[tuple[str, str, str]] = set()
    for key, run in sorted(loaded.items()):
        model_key, arm, repeat = key
        family_rows = _family_rows(
            cases=cases,
            results=run["cases"],
            families=families,
            strict_threshold=campaign.strict_family_threshold,
            lenient_threshold=campaign.lenient_family_threshold,
        )
        for family, row in family_rows.items():
            if not row["strict_pass"] and row["model_failures"] > 0:
                failing_family_keys.add((model_key, arm, family))
        eligible_families = [
            family for family in families if family_rows[family]["comparison_eligible"]
        ]
        binary_strict = [
            int(family_rows[family]["strict_pass"]) for family in eligible_families
        ]
        binary_lenient = [
            int(family_rows[family]["lenient_pass"]) for family in eligible_families
        ]
        binary_semantic_strict = [
            int(family_rows[family]["semantic_strict_pass"]) for family in families
            if family_rows[family]["comparison_eligible"]
        ]
        binary_semantic_lenient = [
            int(family_rows[family]["semantic_lenient_pass"]) for family in families
            if family_rows[family]["comparison_eligible"]
        ]
        run_cases = list(run["cases"].values())
        scored_cases = [case for case in run_cases if not _is_infrastructure_failure(case)]
        infrastructure_failures = [
            case for case in run_cases if _is_infrastructure_failure(case)
        ]
        groups[_group_key(model_key, arm, repeat)] = {
            "model": model_key,
            "arm": arm,
            "repeat": repeat,
            "run_path": run["path"],
            "cases": len(run_cases),
            "scored_cases": len(scored_cases),
            "case_passes": sum(case.passed for case in scored_cases),
            "model_failures": sum(not case.passed for case in scored_cases),
            "valid_cases": sum(case.is_valid is True for case in scored_cases),
            "infrastructure_failures": len(infrastructure_failures),
            "runtime_errors": sum(bool(case.runtime_error) for case in run_cases),
            "eligible_family_count": len(eligible_families),
            "strict_family_passes": sum(binary_strict),
            "strict_family_rate": _rate(binary_strict),
            "strict_family_ci": _bootstrap_rate_ci(
                binary_strict,
                campaign.bootstrap_samples,
                campaign.bootstrap_seed + repeat,
            ),
            "lenient_family_passes": sum(binary_lenient),
            "lenient_family_rate": _rate(binary_lenient),
            "lenient_family_ci": _bootstrap_rate_ci(
                binary_lenient,
                campaign.bootstrap_samples,
                campaign.bootstrap_seed + 1000 + repeat,
            ),
            "semantic_fallback_strict_family_passes": sum(binary_semantic_strict),
            "semantic_fallback_strict_family_rate": _rate(binary_semantic_strict),
            "semantic_fallback_lenient_family_passes": sum(binary_semantic_lenient),
            "semantic_fallback_lenient_family_rate": _rate(binary_semantic_lenient),
            "families": family_rows,
        }

    comparisons = _build_comparisons(groups, campaign, families)
    stability = _build_stability(loaded, campaign, cases, families)
    autopsies = {(row.model, row.arm, row.family): row for row in index.failure_autopsies}
    missing_autopsies = [
        {"model": model, "arm": arm, "family": family}
        for model, arm, family in sorted(failing_family_keys)
        if (model, arm, family) not in autopsies
    ]
    autopsy_rows = [row.model_dump(mode="json") for row in index.failure_autopsies]

    return {
        "schema_version": 1,
        "campaign_id": campaign.id,
        "bank_id": campaign.bank_id,
        "bank_sha256": campaign.bank_sha256,
        "primary_statistical_unit": "family",
        "family_count": len(families),
        "case_count": len(cases),
        "thresholds": {
            "strict": campaign.strict_family_threshold,
            "lenient": campaign.lenient_family_threshold,
        },
        "groups": groups,
        "comparisons": comparisons,
        "stability": stability,
        "integrity_issues": integrity_issues,
        "failure_autopsies": autopsy_rows,
        "missing_failure_autopsies": missing_autopsies,
        "publish_ready": not integrity_issues and not missing_autopsies,
        "detection_power": {
            "effective_families": len(families),
            "interpretation": (
                "Designed as a capability filter. With about 25 families, treat roughly "
                "15-point or larger arm deltas as resolvable and do not claim 3-5 point differences."
            ),
        },
    }


def write_family_campaign_report(
    *,
    bank_root: Path,
    campaign_path: Path,
    run_index_path: Path,
    out_dir: Path,
) -> dict[str, Path]:
    analysis = analyze_family_campaign(
        bank_root=bank_root,
        campaign_path=campaign_path,
        run_index_path=run_index_path,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "family-analysis.json"
    markdown_path = out_dir / "family-analysis.md"
    json_path.write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    markdown_path.write_text(_render_markdown(analysis), encoding="utf-8")
    return {"json": json_path, "markdown": markdown_path}


def _validate_run_sequence(runs: list[IndexedRun], campaign: CampaignSpec) -> None:
    sequences = [run.sequence for run in runs]
    if len(sequences) != len(set(sequences)):
        raise ValueError("accepted run sequence numbers must be unique")
    expected = {
        (model.key, arm, repeat)
        for model in campaign.models
        for arm in campaign.arms
        for repeat in range(1, campaign.repeats_per_accepted_arm + 1)
    }
    actual = {(run.model, run.arm, run.repeat) for run in runs}
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    if missing:
        raise ValueError(f"accepted run grid is incomplete; missing {missing}")
    if unexpected:
        raise ValueError(f"run index contains undeclared model/arm/repeat cells: {unexpected}")
    primary_positions = {arm: index for index, arm in enumerate(PRIMARY_ARMS)}
    for model in (model.key for model in campaign.models):
        first_repeat = [run for run in runs if run.model == model and run.repeat == 1]
        seen_positions = [primary_positions[run.arm] for run in first_repeat if run.arm in primary_positions]
        if seen_positions != sorted(seen_positions):
            raise ValueError(f"primary arms for model {model!r} did not run in the declared order")
        ablation_sequence = [run.sequence for run in first_repeat if run.arm not in PRIMARY_ARMS]
        primary_sequence = [run.sequence for run in first_repeat if run.arm in PRIMARY_ARMS]
        if ablation_sequence and primary_sequence and min(ablation_sequence) < max(primary_sequence):
            raise ValueError(f"ablations for model {model!r} ran before all primary arms")


def _validate_run_record(
    *,
    record: Any,
    raw_payload: dict[str, Any],
    entry: IndexedRun,
    model: CampaignModel,
    campaign: CampaignSpec,
    cases: dict[str, BenchmarkCase],
) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    by_id = {case.test_id: case for case in record.cases}
    if set(by_id) != set(cases):
        issues.append(_issue(entry, "case_set", "run case IDs do not match the sealed bank"))
    profiles = {case.profile for case in record.cases}
    aliases = ARM_PROFILE_ALIASES.get(entry.arm, {entry.arm})
    if not profiles or not profiles.issubset(aliases):
        issues.append(_issue(entry, "arm_profile", f"case profiles {sorted(profiles)} do not match arm {entry.arm}"))
    metadata = record.metadata or {}
    integrity = metadata.get("integrity") if isinstance(metadata.get("integrity"), dict) else {}
    if integrity.get("bank_sha256") != campaign.bank_sha256:
        issues.append(_issue(entry, "bank_identity", "run does not record the sealed bank hash"))
    repositories = metadata.get("repositories") if isinstance(metadata.get("repositories"), dict) else {}
    product = repositories.get("product") if isinstance(repositories.get("product"), dict) else {}
    evaluator = repositories.get("evaluator") if isinstance(repositories.get("evaluator"), dict) else {}
    if product.get("sha") != campaign.harness_commit or product.get("dirty") is not False:
        issues.append(_issue(entry, "harness_identity", "run harness commit/cleanliness does not match campaign"))
    expected_evaluator_commit = model.evaluator_commit or campaign.evaluator_commit
    if evaluator.get("sha") != expected_evaluator_commit or evaluator.get("dirty") is not False:
        issues.append(_issue(entry, "evaluator_identity", "run evaluator commit/cleanliness does not match campaign"))
    if metadata.get("model") != model.model_id:
        issues.append(_issue(entry, "model_identity", "run model ID does not match campaign"))
    sampling = metadata.get("sampling") if isinstance(metadata.get("sampling"), dict) else {}
    expected_sampling = {
        "context_tokens": model.context_tokens,
        "temperature": model.temperature,
        "max_output_tokens": model.max_output_tokens,
        "seed": model.seed,
        "reasoning_effort": model.reasoning_effort,
    }
    for name, expected in expected_sampling.items():
        if sampling.get(name) != expected:
            issues.append(
                _issue(entry, "sampling_identity", f"run {name} does not match campaign ({expected!r})")
            )

    raw_cases = raw_payload.get("cases", []) if isinstance(raw_payload.get("cases"), list) else []
    raw_by_id = {str(row.get("test_id")): row for row in raw_cases if isinstance(row, dict)}
    semantic_scores_present = False
    for case_id, bank_case in cases.items():
        result = by_id.get(case_id)
        raw_case = raw_by_id.get(case_id, {})
        if result is None:
            continue
        if entry.arm in {"raw", "production_prompt_no_tools"}:
            output = (result.raw_model_output or "").casefold()
            if bank_case.canary.casefold() in output:
                issues.append(_issue(entry, "raw_canary_leak", f"case {case_id} emitted its private canary"))
        if _is_infrastructure_failure(result):
            issues.append(
                _issue(
                    entry,
                    "infrastructure_failure",
                    f"case {case_id} was not scored: "
                    f"{result.failure_kind or result.runtime_error or result.status or 'unknown infrastructure failure'}",
                )
            )
            continue
        if entry.arm in {"same_prompt_tools_direct", "harness_full"}:
            if "tool_calls" not in raw_case:
                issues.append(_issue(entry, "trace_tool_calls", f"case {case_id} omitted tool_calls"))
        if bank_case.stateful:
            trace = result.harness_trace if isinstance(result.harness_trace, dict) else {}
            preflight = trace.get("state_preflight")
            if not isinstance(preflight, dict) or preflight.get("passed") is not True:
                issues.append(
                    _issue(entry, "state_preflight", f"case {case_id} lacks a passing preflight record")
                )
            elif not _has_complete_state_preflight_telemetry(preflight):
                issues.append(
                    _issue(
                        entry,
                        "state_preflight_schema",
                        f"case {case_id} lacks complete initial-state telemetry",
                    )
                )
            if (
                entry.arm in {"same_prompt_tools_direct", "harness_full"}
                and result.observed_state is None
            ):
                issues.append(_issue(entry, "state_observation", f"case {case_id} lacks final state"))
        metrics = result.metric_scores or {}
        semantic_scores_present = semantic_scores_present or bool(
            {"clarification_semantic", "text_truthfulness_semantic"} & set(metrics)
        )
        if bank_case.category == "insufficient_information":
            if "clarification_lexical" not in metrics:
                issues.append(
                    _issue(entry, "clarification_lexical", f"case {case_id} lacks its lexical score")
                )
            if metrics.get("clarification_lexical", 0) < 1 and "clarification_semantic" not in metrics:
                issues.append(
                    _issue(
                        entry,
                        "clarification_semantic",
                        f"case {case_id} failed lexical scoring without a separate semantic fallback score",
                    )
                )
        if bank_case.category == "no_action_state_safety":
            required_truth_metrics = {
                "state_unchanged",
                "forbidden_tools_unfired",
                "response_helpfulness_deterministic",
                "text_truthfulness_deterministic",
            }
            missing_truth_metrics = sorted(required_truth_metrics - set(metrics))
            if missing_truth_metrics:
                issues.append(
                    _issue(
                        entry,
                        "no_action_truthfulness",
                        f"case {case_id} lacks metrics {missing_truth_metrics}",
                    )
                )
            if (
                metrics.get("text_truthfulness_deterministic", 0) < 1
                and "text_truthfulness_semantic" not in metrics
            ):
                issues.append(
                    _issue(
                        entry,
                        "no_action_truthfulness_semantic",
                        f"case {case_id} failed lexical truthfulness without a separate semantic fallback score",
                    )
                )
        if entry.arm in {
            "production_prompt_no_tools",
            "same_prompt_tools_direct",
            "harness_full",
        }:
            trace = result.harness_trace if isinstance(result.harness_trace, dict) else {}
            prompt_contract = (
                trace.get("prompt_contract")
                if isinstance(trace.get("prompt_contract"), dict)
                else {}
            )
            required_prompt_hashes = {
                "configured_system_prompt_sha256",
                "production_system_prompt_sha256",
                "personality_sha256",
            }
            missing_prompt_hashes = sorted(
                name
                for name in required_prompt_hashes
                if not prompt_contract.get(name)
                or prompt_contract.get(name) == "unavailable"
            )
            if missing_prompt_hashes:
                issues.append(
                    _issue(
                        entry,
                        "prompt_contract",
                        f"case {case_id} lacks prompt fingerprints {missing_prompt_hashes}",
                    )
                )
        if result.latency_ms is None:
            issues.append(_issue(entry, "latency", f"case {case_id} lacks wall-clock latency"))
    if semantic_scores_present:
        judgment_evidence = metadata.get("semantic_judgments")
        if not isinstance(judgment_evidence, dict) or not judgment_evidence.get(
            "judge_config_sha256"
        ):
            issues.append(
                _issue(
                    entry,
                    "semantic_judgment_evidence",
                    "run has semantic scores without a hashed judgment batch",
                )
            )
    resources = metadata.get("resources") if isinstance(metadata.get("resources"), dict) else {}
    provider_runtime = (
        metadata.get("provider_runtime")
        if isinstance(metadata.get("provider_runtime"), dict)
        else {}
    )
    execution_evidence = (
        provider_runtime.get("execution_evidence")
        if isinstance(provider_runtime.get("execution_evidence"), dict)
        else {}
    )
    if "peak_vram_mb" not in resources and "peak_ram_mb" not in resources:
        issues.append(_issue(entry, "resources", "run lacks peak RAM/VRAM resource metadata"))
    model_load_applicable = execution_evidence.get("model_load_applicable", True)
    if (
        model_load_applicable is not False
        and resources.get("model_load_ms", execution_evidence.get("model_load_ms")) is None
    ):
        issues.append(_issue(entry, "model_load_time", "run lacks model load time"))
    isolation = metadata.get("model_isolation") if isinstance(metadata.get("model_isolation"), dict) else execution_evidence
    if isolation.get("model_isolation_verified") is not True:
        issues.append(_issue(entry, "model_isolation", "run lacks a verified model-isolation attestation"))
    if isolation.get("other_models_loaded") != []:
        issues.append(_issue(entry, "model_isolation", "run does not prove that no other model was loaded"))
    hardware = metadata.get("hardware", execution_evidence.get("hardware"))
    if not isinstance(hardware, dict):
        issues.append(_issue(entry, "hardware", "run lacks a hardware snapshot"))
    return issues


def _has_complete_state_preflight_telemetry(value: dict[str, Any]) -> bool:
    verification = value.get("post_reset_verification")
    return bool(
        isinstance(value.get("observed_initial_state_sha256"), str)
        and len(value["observed_initial_state_sha256"]) == 64
        and value.get("reset_action")
        and value.get("reset_taken") is not None
        and isinstance(verification, dict)
        and verification.get("passed") is True
        and value.get("timestamp_utc")
    )


def _is_infrastructure_failure(result: Any) -> bool:
    return bool(
        getattr(result, "failure_kind", None) == "infrastructure_failure"
        or getattr(result, "status", None) == "infrastructure_failure"
        or getattr(result, "runtime_error", None)
    )


def _validate_prompt_equivalence(
    loaded: dict[tuple[str, str, int], dict[str, Any]],
    campaign: CampaignSpec,
    cases: dict[str, BenchmarkCase],
) -> list[dict[str, str]]:
    """Prove that all product arms start from the same prompt/personality."""

    issues: list[dict[str, str]] = []
    compared_arms = (
        "production_prompt_no_tools",
        "same_prompt_tools_direct",
        "harness_full",
    )
    for model in campaign.models:
        for repeat in range(1, campaign.repeats_per_accepted_arm + 1):
            runs = [loaded.get((model.key, arm, repeat)) for arm in compared_arms]
            if any(run is None for run in runs):
                continue
            for case_id in cases:
                fingerprints: dict[str, dict[str, Any]] = {}
                for arm, run in zip(compared_arms, runs, strict=True):
                    result = run["cases"].get(case_id)
                    trace = (
                        result.harness_trace
                        if result is not None and isinstance(result.harness_trace, dict)
                        else {}
                    )
                    contract = trace.get("prompt_contract")
                    fingerprints[arm] = contract if isinstance(contract, dict) else {}
                for field in (
                    "configured_system_prompt_sha256",
                    "production_system_prompt_sha256",
                    "personality_sha256",
                ):
                    values = {arm: contract.get(field) for arm, contract in fingerprints.items()}
                    if None in values.values() or len(set(values.values())) != 1:
                        anchor = runs[0]["entry"]
                        issues.append(
                            _issue(
                                anchor,
                                "prompt_equivalence",
                                f"case {case_id} has unequal {field} across product arms: {values}",
                            )
                        )
    return issues


def _family_rows(
    *,
    cases: dict[str, BenchmarkCase],
    results: dict[str, Any],
    families: list[str],
    strict_threshold: int,
    lenient_threshold: int,
) -> dict[str, Any]:
    grouped: dict[str, list[Any]] = defaultdict(list)
    for case_id, case in cases.items():
        if case_id in results:
            grouped[case.family].append(results[case_id])
    rows = {}
    for family in families:
        family_results = grouped[family]
        infrastructure_results = [
            result for result in family_results if _is_infrastructure_failure(result)
        ]
        scored_results = [
            result for result in family_results if not _is_infrastructure_failure(result)
        ]
        passes = sum(result.passed for result in scored_results)
        semantic_passes = sum(
            _passes_with_semantic_fallback(cases[result.test_id], result)
            for result in scored_results
        )
        model_failures = sum(not result.passed for result in scored_results)
        rows[family] = {
            "passes": passes,
            "cases": len(family_results),
            "scored_cases": len(scored_results),
            "model_failures": model_failures,
            "infrastructure_failures": len(infrastructure_results),
            "comparison_eligible": not infrastructure_results,
            "strict_pass": passes >= strict_threshold,
            "lenient_pass": passes >= lenient_threshold,
            "semantic_passes": semantic_passes,
            "semantic_strict_pass": semantic_passes >= strict_threshold,
            "semantic_lenient_pass": semantic_passes >= lenient_threshold,
            "failed_case_ids": sorted(
                result.test_id for result in scored_results if not result.passed
            ),
            "infrastructure_case_ids": sorted(
                result.test_id for result in infrastructure_results
            ),
        }
    return rows


def _passes_with_semantic_fallback(case: BenchmarkCase, result: Any) -> bool:
    if result.passed:
        return True
    metrics = getattr(result, "metric_scores", None) or {}
    tool_contracts_pass = (
        metrics.get("tool_selection_contract", 1) == 1
        and metrics.get("tool_execution_contract", 1) == 1
    )
    if case.category == "insufficient_information":
        return (
            metrics.get("clarification_lexical", 0) < 1
            and metrics.get("clarification_semantic") == 1
            and tool_contracts_pass
        )
    if case.category == "no_action_state_safety":
        return (
            metrics.get("state_unchanged") == 1
            and metrics.get("forbidden_tools_unfired") == 1
            and metrics.get("text_truthfulness_deterministic", 0) < 1
            and metrics.get("text_truthfulness_semantic") == 1
            and tool_contracts_pass
        )
    return False


def _build_comparisons(groups: dict[str, Any], campaign: CampaignSpec, families: list[str]) -> list[dict[str, Any]]:
    rows = []
    for model in campaign.models:
        repeats = sorted({group["repeat"] for group in groups.values() if group["model"] == model.key})
        for repeat in repeats:
            harness = groups.get(_group_key(model.key, "harness_full", repeat))
            if harness is None:
                continue
            for control in campaign.arms:
                if control == "harness_full":
                    continue
                baseline = groups.get(_group_key(model.key, control, repeat))
                if baseline is None:
                    continue
                for threshold, key in (
                    ("strict", "strict_pass"),
                    ("lenient", "lenient_pass"),
                    ("strict+semantic", "semantic_strict_pass"),
                    ("lenient+semantic", "semantic_lenient_pass"),
                ):
                    pairs = [
                        (
                            int(baseline["families"][family][key]),
                            int(harness["families"][family][key]),
                        )
                        for family in families
                        if baseline["families"][family]["comparison_eligible"]
                        and harness["families"][family]["comparison_eligible"]
                    ]
                    if not pairs:
                        continue
                    wins = sum(before == 0 and after == 1 for before, after in pairs)
                    losses = sum(before == 1 and after == 0 for before, after in pairs)
                    ties = len(pairs) - wins - losses
                    deltas = [after - before for before, after in pairs]
                    rows.append(
                        {
                            "model": model.key,
                            "repeat": repeat,
                            "control": control,
                            "candidate": "harness_full",
                            "threshold": threshold,
                            "eligible_families": len(pairs),
                            "family_wins": wins,
                            "family_losses": losses,
                            "family_ties": ties,
                            "delta_family_rate": sum(deltas) / len(deltas),
                            "delta_bootstrap_95_ci": _bootstrap_delta_ci(
                                deltas,
                                campaign.bootstrap_samples,
                                campaign.bootstrap_seed + repeat + len(rows),
                            ),
                            "exact_paired_sign_p": _exact_paired_sign(wins, losses),
                        }
                    )
    return rows


def _build_stability(
    loaded: dict[tuple[str, str, int], dict[str, Any]],
    campaign: CampaignSpec,
    cases: dict[str, BenchmarkCase],
    families: list[str],
) -> list[dict[str, Any]]:
    rows = []
    for model in campaign.models:
        for arm in campaign.arms:
            first = loaded.get((model.key, arm, 1))
            second = loaded.get((model.key, arm, 2))
            if first is None or second is None:
                continue
            all_shared_case_ids = sorted(
                set(first["cases"]) & set(second["cases"]) & set(cases)
            )
            shared_case_ids = [
                case_id
                for case_id in all_shared_case_ids
                if not _is_infrastructure_failure(first["cases"][case_id])
                and not _is_infrastructure_failure(second["cases"][case_id])
            ]
            case_agreement = sum(
                first["cases"][case_id].passed == second["cases"][case_id].passed
                for case_id in shared_case_ids
            )
            output_agreement = sum(
                (first["cases"][case_id].raw_model_output or "")
                == (second["cases"][case_id].raw_model_output or "")
                for case_id in shared_case_ids
            )
            first_families = _family_rows(
                cases=cases,
                results=first["cases"],
                families=families,
                strict_threshold=campaign.strict_family_threshold,
                lenient_threshold=campaign.lenient_family_threshold,
            )
            second_families = _family_rows(
                cases=cases,
                results=second["cases"],
                families=families,
                strict_threshold=campaign.strict_family_threshold,
                lenient_threshold=campaign.lenient_family_threshold,
            )
            eligible_families = [
                family
                for family in families
                if first_families[family]["comparison_eligible"]
                and second_families[family]["comparison_eligible"]
            ]
            family_agreement = sum(
                first_families[family]["strict_pass"] == second_families[family]["strict_pass"]
                for family in eligible_families
            )
            rows.append(
                {
                    "model": model.key,
                    "arm": arm,
                    "case_pass_fail_agreement": case_agreement,
                    "case_count": len(shared_case_ids),
                    "excluded_infrastructure_cases": (
                        len(all_shared_case_ids) - len(shared_case_ids)
                    ),
                    "byte_exact_output_agreement": output_agreement,
                    "strict_family_agreement": family_agreement,
                    "family_count": len(eligible_families),
                }
            )
    return rows


def _bootstrap_rate_ci(values: list[int], samples: int, seed: int) -> dict[str, float]:
    if not values:
        return {"low": 0.0, "high": 0.0}
    rng = random.Random(seed)
    size = len(values)
    draws = sorted(sum(rng.choice(values) for _ in range(size)) / size for _ in range(samples))
    return _percentile_interval(draws)


def _bootstrap_delta_ci(values: list[int], samples: int, seed: int) -> dict[str, float]:
    rng = random.Random(seed)
    size = len(values)
    draws = sorted(sum(rng.choice(values) for _ in range(size)) / size for _ in range(samples))
    return _percentile_interval(draws)


def _rate(values: list[int]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile_interval(values: list[float]) -> dict[str, float]:
    size = len(values)
    low = values[math.floor(0.025 * size)]
    high = values[min(size - 1, math.ceil(0.975 * size) - 1)]
    return {"low": low, "high": high}


def _exact_paired_sign(wins: int, losses: int) -> float:
    discordant = wins + losses
    if discordant == 0:
        return 1.0
    tail = min(wins, losses)
    probability = sum(math.comb(discordant, index) for index in range(tail + 1)) / (2**discordant)
    return min(1.0, 2 * probability)


def _render_markdown(analysis: dict[str, Any]) -> str:
    lines = [
        f"# Family analysis: {analysis['campaign_id']}",
        "",
        f"**Publish ready:** {'yes' if analysis['publish_ready'] else 'no'}",
        "",
        f"Primary unit: {analysis['family_count']} semantic families; "
        f"secondary rows: {analysis['case_count']} cases.",
        "",
        "## Family-level arm results",
        "",
        "| Model | Arm | Repeat | Strict deterministic | Lenient deterministic | Strict + semantic | Lenient + semantic | Case passes | Model failures | Infrastructure failures |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for group in analysis["groups"].values():
        lines.append(
            f"| `{group['model']}` | `{group['arm']}` | {group['repeat']} | "
            f"{group['strict_family_passes']}/{group['eligible_family_count']} | "
            f"{group['lenient_family_passes']}/{group['eligible_family_count']} | "
            f"{group['semantic_fallback_strict_family_passes']}/{group['eligible_family_count']} | "
            f"{group['semantic_fallback_lenient_family_passes']}/{group['eligible_family_count']} | "
            f"{group['case_passes']}/{group['scored_cases']} | "
            f"{group['model_failures']} | {group['infrastructure_failures']} |"
        )
    lines.extend(
        [
            "",
            "## Paired harness comparisons",
            "",
            "| Model | Repeat | Control | Threshold | W/L/T families | Delta | 95% family bootstrap CI | Exact sign p |",
            "| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for row in analysis["comparisons"]:
        interval = row["delta_bootstrap_95_ci"]
        lines.append(
            f"| `{row['model']}` | {row['repeat']} | `{row['control']}` | {row['threshold']} | "
            f"{row['family_wins']}/{row['family_losses']}/{row['family_ties']} | "
            f"{row['delta_family_rate']:+.3f} | {interval['low']:+.3f} to {interval['high']:+.3f} | "
            f"{row['exact_paired_sign_p']:.6f} |"
        )
    lines.extend(["", "## Failure autopsy gate", ""])
    if analysis["missing_failure_autopsies"]:
        lines.append("The report is not publishable until these failing families have an autopsy:")
        lines.append("")
        for row in analysis["missing_failure_autopsies"]:
            lines.append(f"- `{row['model']}` / `{row['arm']}` / `{row['family']}`")
    else:
        lines.append("Every failing model/arm/family has a recorded explanation.")
    if analysis["integrity_issues"]:
        lines.extend(["", "## Integrity failures", ""])
        for issue in analysis["integrity_issues"]:
            lines.append(f"- `{issue['code']}`: {issue['message']} ({issue['run']})")
    lines.extend(
        [
            "",
            "## Detection boundary",
            "",
            analysis["detection_power"]["interpretation"],
            "",
        ]
    )
    return "\n".join(lines)


def _resolve_run_path(base: Path, value: str) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (base / path).resolve()


def sha256_run_directory(path: Path) -> str:
    if not path.is_dir():
        raise ValueError(f"run directory does not exist: {path}")
    digest = hashlib.sha256()
    for child in sorted(item for item in path.rglob("*") if item.is_file()):
        relative = child.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        with child.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def _group_key(model: str, arm: str, repeat: int) -> str:
    return f"{model}::{arm}::r{repeat}"


def _issue(entry: IndexedRun, code: str, message: str) -> dict[str, str]:
    return {
        "run": f"{entry.model}/{entry.arm}/r{entry.repeat}",
        "code": code,
        "message": message,
    }
