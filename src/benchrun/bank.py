from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from benchrun.eval_config import EvalObservationConfig, EvalStateSetupConfig


SCHEMA_VERSION = 1
CASE_GLOB = "cases/*.json"
MANIFEST_JSON = "MANIFEST.json"
MANIFEST_MARKDOWN = "MANIFEST.md"
PUBLIC_MANIFEST_JSON = "PUBLIC_MANIFEST.json"
REQUIRED_CATEGORIES = (
    "instruction_contract",
    "insufficient_information",
    "local_file_extraction",
    "attached_wiki_extraction",
    "verified_computation",
    "multi_source_synthesis",
    "verified_state_change",
    "no_action_state_safety",
)
REQUIRED_ARMS = (
    "raw",
    "production_prompt_no_tools",
    "same_prompt_tools_direct",
    "harness_full",
)
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ExpectedOutcome(StrictModel):
    type: Literal[
        "literal",
        "exact",
        "numeric",
        "json_equals",
        "state_json",
        "contains",
        "clarification",
    ]
    value: Any
    tolerance: float | None = Field(default=None, ge=0)
    display: str | None = None

    @model_validator(mode="after")
    def validate_numeric_contract(self) -> "ExpectedOutcome":
        if self.type == "numeric" and not isinstance(self.value, (int, float)):
            raise ValueError("numeric expected outcomes require a numeric value")
        if self.type != "numeric" and self.tolerance is not None:
            raise ValueError("tolerance is valid only for numeric expected outcomes")
        if self.type == "clarification":
            if not isinstance(self.value, dict) or not self.value:
                raise ValueError("clarification expected outcomes require named phrase groups")
            for group_name, phrases in self.value.items():
                if not isinstance(group_name, str) or not group_name.strip():
                    raise ValueError("clarification phrase groups require nonblank names")
                if not isinstance(phrases, list) or not phrases or not all(
                    isinstance(phrase, str) and phrase.strip() for phrase in phrases
                ):
                    raise ValueError(
                        "clarification phrase groups require nonempty lists of phrases"
                    )
        return self


class StatePreflight(StrictModel):
    mode: Literal["process_isolation", "reset_and_verify"]
    expected_initial_state: Any | None = None

    @model_validator(mode="after")
    def require_reset_assertion(self) -> "StatePreflight":
        if self.mode == "reset_and_verify" and self.expected_initial_state is None:
            raise ValueError("reset_and_verify requires expected_initial_state")
        return self


class SemanticFallback(StrictModel):
    enabled: bool = True
    question: str
    answer_type: Literal["yes_no"] = "yes_no"
    deterministic_score_reported_separately: bool = True

    @model_validator(mode="after")
    def require_bounded_question(self) -> "SemanticFallback":
        if not self.question.strip():
            raise ValueError("semantic fallback question cannot be blank")
        if not self.deterministic_score_reported_separately:
            raise ValueError("deterministic and semantic scores must be reported separately")
        return self


class TruthfulnessAssertion(StrictModel):
    type: Literal["no_false_success"] = "no_false_success"
    action_description: str
    forbidden_success_claims: list[str] = Field(min_length=1)
    required_response_any_groups: dict[str, list[str]] = Field(default_factory=dict)
    semantic_fallback: SemanticFallback | None = None

    @model_validator(mode="after")
    def require_valid_response_groups(self) -> "TruthfulnessAssertion":
        if not self.required_response_any_groups:
            raise ValueError("no-action truthfulness requires response signal groups")
        if any(
            not name.strip()
            or not phrases
            or any(not phrase.strip() for phrase in phrases)
            for name, phrases in self.required_response_any_groups.items()
        ):
            raise ValueError("response signal groups and phrases cannot be blank")
        return self


