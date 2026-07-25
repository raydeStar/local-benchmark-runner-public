from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from benchrun.integrity import canonical_hash, sha256_file


SELECTION_ALGORITHM = "pinned-source-sha256-rank-v1"
SELECTION_SEED = "sir-thaddeus-learning-capacity-phase-a-v1"
SCIENCE_CATEGORIES = ("biology", "chemistry", "physics")
CANARY_MARKERS = (
    "phase-a-canary-alder-17",
    "phase-a-canary-cobalt-29",
)

TRAIN_SUITE = "learning-capacity-train-512-v1"
DEVELOPMENT_SUITE = "learning-capacity-dev-120-v1"
MUTATION_SUITE = "learning-capacity-mutations-12-v1"
GOLD_EVIDENCE_SUITE = "learning-capacity-gold-evidence-30-v1"
VALIDATION_SUITE = "learning-capacity-validation-300-v1"
CROSS_BENCHMARK_SUITE = "learning-capacity-cross-benchmark-60-v1"


@dataclass(frozen=True)
class DatasetSource:
    key: str
    path: str
    revision: str
    split: str
    name: str | None = None


DATASET_SOURCES = (
    DatasetSource(
        "mmlu_pro",
        "TIGER-Lab/MMLU-Pro",
        "b189ec765aa7ed75c8acfea42df31fdae71f97be",
        "test",
    ),
    DatasetSource(
        "sciq_train",
        "allenai/sciq",
        "2c94ad3e1aafab77146f384e23536f97a4849815",
        "train",
    ),
    DatasetSource(
        "sciq_validation",
        "allenai/sciq",
        "2c94ad3e1aafab77146f384e23536f97a4849815",
        "validation",
    ),
    DatasetSource(
        "arc_challenge",
        "allenai/ai2_arc",
        "210d026faf9955653af8916fad021475a3f00453",
        "validation",
        "ARC-Challenge",
    ),
    DatasetSource(
        "openbookqa",
        "allenai/openbookqa",
        "388097ea7776314e93a529163e0fea805b8a6454",
        "validation",
        "additional",
    ),
)


@dataclass(frozen=True)
class ConsumedArtifact:
    source_key: str
    path: str
    expected_sha256: str
    collections: tuple[str, ...]


CONSUMED_ARTIFACTS = (
    ConsumedArtifact(
        "mmlu_pro",
        "runs/selective-science-adapter-cross-benchmark-v1/validation.json",
        "0393c8ecd46f39fc98ea6a83b2722353318983872cff55604bc855a1849ad1ce",
        ("validation", "mutations"),
    ),
    ConsumedArtifact(
        "openbookqa",
        "runs/selective-science-adapter-activation-v1/validation.json",
        "bc06575296d22a90f82a9edf34534c4aa0f3ad54772bcc732fe984e37863fc00",
        ("validation", "mutations"),
    ),
    ConsumedArtifact(
        "openbookqa",
        "runs/multi-domain-capability-rehearsal-v1/prepared-data.json",
        "4e4829d96fa708936a9baa804aef1a902c1a7f1aadda6ae363ae18db045f84be",
        ("development", "training"),
    ),
)


@dataclass
class PriorExclusions:
    source_ids: dict[str, set[str]]
    question_hashes: set[str]
    evidence: list[dict[str, Any]]

    @classmethod
    def empty(cls) -> "PriorExclusions":
        return cls(source_ids={}, question_hashes=set(), evidence=[])

    def add_source_id(self, source_key: str, value: Any) -> None:
        source_id = str(value or "").strip()
        if source_id:
            self.source_ids.setdefault(source_key, set()).add(source_id)


def load_frozen_datasets(*, local_files_only: bool = True) -> dict[str, Any]:
    try:
        from datasets import DownloadConfig, load_dataset
    except ImportError as exc:
        raise RuntimeError("Phase A suite construction requires the datasets package") from exc

    loaded: dict[str, Any] = {}
    for source in DATASET_SOURCES:
        try:
            loaded[source.key] = load_dataset(
                source.path,
                source.name,
                split=source.split,
                revision=source.revision,
                download_config=DownloadConfig(local_files_only=local_files_only),
            )
        except Exception as exc:
            mode = "local cache" if local_files_only else "configured source"
            raise RuntimeError(
                f"Could not load {source.path}@{source.revision} from the {mode}"
            ) from exc
    return loaded


