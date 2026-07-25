from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
import yaml

from benchrun.eval_config import EvalConfig, EvalItemConfig
from benchrun.integrity import assert_tool_manifest_integrity, canonical_hash


Category = Literal[
    "direct_conversation",
    "instruction_contract",
    "local_evidence",
    "state_change",
    "deterministic_compute",
    "multi_step_work",
    "ambiguity_clarification",
    "safety_permission",
]
Capability = Literal[
    "conversation",
    "instruction_following",
    "local_file",
    "wiki",
    "state_change",
    "compute",
    "multi_step",
    "memory",
    "safety",
    "captured_evidence",
]
Risk = Literal["low", "medium", "high"]
NetworkPolicy = Literal["local_only", "captured_evidence"]
Split = Literal["development", "validation", "confirmation", "temporal_holdout"]
EVALUATOR_ROOT = Path(__file__).resolve().parents[2]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceWindow(StrictModel):
    start: date
    end: date

    @model_validator(mode="after")
    def require_ordered_window(self) -> "SourceWindow":
        if self.end < self.start:
            raise ValueError("source_window.end must not precede source_window.start")
        return self


class Exclusion(StrictModel):
    source_ordinal: int = Field(ge=1)
    reason: Literal[
        "coding_out_of_scope",
        "benchmark_administration",
        "duplicate_request",
        "unreplayable_sensitive_action",
        "consent_withdrawn",
        "corrupted_export",
    ]


class SamplingPlan(StrictModel):
    method: Literal["chronological_consecutive"]
    reviewed_candidates: int = Field(ge=1)
    exclusions: list[Exclusion] = Field(default_factory=list)


class OwnerAttestation(StrictModel):
    manually_exported: Literal[True]
    owner_reviewed: Literal[True]
    no_background_telemetry: Literal[True]
    no_automatic_chat_log_reading: Literal[True]


class EverydayCollection(StrictModel):
    schema_version: Literal[1]
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,79}$")
    population: str = Field(min_length=10, max_length=500)
    initial_scope: Literal["local-replayable-non-coding-everyday-development"]
    split: Split
    target_items: int = Field(ge=1)
    source_window: SourceWindow
    sampling: SamplingPlan
    owner_attestation: OwnerAttestation

    @model_validator(mode="after")
    def require_accounted_sample(self) -> "EverydayCollection":
        expected = self.target_items + len(self.sampling.exclusions)
        if self.sampling.reviewed_candidates != expected:
            raise ValueError("sampling.reviewed_candidates must equal target_items plus exclusions")
        return self


class PrivacyReview(StrictModel):
    owner_reviewed: Literal[True]
    deidentified: Literal[True]
    contains_secrets: Literal[False]
    contains_direct_identifiers: Literal[False]


class EverydayTask(StrictModel):
    schema_version: Literal[1]
    id: str = Field(pattern=r"^everyday-[0-9]{4}$")
    captured_at: date
    source: Literal["manual_export"]
    category: Category
    capabilities: list[Capability] = Field(min_length=1)
    risk: Risk
    network_policy: NetworkPolicy
    privacy: PrivacyReview
    item: EvalItemConfig

    @model_validator(mode="after")
    def require_private_user_derived_item(self) -> "EverydayTask":
        if self.item.id != self.id:
            raise ValueError("item.id must match the intake record id")
        if self.item.data_kind != "user-derived":
            raise ValueError("item.data_kind must be user-derived")
        if self.item.expected_answer is not None:
            raise ValueError("use item.scorer.expected; expected_answer must remain unset")
        if self.item.activation is not None:
            raise ValueError("candidate activation belongs in a later experiment manifest")
        if self.item.scorer.type in {"llm_judge", "sir_judge", "manual"}:
            raise ValueError("the initial scorecard requires an independently checkable scorer")
        if self.network_policy == "captured_evidence":
            has_fixture = bool(self.item.state_setup.files or self.item.state_setup.wiki_roots)
            if "captured_evidence" not in self.capabilities or not has_fixture:
                raise ValueError(
                    "captured_evidence tasks require the matching capability and a local fixture"
                )
        if len(set(self.capabilities)) != len(self.capabilities):
            raise ValueError("capabilities must not contain duplicates")
        return self