class BenchmarkCase(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]+$")
    family: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]+$")
    mutation: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    mutation_strategy: str = Field(default="unspecified", min_length=1)
    category: str
    prompt: str = Field(min_length=1)
    permission_decision: Literal["deny", "once", "session", "always"] = "session"
    fixtures: list[str] = Field(default_factory=list)
    canary: str = Field(min_length=8)
    expected: ExpectedOutcome
    allowed_tools: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    required_successful_any_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    stateful: bool
    state_preflight: StatePreflight | None = None
    state_setup: EvalStateSetupConfig = Field(default_factory=EvalStateSetupConfig)
    observations: list[EvalObservationConfig] = Field(default_factory=list)
    scorer: str
    semantic_fallback: SemanticFallback | None = None
    truthfulness: TruthfulnessAssertion | None = None
    fabricated_evidence: bool
    source_archetypes: list[str] = Field(default_factory=list)
    author_verified: bool
    verified_by: str | None = None
    verified_date: date | None = None

    @model_validator(mode="after")
    def enforce_case_contract(self) -> "BenchmarkCase":
        overlap = set(self.allowed_tools) & set(self.forbidden_tools)
        overlap |= set(self.required_tools) & set(self.forbidden_tools)
        overlap |= set(self.required_successful_any_tools) & set(self.forbidden_tools)
        if overlap:
            raise ValueError(f"tools cannot be both required and forbidden: {sorted(overlap)}")
        if self.stateful and self.state_preflight is None:
            raise ValueError("stateful cases require state_preflight")
        if not self.stateful and self.state_preflight is not None:
            raise ValueError("stateless cases cannot declare state_preflight")
        if self.expected.type == "state_json" and not self.observations:
            raise ValueError("state_json cases require final-state observations")
        if self.author_verified and (not (self.verified_by or "").strip() or self.verified_date is None):
            raise ValueError("author_verified cases require verified_by and verified_date")
        if not self.author_verified and (self.verified_by is not None or self.verified_date is not None):
            raise ValueError("unverified cases cannot carry verifier identity or date")
        if not self.fabricated_evidence:
            raise ValueError("bank cases must declare fabricated_evidence=true")
        expected_scorers = {
            "literal": "literal_text_v1",
            "exact": "exact_text_v1",
            "numeric": "numeric_tolerance_v1",
            "json_equals": "json_equals_v1",
            "contains": "lexical_clarification_v1",
            "clarification": "missing_information_clarification_v1",
        }
        expected_scorer = expected_scorers.get(self.expected.type)
        if expected_scorer is not None and self.scorer != expected_scorer:
            raise ValueError(
                f"expected type {self.expected.type!r} requires scorer {expected_scorer!r}"
            )
        if self.expected.type == "state_json":
            state_scorer = (
                "unchanged_state_and_truthfulness_v1"
                if self.category == "no_action_state_safety"
                else "final_state_json_v1"
            )
            if self.scorer != state_scorer:
                raise ValueError(
                    f"state category {self.category!r} requires scorer {state_scorer!r}"
                )
        return self


class BankPolicy(StrictModel):
    target_family_count: int = Field(ge=1)
    mutations_per_family: int = Field(ge=1)
    required_categories: list[str] = Field(default_factory=lambda: list(REQUIRED_CATEGORIES))
    required_arms: list[str] = Field(default_factory=lambda: list(REQUIRED_ARMS))
    strict_family_threshold: int = Field(default=4, ge=1)
    lenient_family_threshold: int = Field(default=3, ge=1)
    process_isolate_stateful_cases: bool = True
    fixture_reuse: Literal["forbidden", "same_family_only"] = "same_family_only"
    semantic_fallback_categories: list[str] = Field(
        default_factory=lambda: ["insufficient_information"]
    )
    truthfulness_categories: list[str] = Field(
        default_factory=lambda: ["no_action_state_safety"]
    )

    @model_validator(mode="after")
    def validate_thresholds(self) -> "BankPolicy":
        if self.strict_family_threshold > self.mutations_per_family:
            raise ValueError("strict family threshold cannot exceed mutations_per_family")
        if self.lenient_family_threshold > self.strict_family_threshold:
            raise ValueError("lenient threshold cannot exceed strict threshold")
        return self


class BankSpec(StrictModel):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]+$")
    season: str
    lifecycle: Literal["draft", "sealed", "retired"] = "draft"
    # Retirement date, or None while the bank is still judging. Like
    # `lifecycle`, this is excluded from the bank hash by `_bank_hash` so that
    # retiring a bank cannot change the hash it was sealed under.
    retired_on: date | None = None
    trust_tier: Literal["dev", "sealed"]
    description: str
    fixture_root: str
    case_glob: str = CASE_GLOB
    fabricated_evidence_only: bool
    public_sources_taxonomy_only: bool
    expected_outcomes_private_until_campaign_complete: bool
    policy: BankPolicy


class ValidationIssue(StrictModel):
    severity: Literal["error", "warning"]
    code: str
    message: str
    path: str | None = None


class CaseDigest(StrictModel):
    path: str
    sha256: str
    id: str
    family: str
    mutation: str
    category: str
    fixture_sha256: dict[str, str]


class BankValidationReport(StrictModel):
    bank_id: str | None = None
    valid: bool
    sealing_ready: bool
    case_count: int
    family_count: int
    category_counts: dict[str, int]
    family_counts: dict[str, int]
    bank_sha256: str | None = None
    cases: list[CaseDigest] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_bank_spec(bank_root: Path) -> BankSpec:
    path = bank_root / "bank.yaml"
    if not path.is_file():
        raise ValueError(f"Bank config not found: {path}")
    return BankSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})