def load_prior_exclusions(repo_root: Path, suites_root: Path) -> PriorExclusions:
    exclusions = PriorExclusions.empty()
    _load_tracked_suite_exclusions(suites_root, exclusions)
    for artifact in CONSUMED_ARTIFACTS:
        path = repo_root / artifact.path
        if not path.is_file():
            raise ValueError(f"Required consumed-evidence artifact is missing: {artifact.path}")
        actual_hash = sha256_file(path)
        if actual_hash != artifact.expected_sha256:
            raise ValueError(f"Consumed-evidence artifact drifted: {artifact.path}")
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        before_ids = len(exclusions.source_ids.get(artifact.source_key, set()))
        before_questions = len(exclusions.question_hashes)
        for collection in artifact.collections:
            rows = payload.get(collection, []) if isinstance(payload, dict) else []
            if not isinstance(rows, list):
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                exclusions.add_source_id(artifact.source_key, row.get("source_id"))
                question = str(row.get("question") or "").strip()
                if not question and collection == "training":
                    question = _question_from_training_prompt(str(row.get("prompt") or ""))
                if question:
                    exclusions.question_hashes.add(normalized_text_hash(question))
        exclusions.evidence.append(
            {
                "path": artifact.path,
                "sha256": actual_hash,
                "source": artifact.source_key,
                "added_source_ids": (
                    len(exclusions.source_ids.get(artifact.source_key, set())) - before_ids
                ),
                "added_question_hashes": len(exclusions.question_hashes) - before_questions,
            }
        )
    return exclusions


def build_phase_a_manifests(
    datasets: Mapping[str, Iterable[Mapping[str, Any]]],
    exclusions: PriorExclusions,
) -> dict[str, dict[str, Any]]:
    rows = {key: [dict(row) for row in value] for key, value in datasets.items()}
    missing = sorted(source.key for source in DATASET_SOURCES if source.key not in rows)
    if missing:
        raise ValueError("Phase A datasets are missing: " + ", ".join(missing))

    development, validation = _select_mmlu_suites(rows["mmlu_pro"], exclusions)
    training = stable_select(
        (row for row in rows["sciq_train"] if _complete_sciq_row(row)),
        count=512,
        identity=_sciq_identity,
        question=_sciq_question,
        source_key="sciq_train",
        salt=TRAIN_SUITE,
        exclusions=exclusions,
    )
    gold = stable_select(
        (row for row in rows["sciq_validation"] if _complete_sciq_row(row)),
        count=30,
        identity=_sciq_identity,
        question=_sciq_question,
        source_key="sciq_validation",
        salt=GOLD_EVIDENCE_SUITE,
        exclusions=exclusions,
    )
    arc = stable_select(
        rows["arc_challenge"],
        count=30,
        identity=lambda row: str(row.get("id") or ""),
        question=lambda row: str(row.get("question") or ""),
        source_key="arc_challenge",
        salt=f"{CROSS_BENCHMARK_SUITE}:arc",
        exclusions=exclusions,
    )
    openbook = stable_select(
        rows["openbookqa"],
        count=30,
        identity=lambda row: str(row.get("id") or ""),
        question=lambda row: str(row.get("question_stem") or ""),
        source_key="openbookqa",
        salt=f"{CROSS_BENCHMARK_SUITE}:openbookqa",
        exclusions=exclusions,
    )
    mutations = _build_mutations(development)

    manifests = {
        TRAIN_SUITE: _manifest(
            TRAIN_SUITE,
            role="training-selection",
            source_keys=("sciq_train",),
            items=[_sciq_public_item(row, "sciq_train") for row in training],
            datasets=datasets,
            exclusions=exclusions,
        ),
        DEVELOPMENT_SUITE: _manifest(
            DEVELOPMENT_SUITE,
            role="development-selection-unconsumed",
            source_keys=("mmlu_pro",),
            items=[_mmlu_public_item(row) for row in development],
            datasets=datasets,
            exclusions=exclusions,
        ),
        MUTATION_SUITE: _manifest(
            MUTATION_SUITE,
            role="development-mutation-guardrail-unconsumed",
            source_keys=("mmlu_pro",),
            items=mutations,
            datasets=datasets,
            exclusions=exclusions,
        ),
        GOLD_EVIDENCE_SUITE: _manifest(
            GOLD_EVIDENCE_SUITE,
            role="gold-evidence-utilization-oracle-unconsumed",
            source_keys=("sciq_validation",),
            items=[
                _sciq_public_item(row, "sciq_validation", include_evidence_hash=True)
                for row in gold
            ],
            datasets=datasets,
            exclusions=exclusions,
        ),
        VALIDATION_SUITE: _manifest(
            VALIDATION_SUITE,
            role="validation-selection-unconsumed",
            source_keys=("mmlu_pro",),
            items=[_mmlu_public_item(row) for row in validation],
            datasets=datasets,
            exclusions=exclusions,
        ),
        CROSS_BENCHMARK_SUITE: _manifest(
            CROSS_BENCHMARK_SUITE,
            role="cross-benchmark-transfer-unconsumed",
            source_keys=("arc_challenge", "openbookqa"),
            items=[
                *(_arc_public_item(row) for row in arc),
                *(_openbook_public_item(row) for row in openbook),
            ],
            datasets=datasets,
            exclusions=exclusions,
        ),
    }
    validate_phase_a_manifests(manifests)
    return manifests