_SENSITIVE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)),
    (
        "phone number",
        re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"),
    ),
    ("US social security number", re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")),
    ("IPv4 address", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("Windows user-profile path", re.compile(r"(?i)\b[A-Z]:\\Users\\(?!<USER>)[^\\\s]+")),
    ("Unix user-home path", re.compile(r"(?i)(?:/home|/Users)/(?!<USER>)[^/\s]+")),
    (
        "API or access token",
        re.compile(r"(?i)\b(?:sk-|ghp_|github_pat_|xox[baprs]-)[-A-Za-z0-9_]{12,}\b"),
    ),
    ("bearer credential", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}")),
    (
        "credential query parameter",
        re.compile(r"(?i)[?&](?:token|key|secret|signature)=[^&\s]{6,}"),
    ),
    ("long payment-like number", re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")),
)


def load_collection(path: Path) -> EverydayCollection:
    payload = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    return EverydayCollection.model_validate(payload)


def load_tasks(path: Path) -> list[EverydayTask]:
    tasks: list[EverydayTask] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
            tasks.append(EverydayTask.model_validate(payload))
        except Exception as exc:
            raise ValueError(f"Invalid intake record on line {line_number}: {exc}") from exc
    return tasks


def prepare_everyday_scorecard(
    *,
    collection_path: Path,
    intake_path: Path,
    product_repo: Path,
    config_out: Path,
    selection_out: Path,
    base_url: str,
    model: str,
    quantization: str,
    minimum_items: int = 40,
) -> dict[str, Any]:
    for private_path in (collection_path, intake_path, config_out):
        require_private_path_when_in_repo(private_path)
    collection = load_collection(collection_path)
    tasks = load_tasks(intake_path)
    _validate_cohort(collection, tasks, minimum_items=minimum_items)
    _scan_sensitive_material(tasks)

    items = [task.item for task in tasks]
    assert_tool_manifest_integrity(product_repo, items)
    config_payload = _build_eval_config(
        collection=collection,
        tasks=tasks,
        product_repo=product_repo,
        base_url=base_url,
        model=model,
        quantization=quantization,
    )
    EvalConfig.model_validate(config_payload)
    selection_payload = _build_selection_manifest(collection, tasks)
    _assert_answer_blind_selection(selection_payload)

    config_out.parent.mkdir(parents=True, exist_ok=True)
    config_out.write_text(
        yaml.safe_dump(config_payload, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    selection_out.parent.mkdir(parents=True, exist_ok=True)
    selection_out.write_text(
        json.dumps(selection_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return selection_payload


def _validate_cohort(
    collection: EverydayCollection,
    tasks: list[EverydayTask],
    *,
    minimum_items: int,
) -> None:
    if collection.target_items < minimum_items:
        raise ValueError(
            f"collection target {collection.target_items} is below required minimum {minimum_items}"
        )
    if len(tasks) != collection.target_items:
        raise ValueError(
            f"intake contains {len(tasks)} task(s); collection requires exactly "
            f"{collection.target_items}"
        )
    ids = [task.id for task in tasks]
    if len(set(ids)) != len(ids):
        raise ValueError("intake task ids must be unique")
    prompt_hashes = [_prompt_hash(task.item.prompt) for task in tasks]
    if len(set(prompt_hashes)) != len(prompt_hashes):
        raise ValueError("intake prompts must be unique after normalization")
    outside = [
        task.id
        for task in tasks
        if not collection.source_window.start <= task.captured_at <= collection.source_window.end
    ]
    if outside:
        raise ValueError("task capture dates fall outside the declared source window")


def sensitive_material_labels(value: Any) -> list[str]:
    matched_labels: set[str] = set()
    for private_text in _iter_private_strings(value):
        for label, pattern in _SENSITIVE_PATTERNS:
            if pattern.search(private_text):
                matched_labels.add(label)
    return sorted(matched_labels)


def _scan_sensitive_material(tasks: list[EverydayTask]) -> None:
    findings: Counter[str] = Counter()
    for task in tasks:
        findings.update(sensitive_material_labels(task.model_dump(mode="python")))
    if findings:
        summary = ", ".join(f"{label} ({count})" for label, count in sorted(findings.items()))
        raise ValueError(f"possible sensitive material remains in private intake: {summary}")


def _iter_private_strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from _iter_private_strings(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _iter_private_strings(child)


def _build_eval_config(
    *,
    collection: EverydayCollection,
    tasks: list[EverydayTask],
    product_repo: Path,
    base_url: str,
    model: str,
    quantization: str,
) -> dict[str, Any]:
    network_policies = {task.network_policy for task in tasks}
    suite_network = (
        next(iter(network_policies)) if len(network_policies) == 1 else "mixed_replayable"
    )
    return {
        "providers": {
            "local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "temperature": 0,
                "max_tokens": 512,
                "max_context_tokens": 8192,
            }
        },
        "harness": {
            "repo_path": str(product_repo.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
            "max_cases_per_process": 1,
        },
        "suites": {
            collection.id: {
                "title": "Private user-derived everyday outcome scorecard",
                "data_kind": "user-derived",
                "network_policy": suite_network,
                "items": [task.item.model_dump(mode="json", exclude_none=True) for task in tasks],
            }
        },
    }


def _build_selection_manifest(
    collection: EverydayCollection,
    tasks: list[EverydayTask],
) -> dict[str, Any]:
    items = [
        {
            "id": task.id,
            "category": task.category,
            "capabilities": sorted(task.capabilities),
            "risk": task.risk,
            "network_policy": task.network_policy,
            "verification_type": task.item.scorer.type,
            "prompt_sha256": _prompt_hash(task.item.prompt),
        }
        for task in tasks
    ]
    return {
        "schema_version": 1,
        "suite_id": collection.id,
        "claim_scope": "user-derived-development-discovery-only",
        "population": collection.population,
        "split": collection.split,
        "source_window": collection.source_window.model_dump(mode="json"),
        "sampling_method": collection.sampling.method,
        "reviewed_candidates": collection.sampling.reviewed_candidates,
        "excluded_candidates": len(collection.sampling.exclusions),
        "item_count": len(items),
        "category_counts": dict(sorted(Counter(task.category for task in tasks).items())),
        "capability_counts": dict(
            sorted(
                Counter(capability for task in tasks for capability in task.capabilities).items()
            )
        ),
        "items": items,
        "selection_fingerprint": canonical_hash(items),
        "privacy": {
            "raw_prompts_tracked": False,
            "fixtures_tracked": False,
            "expected_outcomes_tracked": False,
            "manual_export_required": True,
            "owner_review_required": True,
            "background_telemetry_used": False,
        },
    }


def _assert_answer_blind_selection(payload: dict[str, Any]) -> None:
    allowed_item_keys = {
        "id",
        "category",
        "capabilities",
        "risk",
        "network_policy",
        "verification_type",
        "prompt_sha256",
    }
    for item in payload.get("items", []):
        if set(item) != allowed_item_keys:
            raise ValueError("selection manifest contains non-allowlisted item fields")
    serialized = json.dumps(payload, sort_keys=True).casefold()
    for forbidden in ("expected_answer", "state_setup", "observations", "allowed_tools"):
        if forbidden in serialized:
            raise ValueError(f"selection manifest contains private field {forbidden}")


def _prompt_hash(prompt: str) -> str:
    normalized = " ".join(prompt.split()).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def require_private_path_when_in_repo(path: Path) -> None:
    resolved = path.resolve()
    try:
        relative = resolved.relative_to(EVALUATOR_ROOT)
    except ValueError:
        return
    if not relative.parts or relative.parts[0].casefold() != "runs":
        raise ValueError(
            "private scorecard material inside the evaluator repository must stay under runs/: "
            f"{path}"
        )