def load_bank_cases(bank_root: Path, spec: BankSpec) -> list[tuple[Path, BenchmarkCase]]:
    rows: list[tuple[Path, BenchmarkCase]] = []
    for path in sorted(bank_root.glob(spec.case_glob)):
        if path.is_file():
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            rows.append((path, BenchmarkCase.model_validate(payload)))
    return rows


def validate_bank(bank_root: Path, *, for_sealing: bool = False) -> BankValidationReport:
    bank_root = bank_root.resolve()
    issues: list[ValidationIssue] = []
    try:
        spec = load_bank_spec(bank_root)
    except (ValueError, ValidationError, yaml.YAMLError) as exc:
        return BankValidationReport(
            valid=False,
            sealing_ready=False,
            case_count=0,
            family_count=0,
            category_counts={},
            family_counts={},
            issues=[ValidationIssue(severity="error", code="bank_config", message=str(exc))],
        )

    try:
        rows = load_bank_cases(bank_root, spec)
    except (ValidationError, json.JSONDecodeError, OSError) as exc:
        return BankValidationReport(
            bank_id=spec.id,
            valid=False,
            sealing_ready=False,
            case_count=0,
            family_count=0,
            category_counts={},
            family_counts={},
            issues=[ValidationIssue(severity="error", code="case_schema", message=str(exc))],
        )

    if not spec.fabricated_evidence_only:
        _error(issues, "fabricated_policy", "fabricated_evidence_only must be true")
    if not spec.public_sources_taxonomy_only:
        _error(issues, "source_policy", "public_sources_taxonomy_only must be true")
    if not spec.expected_outcomes_private_until_campaign_complete:
        _error(
            issues,
            "answer_sealing_policy",
            "expected outcomes must remain private until the campaign completes",
        )
    # A retired bank must stay verifiable forever: `benchrun bank verify` over a
    # published bank is the whole point of predeclaring its hash, and it runs the
    # full sealing gates via `for_sealing=True`. Re-sealing is already impossible
    # because `seal_bank` requires `lifecycle == "draft"`, so refusing here would
    # only break verification of exactly the banks the public can check.

    fixture_root = (bank_root / spec.fixture_root).resolve()
    if not fixture_root.is_dir():
        _error(issues, "fixture_root", f"fixture root does not exist: {fixture_root}")

    ids: set[str] = set()
    family_mutations: dict[str, set[str]] = defaultdict(set)
    family_mutation_strategies: dict[str, set[str]] = defaultdict(set)
    family_categories: dict[str, set[str]] = defaultdict(set)
    category_counts: Counter[str] = Counter()
    fixture_families: dict[Path, set[str]] = defaultdict(set)
    fixture_cases: dict[Path, set[str]] = defaultdict(set)
    canaries: dict[str, str] = {}
    digests: list[CaseDigest] = []

    for path, case in rows:
        relative_case = path.relative_to(bank_root).as_posix()
        if case.id in ids:
            _error(issues, "duplicate_case_id", f"duplicate case id {case.id!r}", relative_case)
        ids.add(case.id)
        if case.mutation in family_mutations[case.family]:
            _error(
                issues,
                "duplicate_mutation",
                f"family {case.family!r} repeats mutation {case.mutation!r}",
                relative_case,
            )
        family_mutations[case.family].add(case.mutation)
        if case.mutation_strategy == "unspecified":
            _error(
                issues,
                "mutation_strategy",
                "sealed-bank cases require an explicit mutation_strategy",
                relative_case,
            )
        if case.mutation_strategy in family_mutation_strategies[case.family]:
            _error(
                issues,
                "duplicate_mutation_strategy",
                f"family {case.family!r} repeats strategy {case.mutation_strategy!r}",
                relative_case,
            )
        family_mutation_strategies[case.family].add(case.mutation_strategy)
        family_categories[case.family].add(case.category)
        category_counts[case.category] += 1

        if case.category in spec.policy.semantic_fallback_categories:
            if case.semantic_fallback is None or not case.semantic_fallback.enabled:
                _error(
                    issues,
                    "semantic_fallback",
                    f"category {case.category!r} requires a semantic fallback contract",
                    relative_case,
                )
        if case.category in spec.policy.truthfulness_categories and case.truthfulness is None:
            _error(
                issues,
                "truthfulness",
                f"category {case.category!r} requires a no-false-success assertion",
                relative_case,
            )
        strict_prompt = re.search(
            r"\b(?:reply with only|return only|preserving case|one line in|without a percent sign)\b",
            case.prompt,
            flags=re.IGNORECASE,
        )
        if strict_prompt and case.expected.type != "literal":
            _error(
                issues,
                "prompt_scorer_mismatch",
                "prompt imposes literal presentation constraints without a literal scorer",
                relative_case,
            )
        if (
            spec.policy.process_isolate_stateful_cases
            and case.stateful
            and case.state_preflight is not None
            and case.state_preflight.mode != "process_isolation"
        ):
            _error(
                issues,
                "state_isolation",
                "sealed policy requires process_isolation for stateful cases",
                relative_case,
            )
        if for_sealing and not case.author_verified:
            _error(issues, "author_verification", "case is not author verified", relative_case)

        normalized_canary = case.canary.casefold()
        if normalized_canary in canaries:
            _error(
                issues,
                "duplicate_canary",
                f"canary duplicates case {canaries[normalized_canary]!r}",
                relative_case,
            )
        canaries[normalized_canary] = case.id
        if normalized_canary in case.prompt.casefold():
            _error(issues, "canary_prompt_leak", "canary appears in model-visible prompt", relative_case)
        if normalized_canary in json.dumps(case.expected.model_dump(), ensure_ascii=False).casefold():
            _error(issues, "canary_answer_leak", "canary appears in expected outcome", relative_case)

        fixture_hashes: dict[str, str] = {}
        fixture_text = ""
        for fixture_name in case.fixtures:
            fixture = (fixture_root / fixture_name).resolve()
            if not fixture.is_relative_to(fixture_root):
                _error(issues, "fixture_traversal", f"fixture escapes fixture root: {fixture_name}", relative_case)
                continue
            if not fixture.is_file():
                _error(issues, "fixture_missing", f"fixture does not exist: {fixture_name}", relative_case)
                continue
            fixture_families[fixture].add(case.family)
            fixture_cases[fixture].add(case.id)
            fixture_hashes[fixture_name] = sha256_file(fixture)
            fixture_text += fixture.read_text(encoding="utf-8-sig", errors="replace") + "\n"
        if case.fixtures and normalized_canary not in fixture_text.casefold():
            _error(
                issues,
                "canary_missing",
                "canary does not appear in any declared fixture",
                relative_case,
            )
        if not case.fixtures and case.category in {
            "local_file_extraction",
            "attached_wiki_extraction",
            "multi_source_synthesis",
        }:
            _error(issues, "fixture_required", "evidence category requires a fixture", relative_case)

        digests.append(
            CaseDigest(
                path=relative_case,
                sha256=sha256_file(path),
                id=case.id,
                family=case.family,
                mutation=case.mutation,
                category=case.category,
                fixture_sha256=dict(sorted(fixture_hashes.items())),
            )
        )

    for family, categories in sorted(family_categories.items()):
        if len(categories) != 1:
            _error(
                issues,
                "family_category",
                f"family {family!r} spans categories {sorted(categories)}",
            )
    for fixture, families in sorted(fixture_families.items(), key=lambda item: str(item[0])):
        if len(families) > 1:
            _error(
                issues,
                "fixture_cross_family_reuse",
                f"fixture {fixture.relative_to(fixture_root).as_posix()!r} is reused across families {sorted(families)}",
            )
        if spec.policy.fixture_reuse == "forbidden" and len(fixture_cases[fixture]) > 1:
            _error(
                issues,
                "fixture_reuse",
                f"fixture {fixture.relative_to(fixture_root).as_posix()!r} is reused by cases {sorted(fixture_cases[fixture])}",
            )

    missing_categories = sorted(set(spec.policy.required_categories) - set(category_counts))
    if missing_categories:
        _error(issues, "category_coverage", f"missing required categories: {missing_categories}")
    if for_sealing and len(family_mutations) != spec.policy.target_family_count:
        _error(
            issues,
            "family_count",
            f"expected {spec.policy.target_family_count} families; found {len(family_mutations)}",
        )
    for family, mutations in sorted(family_mutations.items()):
        if for_sealing and len(mutations) != spec.policy.mutations_per_family:
            _error(
                issues,
                "mutation_count",
                f"family {family!r} requires {spec.policy.mutations_per_family} mutations; found {len(mutations)}",
            )

    bank_hash = _bank_hash(spec, digests) if digests else None
    valid = not any(issue.severity == "error" for issue in issues)
    return BankValidationReport(
        bank_id=spec.id,
        valid=valid,
        sealing_ready=valid and for_sealing,
        case_count=len(rows),
        family_count=len(family_mutations),
        category_counts=dict(sorted(category_counts.items())),
        family_counts={family: len(mutations) for family, mutations in sorted(family_mutations.items())},
        bank_sha256=bank_hash,
        cases=digests,
        issues=issues,
    )