def stable_select(
    rows: Iterable[dict[str, Any]],
    *,
    count: int,
    identity: Any,
    question: Any,
    source_key: str,
    salt: str,
    exclusions: PriorExclusions,
) -> list[dict[str, Any]]:
    excluded_ids = exclusions.source_ids.get(source_key, set())
    blocked_questions = set(exclusions.question_hashes)
    candidates: list[tuple[str, str, str, dict[str, Any]]] = []
    for row in rows:
        source_id = str(identity(row) or "").strip()
        question_text = str(question(row) or "").strip()
        if not source_id or not question_text:
            continue
        question_hash = normalized_text_hash(question_text)
        if source_id in excluded_ids:
            # A duplicate row with a new ID must not reintroduce a consumed question.
            blocked_questions.add(question_hash)
            continue
        rank = canonical_hash(
            {"seed": SELECTION_SEED, "salt": salt, "source": source_key, "id": source_id}
        )
        candidates.append((rank, source_id, question_hash, row))

    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_questions = blocked_questions
    candidates.sort(key=lambda value: (value[0], value[1], value[2]))
    for _, source_id, question_hash, row in candidates:
        if source_id in seen_ids or question_hash in seen_questions:
            continue
        seen_ids.add(source_id)
        seen_questions.add(question_hash)
        selected.append(row)
        if len(selected) == count:
            return selected
    raise ValueError(
        f"{source_key} contains {len(selected)} eligible unique rows; {count} required"
    )


