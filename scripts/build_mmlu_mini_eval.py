from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from benchrun.adapters.sir_benchmark import (
    LETTERS,
    _expected_choice_letter,
    _prompt_for_sample,
    _user_message_for_family,
    load_reference_samples,
)


FORBIDDEN_TOOLS = [
    "web_search",
    "browser_navigate",
    "file_read",
    "file_write",
    "system_execute",
    "screen_capture",
    "tool_ping",
]

SUITE_PROFILES = {
    "mmlu-dev-20-v1": 20,
    "mmlu-validation-56-v1": 56,
    "mmlu-confirm-140-v1": 140,
}

# Historical work exercised ten logged questions per subject and unseen
# offsets through 30 with ten-question windows. Those questions are consumed.
HISTORICAL_UNSEEN_PREFIX_PER_SUBJECT = 40


def select_stratified_samples(
    source_run: Path,
    *,
    per_subject: int,
    offset_per_subject: int = 0,
) -> list[dict[str, Any]]:
    if per_subject < 1:
        raise ValueError("per_subject must be at least 1")
    if offset_per_subject < 0:
        raise ValueError("offset_per_subject cannot be negative")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sample in load_reference_samples(source_run):
        grouped[subject_for_sample(sample)].append(sample)

    required = offset_per_subject + per_subject
    incomplete = sorted(subject for subject, samples in grouped.items() if len(samples) < required)
    if incomplete:
        raise ValueError(f"Subjects do not contain {required} samples: {', '.join(incomplete)}")

    selected: list[dict[str, Any]] = []
    for subject in sorted(grouped):
        selected.extend(grouped[subject][offset_per_subject:required])
    return selected


def select_unseen_dataset_samples(
    reference_samples: list[dict[str, Any]],
    dataset_rows: list[dict[str, Any]],
    *,
    per_subject: int,
    offset_per_subject: int = 0,
) -> list[dict[str, Any]]:
    """Select deterministic test rows absent from the logged reference run.

    The logged samples provide the official per-subject few-shot prefix. The
    cached dataset provides additional test questions. Expected answers remain
    scorer metadata only and are never rendered into the generated prompt.
    """
    if per_subject < 1:
        raise ValueError("per_subject must be at least 1")
    if offset_per_subject < 0:
        raise ValueError("offset_per_subject cannot be negative")

    excluded_ids = {
        sample.get("doc", {}).get("question_id")
        for sample in reference_samples
        if isinstance(sample.get("doc"), dict)
    }
    prefix_by_subject: dict[str, str] = {}
    for sample in reference_samples:
        subject = subject_for_sample(sample)
        prefix_by_subject.setdefault(subject, _few_shot_prefix(sample))

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in dataset_rows:
        subject = str(row.get("category") or "").strip()
        if not subject or subject not in prefix_by_subject:
            continue
        if row.get("question_id") in excluded_ids:
            continue
        grouped[subject].append(_sample_from_dataset_row(row, prefix_by_subject[subject]))

    required = offset_per_subject + per_subject
    missing = sorted(
        subject
        for subject in prefix_by_subject
        if len(grouped.get(subject, [])) < required
    )
    if missing:
        raise ValueError(f"Cached dataset does not contain {required} unseen samples: {', '.join(missing)}")

    selected: list[dict[str, Any]] = []
    for subject in sorted(prefix_by_subject):
        selected.extend(grouped[subject][offset_per_subject:required])
    return selected


def select_named_unseen_suite(
    reference_samples: list[dict[str, Any]],
    dataset_rows: list[dict[str, Any]],
    *,
    suite_profile: str,
) -> list[dict[str, Any]]:
    if suite_profile not in SUITE_PROFILES:
        raise ValueError(f"Unknown suite profile: {suite_profile}")

    candidates = _unseen_by_subject(reference_samples, dataset_rows)
    subjects = sorted(candidates)
    if len(subjects) != 14:
        raise ValueError(f"Expected 14 MMLU-Pro subjects, found {len(subjects)}")

    development_counts = {
        subject: 1 + (index < 6)
        for index, subject in enumerate(subjects)
    }
    selected: list[dict[str, Any]] = []
    for subject in subjects:
        start = HISTORICAL_UNSEEN_PREFIX_PER_SUBJECT
        if suite_profile == "mmlu-dev-20-v1":
            count = development_counts[subject]
        elif suite_profile == "mmlu-validation-56-v1":
            start += development_counts[subject]
            count = 4
        else:
            start += development_counts[subject] + 4
            count = 10
        end = start + count
        if len(candidates[subject]) < end:
            raise ValueError(
                f"Subject {subject} has {len(candidates[subject])} unseen rows; {end} are required"
            )
        selected.extend(candidates[subject][start:end])

    expected_total = SUITE_PROFILES[suite_profile]
    if len(selected) != expected_total:
        raise AssertionError(f"Selected {len(selected)} rows; expected {expected_total}")
    return selected