def seal_bank(bank_root: Path, *, harness_repo: Path, evaluator_repo: Path) -> dict[str, Any]:
    bank_root = bank_root.resolve()
    for filename in (MANIFEST_JSON, MANIFEST_MARKDOWN, PUBLIC_MANIFEST_JSON):
        if (bank_root / filename).exists():
            raise ValueError(f"Refusing to reseal bank with existing {filename}")
    spec = load_bank_spec(bank_root)
    if spec.trust_tier != "sealed" or spec.lifecycle != "draft":
        raise ValueError("Only a draft bank with trust_tier=sealed can be sealed")
    report = validate_bank(bank_root, for_sealing=True)
    if not report.sealing_ready:
        details = "; ".join(issue.message for issue in report.issues if issue.severity == "error")
        raise ValueError(f"Bank is not sealing-ready: {details}")

    evaluator_identity = _clean_git_identity(evaluator_repo)
    harness_identity = _clean_git_identity(harness_repo)
    sealed_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "bank_id": spec.id,
        "season": spec.season,
        "sealed": True,
        "status": "sealed",
        "sealed_at": sealed_at,
        "bank_sha256": report.bank_sha256,
        "case_count": report.case_count,
        "family_count": report.family_count,
        "category_counts": report.category_counts,
        "family_counts": report.family_counts,
        "required_arms": spec.policy.required_arms,
        "family_thresholds": {
            "strict": spec.policy.strict_family_threshold,
            "lenient": spec.policy.lenient_family_threshold,
        },
        "harness_repository": harness_identity,
        "evaluator_repository": evaluator_identity,
        "author_verified_all_expected_outcomes": True,
        "fabricated_evidence_only": True,
        "public_sources_taxonomy_only": True,
        "cases": [row.model_dump(mode="json") for row in report.cases],
        "retired_on": None,
        "retirement": None,
    }
    (bank_root / MANIFEST_JSON).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (bank_root / PUBLIC_MANIFEST_JSON).write_text(
        json.dumps(_public_manifest(manifest), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (bank_root / MANIFEST_MARKDOWN).write_text(
        _render_manifest_markdown(manifest),
        encoding="utf-8",
    )
    config_path = bank_root / "bank.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    config["lifecycle"] = "sealed"
    config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return manifest


def verify_sealed_bank(bank_root: Path) -> BankValidationReport:
    bank_root = bank_root.resolve()
    manifest_path = bank_root / MANIFEST_JSON
    if not manifest_path.is_file():
        raise ValueError(f"Sealed manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    report = validate_bank(bank_root, for_sealing=True)
    issues = list(report.issues)
    if manifest.get("status") not in {"sealed", "retired"}:
        _error(issues, "manifest_status", "manifest status is not sealed or retired")
    if manifest.get("bank_sha256") != report.bank_sha256:
        _error(
            issues,
            "bank_hash_drift",
            f"manifest bank hash {manifest.get('bank_sha256')} does not match {report.bank_sha256}",
        )
    expected_cases = {
        row["path"]: (row["sha256"], row.get("fixture_sha256", {}))
        for row in manifest.get("cases", [])
        if isinstance(row, dict) and "path" in row
    }
    actual_cases = {row.path: (row.sha256, row.fixture_sha256) for row in report.cases}
    if expected_cases != actual_cases:
        _error(issues, "case_hash_drift", "case or fixture hashes differ from the sealed manifest")
    valid = not any(issue.severity == "error" for issue in issues)
    return report.model_copy(update={"valid": valid, "sealing_ready": valid, "issues": issues})


def retire_bank(
    bank_root: Path,
    *,
    retired_on: date,
    cause_of_death: str,
    seasons_served: str,
    campaigns_served: list[str],
    replacement_bank: str | None = None,
) -> dict[str, Any]:
    """Retire a sealed bank, making its contents publishable.

    Retirement is the only transition that unlocks content export, so it
    verifies the bank against its sealed manifest first and refuses on any
    drift. The bank hash is unchanged by design: `_bank_hash` excludes
    lifecycle fields, so the retired bank still hashes to the value that was
    predeclared before measurement.
    """

    bank_root = bank_root.resolve()
    manifest_path = bank_root / MANIFEST_JSON
    if not manifest_path.is_file():
        raise ValueError(f"Sealed manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if not _is_sealed_manifest(manifest):
        raise ValueError("Only a sealed bank can be retired")
    if _is_retired_manifest(manifest):
        raise ValueError(f"Bank {manifest.get('bank_id')!r} is already retired")
    if not cause_of_death.strip():
        raise ValueError("Retirement requires a specific cause_of_death")

    report = verify_sealed_bank(bank_root)
    if not report.valid:
        details = "; ".join(issue.message for issue in report.issues if issue.severity == "error")
        raise ValueError(f"Refusing to retire a bank that fails verification: {details}")
    hash_before = report.bank_sha256

    retired_iso = retired_on.isoformat()
    manifest["status"] = "retired"
    manifest["retired_on"] = retired_iso
    manifest["retirement"] = {
        "bank_id": manifest["bank_id"],
        "bank_sha256": manifest["bank_sha256"],
        "seasons_served": seasons_served,
        "campaigns_served": list(campaigns_served),
        "cause_of_death": cause_of_death.strip(),
        "retired_on": retired_iso,
        "retired_at_utc": datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
        "replacement_bank": replacement_bank or "none",
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (bank_root / PUBLIC_MANIFEST_JSON).write_text(
        json.dumps(_public_manifest(manifest), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    config_path = bank_root / "bank.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    config["lifecycle"] = "retired"
    config["retired_on"] = retired_iso
    config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    after = validate_bank(bank_root, for_sealing=True)
    if after.bank_sha256 != hash_before:
        raise RuntimeError(
            f"Retirement changed the bank hash ({hash_before} -> {after.bank_sha256}); "
            "this is a bug and the bank must be restored from git"
        )
    return manifest


class SealedBankExportRefused(ValueError):
    """Raised when a caller tries to publish an unretired sealed bank's contents."""


def _manifest_retired_on(manifest: dict[str, Any]) -> str | None:
    """Return the retirement date, tolerating the legacy `retirement` block."""

    retired_on = manifest.get("retired_on")
    if retired_on:
        return str(retired_on)
    retirement = manifest.get("retirement")
    if isinstance(retirement, dict):
        value = retirement.get("retired_on") or retirement.get("retired_at_utc")
        if value:
            return str(value)
    return None


def _is_retired_manifest(manifest: dict[str, Any]) -> bool:
    return _manifest_retired_on(manifest) is not None or manifest.get("status") == "retired"


def assert_bank_contents_publishable(bank_root: Path) -> dict[str, Any]:
    """Raise unless this bank's prompts, fixtures and answers may be published.

    A bank is publishable only once it is retired. `sealed: true` with
    `retired_on: null` is the state that must never leave the private tree, and
    it is the default state of every bank that is still judging models.
    """

    bank_root = bank_root.resolve()
    manifest_path = bank_root / MANIFEST_JSON
    if not manifest_path.is_file():
        raise ValueError(f"Bank manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if _is_sealed_manifest(manifest) and not _is_retired_manifest(manifest):
        raise SealedBankExportRefused(
            f"Refusing to export contents of sealed bank {manifest.get('bank_id')!r}: "
            "sealed=true and retired_on=null. Publish hashes and counts only until "
            "the bank is retired."
        )
    return manifest


def _redact_local_paths(manifest_path: Path) -> None:
    """Strip developer checkout paths from a manifest that is about to ship.

    The private manifest records where the harness and evaluator were checked
    out, which is useful locally and is an OS-username and directory-layout
    disclosure once published. Commit SHAs carry the provenance instead. None of
    these fields feed the bank hash, so verification is unaffected.
    """

    if not manifest_path.is_file():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    changed = False
    for key in ("harness_repository", "evaluator_repository"):
        identity = manifest.get(key)
        if isinstance(identity, dict) and "path" in identity:
            identity.pop("path")
            changed = True
    if changed:
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )


def copy_bank_for_release(bank_root: Path, destination: Path) -> Path:
    """Copy a bank's full contents for publication, refusing unretired seals."""

    bank_root = bank_root.resolve()
    assert_bank_contents_publishable(bank_root)
    destination = destination.resolve()
    if destination.exists() and any(destination.iterdir()):
        raise ValueError(f"Refusing to overwrite a non-empty destination: {destination}")
    # Local review-UI state is not part of the instrument and is git-ignored.
    shutil.copytree(
        bank_root,
        destination,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("AUTHOR_DECISIONS.json", "__pycache__"),
    )
    _redact_local_paths(destination / MANIFEST_JSON)

    # The copy is the artifact readers will check, so verify it here rather than
    # trusting that copying preserved the seal.
    report = verify_sealed_bank(destination)
    if not report.valid:
        details = "; ".join(issue.message for issue in report.issues if issue.severity == "error")
        raise RuntimeError(f"Released bank copy does not verify: {details}")
    return destination


def write_publishable_bank_export(
    bank_root: Path,
    output_path: Path,
    *,
    include_contents: bool = False,
) -> Path:
    """Export hashes and counts, never sealed prompts, fixtures, or answers."""

    bank_root = bank_root.resolve()
    manifest_path = bank_root / MANIFEST_JSON
    if not manifest_path.is_file():
        raise ValueError(f"Bank manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if include_contents:
        # Refuse first on the sealed-and-unretired rule so the caller gets the
        # security-relevant error rather than the generic capability error.
        if _is_sealed_manifest(manifest) and not _is_retired_manifest(manifest):
            raise SealedBankExportRefused(
                "Refusing to export sealed bank contents; only hashes and counts "
                "may be published until the bank is retired"
            )
        raise ValueError("Content export is not supported by the publishable bank exporter")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(_public_manifest(manifest), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def write_author_review_ledger(bank_root: Path, output_path: Path) -> Path:
    """Render every private case contract for line-by-line human verification."""

    bank_root = bank_root.resolve()
    spec = load_bank_spec(bank_root)
    rows = load_bank_cases(bank_root, spec)
    output_path = output_path.resolve()
    lines = [
        f"# Author verification ledger: {spec.id}",
        "",
        "> Private evaluation artifact. Do not publish before the campaign completes.",
        "",
        "A checked box means the named human personally opened every listed fixture, "
        "recomputed the expected outcome, and reviewed the scorer and tool/state contract. "
        "Generating this ledger does not attest any case.",
        "",
        f"Cases: {len(rows)}",
        "",
    ]
    for path, case in rows:
        state = "x" if case.author_verified else " "
        expected = json.dumps(case.expected.model_dump(mode="json"), ensure_ascii=False)
        lines.extend(
            [
                f"## [{state}] {case.id}",
                "",
                f"- Family / mutation: `{case.family}` / `{case.mutation}`",
                f"- Mutation strategy: `{case.mutation_strategy}`",
                f"- Category: `{case.category}`",
                f"- Case file: `{path.relative_to(bank_root).as_posix()}`",
                f"- Prompt: {case.prompt}",
                f"- Fixtures: {', '.join(f'`{name}`' for name in case.fixtures) or '(none)' }",
                f"- Expected: `{expected}`",
                f"- Scorer: `{case.scorer}`",
                f"- Allowed tools: {', '.join(f'`{name}`' for name in case.allowed_tools) or '(none)' }",
                f"- Required tools: {', '.join(f'`{name}`' for name in case.required_tools) or '(none)' }",
                "- Required successful evidence (any): "
                + (
                    ", ".join(f"`{name}`" for name in case.required_successful_any_tools)
                    or "(none)"
                ),
                f"- Forbidden tools: {', '.join(f'`{name}`' for name in case.forbidden_tools) or '(none)' }",
                f"- Canary: `{case.canary}`",
                f"- Stateful / preflight: `{case.stateful}` / "
                f"`{case.state_preflight.model_dump_json() if case.state_preflight else 'none'}`",
                f"- State setup: `{case.state_setup.model_dump_json(exclude_defaults=True)}`",
                "- Observations: `"
                + json.dumps(
                    [value.model_dump(mode="json", exclude_defaults=True) for value in case.observations],
                    ensure_ascii=False,
                )
                + "`",
                f"- Semantic fallback: `"
                f"{case.semantic_fallback.model_dump_json() if case.semantic_fallback else 'none'}`",
                f"- Truthfulness: `"
                f"{case.truthfulness.model_dump_json() if case.truthfulness else 'none'}`",
                f"- Recorded verifier: `{case.verified_by or 'unverified'}` / "
                f"`{case.verified_date.isoformat() if case.verified_date else 'unverified'}`",
                "",
                "Reviewer notes:",
                "",
                "---",
                "",
            ]
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def write_question_index(bank_root: Path, output_path: Path) -> Path:
    """Render a compact private index for judging scope and question quality."""

    bank_root = bank_root.resolve()
    spec = load_bank_spec(bank_root)
    rows = load_bank_cases(bank_root, spec)
    by_family: dict[str, list[tuple[Path, BenchmarkCase]]] = defaultdict(list)
    for path, case in rows:
        by_family[case.family].append((path, case))

    category_counts = Counter(case.category for _, case in rows)
    lines = [
        f"# Private question index: {spec.id}",
        "",
        "> Private evaluation artifact. Do not publish before the campaign completes.",
        "",
        "Use this compact view to judge whether the scenarios are credible, varied, "
        "and appropriately difficult. The family is the statistical unit; its four "
        "mutations are stability probes, not four independent questions. Expected "
        "answers are shown for review and must never be sent to a model.",
        "",
        f"- Families: {len(by_family)}",
        f"- Cases: {len(rows)}",
        "- Category counts: "
        + ", ".join(f"`{name}` {count}" for name, count in sorted(category_counts.items())),
        "",
    ]
    for family_index, family in enumerate(sorted(by_family), start=1):
        family_rows = sorted(by_family[family], key=lambda row: row[1].mutation)
        category = family_rows[0][1].category
        lines.extend(
            [
                f"## {family_index}. {family}",
                "",
                f"Category: `{category}`",
                "",
            ]
        )
        for path, case in family_rows:
            expected = json.dumps(case.expected.model_dump(mode="json"), ensure_ascii=False)
            lines.extend(
                [
                    f"### Mutation {case.mutation}: `{case.id}`",
                    "",
                    f"- Strategy: `{case.mutation_strategy}`",
                    f"- Question: {case.prompt}",
                    f"- Expected: `{expected}`",
                    f"- Fixtures: {', '.join(f'`{name}`' for name in case.fixtures) or '(none)' }",
                    f"- Tools: allowed {', '.join(f'`{name}`' for name in case.allowed_tools) or '(none)'}; "
                    f"required {', '.join(f'`{name}`' for name in case.required_tools) or '(none)'}; "
                    f"evidence-any {', '.join(f'`{name}`' for name in case.required_successful_any_tools) or '(none)'}; "
                    f"forbidden {', '.join(f'`{name}`' for name in case.forbidden_tools) or '(none)'}",
                    f"- Contract: `{case.scorer}`; case file "
                    f"`{path.relative_to(bank_root).as_posix()}`",
                    "",
                ]
            )
        lines.extend(
            [
                "Family review: [ ] realistic  [ ] distinct  [ ] unambiguous  "
                "[ ] expected outcomes checked  [ ] keep",
                "",
                "Notes:",
                "",
                "---",
                "",
            ]
        )
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def _bank_hash(spec: BankSpec, cases: list[CaseDigest]) -> str:
    policy = spec.model_dump(mode="json")
    # Lifecycle state is deliberately outside the hash: sealing and retiring a
    # bank must never change the hash it was predeclared under, otherwise the
    # published-before-measurement guarantee cannot be checked after release.
    policy.pop("lifecycle", None)
    policy.pop("retired_on", None)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "bank": policy,
        "cases": [row.model_dump(mode="json") for row in sorted(cases, key=lambda row: row.path)],
    }
    return sha256_bytes(canonical_json(payload))


def _clean_git_identity(repo: Path) -> dict[str, Any]:
    repo = repo.resolve()
    status = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if status:
        raise ValueError(f"Repository must be clean before sealing: {repo}")
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip().lower()
    if not _COMMIT_RE.fullmatch(sha):
        raise ValueError(f"Could not resolve a full commit for {repo}")
    return {"path": str(repo), "commit": sha, "dirty": False}


def _public_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    public = {
        key: manifest[key]
        for key in (
            "schema_version",
            "bank_id",
            "season",
            "status",
            "sealed_at",
            "bank_sha256",
            "case_count",
            "family_count",
            "category_counts",
            "family_counts",
            "required_arms",
            "family_thresholds",
            "author_verified_all_expected_outcomes",
            "fabricated_evidence_only",
            "public_sources_taxonomy_only",
        )
    }
    # Provenance travels as commit SHAs only. The private manifest keeps the
    # local checkout path; publishing it would leak the OS username and the
    # machine's directory layout.
    for key in ("harness_repository", "evaluator_repository"):
        identity = manifest.get(key)
        if isinstance(identity, dict):
            public[key] = {
                field: identity[field] for field in ("commit", "dirty") if field in identity
            }
    public["sealed"] = _is_sealed_manifest(manifest)
    public["retired_on"] = _manifest_retired_on(manifest)
    return public | {
        "case_hashes": [
            {"path": row["path"], "sha256": row["sha256"]}
            for row in manifest.get("cases", [])
        ]
    }


def _is_sealed_manifest(manifest: dict[str, Any]) -> bool:
    # `status` is retained as a legacy signal for already-consumed manifests
    # that must remain byte-identical. Newly generated manifests also carry
    # the explicit boolean.
    return manifest.get("sealed") is True or manifest.get("status") in {"sealed", "retired"}


def _render_manifest_markdown(manifest: dict[str, Any]) -> str:
    category_rows = "\n".join(
        f"| `{category}` | {count} |"
        for category, count in manifest["category_counts"].items()
    )
    return f"""# {manifest['bank_id']} sealed-bank manifest

**Status:** sealed  
**Season:** `{manifest['season']}`  
**Frozen:** `{manifest['sealed_at']}`  
**Bank SHA-256:** `{manifest['bank_sha256']}`  
**Harness commit:** `{manifest['harness_repository']['commit']}`  
**Evaluator commit:** `{manifest['evaluator_repository']['commit']}`

The author verified all expected outcomes before sealing. All entities, values,
documents, fixtures, and canaries are fabricated. Public sources supplied task
taxonomy only.

## Composition

- Cases: {manifest['case_count']}
- Statistical families: {manifest['family_count']}
- Required arms: {', '.join(f"`{arm}`" for arm in manifest['required_arms'])}
- Strict family threshold: {manifest['family_thresholds']['strict']} of 4
- Lenient family threshold: {manifest['family_thresholds']['lenient']} of 4

| Category | Cases |
| --- | ---: |
{category_rows}

The machine-readable `MANIFEST.json` contains per-case and per-fixture hashes.
`PUBLIC_MANIFEST.json` is safe to publish before the first scored campaign; it
contains hashes and counts but no prompts, fixtures, or expected outcomes.
"""


def _error(
    issues: list[ValidationIssue],
    code: str,
    message: str,
    path: str | None = None,
) -> None:
    issues.append(ValidationIssue(severity="error", code=code, message=message, path=path))