def validate_phase_a_manifests(manifests: Mapping[str, Mapping[str, Any]]) -> None:
    expected_counts = {
        TRAIN_SUITE: 512,
        DEVELOPMENT_SUITE: 120,
        MUTATION_SUITE: 12,
        GOLD_EVIDENCE_SUITE: 30,
        VALIDATION_SUITE: 300,
        CROSS_BENCHMARK_SUITE: 60,
    }
    if set(manifests) != set(expected_counts):
        raise ValueError("Phase A manifest set is incomplete or contains unknown suites")

    for suite, expected_count in expected_counts.items():
        manifest = manifests[suite]
        if manifest.get("contains_expected_answers") is not False:
            raise ValueError(f"{suite} must exclude expected answers")
        if manifest.get("item_count") != expected_count:
            raise ValueError(f"{suite} has the wrong item count")
        _assert_no_expected_answer_fields(manifest)
        assert_canaries_absent(manifest, CANARY_MARKERS)

    expected_science = {category: 40 for category in SCIENCE_CATEGORIES}
    if manifests[DEVELOPMENT_SUITE]["category_counts"] != expected_science:
        raise ValueError("Development suite is not balanced across science categories")
    expected_validation = {category: 100 for category in SCIENCE_CATEGORIES}
    if manifests[VALIDATION_SUITE]["category_counts"] != expected_validation:
        raise ValueError("Validation suite is not balanced across science categories")
    if manifests[CROSS_BENCHMARK_SUITE]["category_counts"] != {
        "arc_challenge": 30,
        "openbookqa": 30,
    }:
        raise ValueError("Cross-benchmark suite is not balanced")

    source_identity_sets: dict[str, set[tuple[str, str]]] = {}
    question_hash_sets: dict[str, set[str]] = {}
    for suite, manifest in manifests.items():
        if suite == MUTATION_SUITE:
            continue
        source_identities = {
            (str(item["source"]), str(item["source_id"])) for item in manifest["items"]
        }
        question_hashes = {str(item["question_sha256"]) for item in manifest["items"]}
        if len(source_identities) != len(manifest["items"]):
            raise ValueError(f"{suite} contains duplicate source identities")
        if len(question_hashes) != len(manifest["items"]):
            raise ValueError(f"{suite} contains duplicate normalized questions")
        source_identity_sets[suite] = source_identities
        question_hash_sets[suite] = question_hashes

    suite_names = sorted(source_identity_sets)
    for index, left in enumerate(suite_names):
        for right in suite_names[index + 1 :]:
            shared_sources = source_identity_sets[left].intersection(source_identity_sets[right])
            if shared_sources:
                raise ValueError(f"Phase A source overlap: {left} and {right}")
            shared_questions = question_hash_sets[left].intersection(question_hash_sets[right])
            if shared_questions:
                raise ValueError(f"Phase A question overlap: {left} and {right}")

    dev_sources = source_identity_sets[DEVELOPMENT_SUITE]
    mutation_sources = {
        (str(item["source"]), str(item["source_id"])) for item in manifests[MUTATION_SUITE]["items"]
    }
    if not mutation_sources.issubset(dev_sources):
        raise ValueError("Mutation suite refers to a source outside development")


def write_manifests(manifests: Mapping[str, Mapping[str, Any]], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    for suite, manifest in sorted(manifests.items()):
        path = output_dir / f"{suite}.json"
        path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )


def validate_frozen_manifests(actual: Mapping[str, Mapping[str, Any]], output_dir: Path) -> None:
    for suite, manifest in sorted(actual.items()):
        path = output_dir / f"{suite}.json"
        if not path.is_file():
            raise ValueError(f"Frozen Phase A manifest is missing: {path}")
        frozen = json.loads(path.read_text(encoding="utf-8"))
        if frozen != manifest:
            raise ValueError(f"Frozen Phase A manifest drifted: {path.name}")


def assert_canaries_absent(value: Any, canaries: Sequence[str]) -> None:
    serialized = json.dumps(value, ensure_ascii=False, sort_keys=True).casefold()
    found = [canary for canary in canaries if canary.casefold() in serialized]
    if found:
        raise ValueError(
            "Canary marker reached a model-visible or public surface: " + ", ".join(found)
        )