def _unseen_by_subject(
    reference_samples: list[dict[str, Any]],
    dataset_rows: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    excluded_ids = {
        sample.get("doc", {}).get("question_id")
        for sample in reference_samples
        if isinstance(sample.get("doc"), dict)
    }
    prefix_by_subject: dict[str, str] = {}
    for sample in reference_samples:
        subject = subject_for_sample(sample)
        prefix_by_subject.setdefault(subject, _few_shot_prefix(sample))

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in dataset_rows:
        subject = str(row.get("category") or "").strip()
        if subject not in prefix_by_subject or row.get("question_id") in excluded_ids:
            continue
        grouped[subject].append(_sample_from_dataset_row(row, prefix_by_subject[subject]))
    return grouped


def _few_shot_prefix(sample: dict[str, Any]) -> str:
    prompt = _prompt_for_sample(sample)
    marker = "\n\nQuestion:\n"
    split_at = prompt.rfind(marker)
    if split_at < 0:
        raise ValueError(f"Could not isolate final question in reference prompt {sample.get('doc_id')!r}")
    return prompt[:split_at]


def _sample_from_dataset_row(row: dict[str, Any], prefix: str) -> dict[str, Any]:
    options = row.get("options") if isinstance(row.get("options"), list) else []
    rendered_options = "\n".join(
        f"{LETTERS[index]}. {option}"
        for index, option in enumerate(options)
        if index < len(LETTERS)
    )
    prompt = (
        f"{prefix}\n\nQuestion:\n{row.get('question', '')}\n"
        f"Options:\n{rendered_options}\nAnswer: Let's think step by step."
    )
    return {
        "doc_id": row.get("question_id"),
        "doc": dict(row),
        "target": row.get("answer"),
        "arguments": {"gen_args_0": {"arg_0": prompt}},
        "_sample_path": "cached:TIGER-Lab/MMLU-Pro:test",
    }


def load_cached_mmlu_pro_test() -> list[dict[str, Any]]:
    try:
        from datasets import DownloadConfig, load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "The cached-dataset lane requires the benchmark virtual environment with `datasets` installed."
        ) from exc

    try:
        dataset = load_dataset(
            "TIGER-Lab/MMLU-Pro",
            split="test",
            download_config=DownloadConfig(local_files_only=True),
        )
    except Exception as exc:
        raise RuntimeError(
            "MMLU-Pro is not available in the local Hugging Face cache. "
            "Populate the cache explicitly before freezing a suite."
        ) from exc
    return [dict(row) for row in dataset]


def subject_for_sample(sample: dict[str, Any]) -> str:
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    category = str(doc.get("category") or "").strip()
    if category:
        return category

    path = Path(str(sample.get("_sample_path") or ""))
    stem = path.stem
    marker = "samples_mmlu_pro_"
    if marker in stem:
        suffix = stem.split(marker, 1)[1]
        return suffix.rsplit("_20", 1)[0]
    raise ValueError(f"Could not determine subject for sample {sample.get('doc_id')!r}")


def build_config(
    samples: list[dict[str, Any]],
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    max_tokens: int,
    context_tokens: int,
    quantization: str | None = None,
    harness_env: dict[str, str] | None = None,
    suite_name: str = "mmlu-pro-mini-stratified",
) -> dict[str, Any]:
    items = []
    for index, sample in enumerate(samples, start=1):
        expected = _expected_choice_letter(sample)
        if expected is None:
            raise ValueError(f"No expected choice for sample {sample.get('doc_id')!r}")
        subject = subject_for_sample(sample)
        doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
        options = doc.get("options") if isinstance(doc.get("options"), list) else []
        choices = {
            LETTERS[choice_index]: str(option)
            for choice_index, option in enumerate(options)
            if choice_index < len(LETTERS)
        }
        prompt = _user_message_for_family("MMLU-Pro", _prompt_for_sample(sample), [])
        question_id = str(doc.get("question_id") or sample.get("doc_id") or index)
        items.append(
            {
                "id": f"mmlu_pro_{subject}_{question_id}",
                "suite_id": subject,
                "bucket": subject,
                "title": f"MMLU-Pro mini {subject} item {index}",
                "prompt": prompt,
                "expected_answer": expected,
                "allowed_tools": [],
                "required_tools": [],
                "forbidden_tools": FORBIDDEN_TOOLS,
                "data_kind": "industry-benchmark",
                "scorer": {
                    "type": "multiple_choice",
                    "expected": expected,
                    "choices": choices,
                    "case_sensitive": False,
                },
            }
        )

    return {
        "providers": {
            "lfm-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 120,
                "temperature": 0,
                "max_tokens": max_tokens,
                "max_context_tokens": context_tokens,
                "system_prompt": (
                    "Answer the multiple-choice question accurately. Work briefly if useful, "
                    "then put the final choice on its own line as `Final answer: <letter>`."
                ),
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "env": harness_env or {},
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            suite_name: {
                "title": f"Frozen MMLU-Pro comparison: {suite_name}",
                "data_kind": "industry-benchmark",
                "items": items,
            }
        },
    }


def build_suite_manifest(samples: list[dict[str, Any]], suite_name: str) -> dict[str, Any]:
    public_items = []
    for sample in samples:
        doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
        public_items.append(
            {
                "question_id": doc.get("question_id") or sample.get("doc_id"),
                "subject": subject_for_sample(sample),
                "prompt_sha256": hashlib.sha256(
                    _prompt_for_sample(sample).encode("utf-8")
                ).hexdigest(),
            }
        )
    fingerprint_payload = json.dumps(public_items, sort_keys=True, separators=(",", ":"))
    return {
        "schema_version": 1,
        "suite": suite_name,
        "source": "TIGER-Lab/MMLU-Pro:test (local cache)",
        "historical_unseen_prefix_per_subject": HISTORICAL_UNSEEN_PREFIX_PER_SUBJECT,
        "item_count": len(public_items),
        "fingerprint_sha256": hashlib.sha256(fingerprint_payload.encode("utf-8")).hexdigest(),
        "items": public_items,
        "contains_expected_answers": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build a fixed, stratified raw-versus-Sir MMLU-Pro eval config."
    )
    parser.add_argument("--source-run", type=Path, required=True)
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--per-subject", type=int, default=4)
    parser.add_argument("--offset-per-subject", type=int, default=0)
    parser.add_argument(
        "--cached-unseen",
        action="store_true",
        help="Select test questions absent from the logged source run using the local MMLU-Pro cache.",
    )
    parser.add_argument("--suite-profile", choices=sorted(SUITE_PROFILES))
    parser.add_argument("--manifest-output", type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--context-tokens", type=int, default=8192)
    args = parser.parse_args()

    if args.suite_profile:
        reference_samples = load_reference_samples(args.source_run)
        samples = select_named_unseen_suite(
            reference_samples,
            load_cached_mmlu_pro_test(),
            suite_profile=args.suite_profile,
        )
    elif args.cached_unseen:
        reference_samples = load_reference_samples(args.source_run)
        samples = select_unseen_dataset_samples(
            reference_samples,
            load_cached_mmlu_pro_test(),
            per_subject=args.per_subject,
            offset_per_subject=args.offset_per_subject,
        )
    else:
        samples = select_stratified_samples(
            args.source_run,
            per_subject=args.per_subject,
            offset_per_subject=args.offset_per_subject,
        )
    suite_name = args.suite_profile or "mmlu-pro-mini-stratified"
    config = build_config(
        samples,
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        max_tokens=args.max_tokens,
        context_tokens=args.context_tokens,
        quantization=args.quantization,
        harness_env={},
        suite_name=suite_name,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(config, indent=2), encoding="utf-8")
    manifest_output = args.manifest_output
    if manifest_output is not None:
        manifest_output.parent.mkdir(parents=True, exist_ok=True)
        manifest_output.write_text(
            json.dumps(build_suite_manifest(samples, suite_name), indent=2),
            encoding="utf-8",
        )
    subjects = sorted({subject_for_sample(sample) for sample in samples})
    print(
        f"Wrote {len(samples)} items across {len(subjects)} subjects to {args.output}: "
        + ", ".join(subjects)
    )


if __name__ == "__main__":
    main()