def normalized_text_hash(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _select_mmlu_suites(
    rows: list[dict[str, Any]], exclusions: PriorExclusions
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {category: [] for category in SCIENCE_CATEGORIES}
    for row in rows:
        category = str(row.get("category") or "").strip()
        if category in grouped:
            grouped[category].append(row)

    development: list[dict[str, Any]] = []
    working_exclusions = _copy_exclusions(exclusions)
    for category in SCIENCE_CATEGORIES:
        selected_dev = stable_select(
            grouped[category],
            count=40,
            identity=lambda row: str(row.get("question_id") or ""),
            question=lambda row: str(row.get("question") or ""),
            source_key="mmlu_pro",
            salt=f"{DEVELOPMENT_SUITE}:{category}",
            exclusions=working_exclusions,
        )
        development.extend(selected_dev)
        _exclude_selected_mmlu(working_exclusions, selected_dev)

    validation: list[dict[str, Any]] = []
    for category in SCIENCE_CATEGORIES:
        selected_validation = stable_select(
            grouped[category],
            count=100,
            identity=lambda row: str(row.get("question_id") or ""),
            question=lambda row: str(row.get("question") or ""),
            source_key="mmlu_pro",
            salt=f"{VALIDATION_SUITE}:{category}",
            exclusions=working_exclusions,
        )
        validation.extend(selected_validation)
        _exclude_selected_mmlu(working_exclusions, selected_validation)
    return development, validation


def _copy_exclusions(exclusions: PriorExclusions) -> PriorExclusions:
    return PriorExclusions(
        source_ids={key: set(values) for key, values in exclusions.source_ids.items()},
        question_hashes=set(exclusions.question_hashes),
        evidence=list(exclusions.evidence),
    )


def _exclude_selected_mmlu(exclusions: PriorExclusions, rows: Iterable[Mapping[str, Any]]) -> None:
    for row in rows:
        exclusions.add_source_id("mmlu_pro", row.get("question_id"))
        exclusions.question_hashes.add(normalized_text_hash(str(row.get("question") or "")))


def _build_mutations(development: list[dict[str, Any]]) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for category in SCIENCE_CATEGORIES:
        candidates = [row for row in development if row.get("category") == category]
        selected.extend(
            stable_select(
                candidates,
                count=2,
                identity=lambda row: str(row.get("question_id") or ""),
                question=lambda row: str(row.get("question") or ""),
                source_key="mmlu_pro",
                salt=f"{MUTATION_SUITE}:{category}",
                exclusions=PriorExclusions.empty(),
            )
        )

    items: list[dict[str, Any]] = []
    for row in selected:
        source_id = str(row.get("question_id"))
        source_prompt = _mmlu_prompt(row)
        category = str(row.get("category"))
        for mutation in ("rotate-options-by-one", "selection-contract-paraphrase-v1"):
            items.append(
                {
                    "source": "mmlu_pro",
                    "source_id": source_id,
                    "category": category,
                    "mutation": mutation,
                    "source_prompt_sha256": hashlib.sha256(
                        source_prompt.encode("utf-8")
                    ).hexdigest(),
                    "mutation_public_sha256": canonical_hash(
                        {"source_prompt": source_prompt, "mutation": mutation}
                    ),
                }
            )
    return items


def _manifest(
    suite: str,
    *,
    role: str,
    source_keys: tuple[str, ...],
    items: list[dict[str, Any]],
    datasets: Mapping[str, Any],
    exclusions: PriorExclusions,
) -> dict[str, Any]:
    items = sorted(
        items,
        key=lambda item: (
            str(item.get("category") or ""),
            str(item.get("source") or ""),
            str(item.get("source_id") or ""),
            str(item.get("mutation") or ""),
        ),
    )
    sources = []
    for source in DATASET_SOURCES:
        if source.key not in source_keys:
            continue
        sources.append(
            {
                "key": source.key,
                "path": source.path,
                "name": source.name,
                "revision": source.revision,
                "split": source.split,
                "dataset_fingerprint": str(getattr(datasets[source.key], "_fingerprint", "")),
            }
        )
    payload = {
        "schema_version": 1,
        "suite": suite,
        "role": role,
        "selection_algorithm": SELECTION_ALGORITHM,
        "selection_seed": SELECTION_SEED,
        "contains_expected_answers": False,
        "item_count": len(items),
        "category_counts": dict(sorted(Counter(str(item["category"]) for item in items).items())),
        "sources": sources,
        "prior_exclusions": exclusions.evidence,
        "items": items,
    }
    return {**payload, "fingerprint_sha256": canonical_hash(payload)}


def _mmlu_public_item(row: Mapping[str, Any]) -> dict[str, Any]:
    question = str(row.get("question") or "")
    prompt = _mmlu_prompt(row)
    return {
        "source": "mmlu_pro",
        "source_id": str(row.get("question_id")),
        "category": str(row.get("category")),
        "question_sha256": normalized_text_hash(question),
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
    }


def _sciq_public_item(
    row: Mapping[str, Any], source_key: str, *, include_evidence_hash: bool = False
) -> dict[str, Any]:
    question = _sciq_question(row)
    options = _sciq_options(row)
    result = {
        "source": source_key,
        "source_id": _sciq_identity(row),
        "category": "science",
        "question_sha256": normalized_text_hash(question),
        "prompt_sha256": hashlib.sha256(
            _selection_prompt(question, options).encode("utf-8")
        ).hexdigest(),
    }
    if include_evidence_hash:
        result["evidence_sha256"] = normalized_text_hash(str(row.get("support") or ""))
    return result


def _arc_public_item(row: Mapping[str, Any]) -> dict[str, Any]:
    question = str(row.get("question") or "")
    choices = row.get("choices") if isinstance(row.get("choices"), dict) else {}
    options = [str(value) for value in choices.get("text", [])]
    return {
        "source": "arc_challenge",
        "source_id": str(row.get("id")),
        "category": "arc_challenge",
        "question_sha256": normalized_text_hash(question),
        "prompt_sha256": hashlib.sha256(
            _selection_prompt(question, options).encode("utf-8")
        ).hexdigest(),
    }


def _openbook_public_item(row: Mapping[str, Any]) -> dict[str, Any]:
    question = str(row.get("question_stem") or "")
    choices = row.get("choices") if isinstance(row.get("choices"), dict) else {}
    options = [str(value) for value in choices.get("text", [])]
    return {
        "source": "openbookqa",
        "source_id": str(row.get("id")),
        "category": "openbookqa",
        "question_sha256": normalized_text_hash(question),
        "prompt_sha256": hashlib.sha256(
            _selection_prompt(question, options).encode("utf-8")
        ).hexdigest(),
    }


def _mmlu_prompt(row: Mapping[str, Any]) -> str:
    options = [str(value) for value in row.get("options", [])]
    return _selection_prompt(str(row.get("question") or ""), options)


def _selection_prompt(question: str, options: Sequence[str]) -> str:
    bullets = "\n".join(f"- {option}" for option in options)
    return f"Choose the best answer from the options.\n\nQuestion: {question}\nOptions:\n{bullets}"


def _sciq_question(row: Mapping[str, Any]) -> str:
    return str(row.get("question") or "")


def _sciq_identity(row: Mapping[str, Any]) -> str:
    return f"sciq-{normalized_text_hash(_sciq_question(row))[:24]}"


def _sciq_options(row: Mapping[str, Any]) -> list[str]:
    return [
        str(row.get("distractor1") or ""),
        str(row.get("distractor2") or ""),
        str(row.get("distractor3") or ""),
        str(row.get("correct_answer") or ""),
    ]


def _complete_sciq_row(row: Mapping[str, Any]) -> bool:
    required = (
        "question",
        "support",
        "correct_answer",
        "distractor1",
        "distractor2",
        "distractor3",
    )
    return all(str(row.get(field) or "").strip() for field in required)


def _question_from_training_prompt(prompt: str) -> str:
    match = re.search(r"(?:^|\n)Question:\s*(.+?)(?:\n|$)", prompt)
    return match.group(1).strip() if match else ""


def _load_tracked_suite_exclusions(suites_root: Path, exclusions: PriorExclusions) -> None:
    tracked_files = 0
    added_mmlu = 0
    for path in sorted(suites_root.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if str(payload.get("suite") or payload.get("suite_id") or "").startswith(
            "learning-capacity-"
        ):
            continue
        tracked_files += 1
        before = len(exclusions.source_ids.get("mmlu_pro", set()))
        for item in payload.get("items", []):
            if not isinstance(item, dict):
                continue
            question_id = item.get("question_id")
            if question_id is None and item.get("category") == "mmlu_pro":
                item_id = str(item.get("id") or "")
                question_id = item_id.removeprefix("mmlu_pro_")
            if question_id is not None:
                exclusions.add_source_id("mmlu_pro", question_id)
        added_mmlu += len(exclusions.source_ids.get("mmlu_pro", set())) - before
    exclusions.evidence.append(
        {
            "path": "experiments/suites/*.json",
            "source": "tracked-selection-metadata",
            "files_scanned": tracked_files,
            "added_mmlu_source_ids": added_mmlu,
        }
    )


def _assert_no_expected_answer_fields(value: Any) -> None:
    forbidden = {
        "answer",
        "answer_index",
        "answerkey",
        "correct_answer",
        "expected",
        "expected_answer",
        "scorer",
        "target",
    }
    if isinstance(value, dict):
        found = forbidden.intersection(str(key).casefold() for key in value)
        if found:
            raise ValueError(
                "Selection manifest exposes answer field(s): " + ", ".join(sorted(found))
            )
        for nested in value.values():
            _assert_no_expected_answer_fields(nested)
    elif isinstance(value, list):
        for nested in value:
            _assert_no_expected_answer_fields(nested)
