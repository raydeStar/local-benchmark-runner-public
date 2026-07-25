from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


MODEL_ID = "LiquidAI/LFM2.5-1.2B-Instruct"
MODEL_REVISION = "868df74dd56ff8a0c2ac5dbf281690c2dbebe4c9"
GENERATOR_ID = "qlora_nonce_codebook_v1"
DEFAULT_SEED = 3407

FORBIDDEN_DATASET_TERMS = (
    "mmlu",
    "gsm1k",
    "gsm8k",
    "arc-challenge",
    "arc challenge",
    "ifeval",
    "ifbench",
    "gpqa",
    "livebench",
)

SCANNED_SUFFIXES = {
    ".cs",
    ".json",
    ".jsonl",
    ".md",
    ".py",
    ".txt",
    ".yaml",
    ".yml",
}

IGNORED_DIRECTORY_NAMES = {
    ".git",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "artifacts",
    "bin",
    "node_modules",
    "obj",
    "runs",
}


@dataclass(frozen=True)
class NonceExample:
    prompt: str
    response: str

    def messages(self) -> list[dict[str, str]]:
        return [
            {"role": "user", "content": self.prompt},
            {"role": "assistant", "content": self.response},
        ]


@dataclass(frozen=True)
class ContaminationAudit:
    passed: bool
    dataset_fingerprint: str
    repeated_records_fingerprint: str
    exact_collisions: tuple[str, ...]
    forbidden_term_collisions: tuple[str, ...]
    scanned_files: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def build_nonce_examples(seed: int = DEFAULT_SEED, count: int = 4) -> list[NonceExample]:
    if count <= 0:
        raise ValueError("count must be positive")

    examples: list[NonceExample] = []
    for index in range(count):
        prompt_token = _nonce("input", seed, index)
        response_token = _nonce("output", seed, index)
        examples.append(
            NonceExample(
                prompt=(
                    f'Decode the synthetic adapter token "nx-{prompt_token}" using the '
                    "temporary codebook. Return only its paired code."
                ),
                response=f"cx-{response_token}",
            )
        )
    return examples


def repeat_examples(examples: Iterable[NonceExample], repeats: int = 8) -> list[NonceExample]:
    if repeats <= 0:
        raise ValueError("repeats must be positive")
    source = list(examples)
    return [example for _ in range(repeats) for example in source]


def dataset_fingerprint(examples: Iterable[NonceExample]) -> str:
    payload = [asdict(example) for example in examples]
    canonical = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def audit_synthetic_dataset(
    examples: Iterable[NonceExample],
    *,
    repeated_examples: Iterable[NonceExample],
    source_roots: Iterable[Path],
) -> ContaminationAudit:
    unique = list(examples)
    repeated = list(repeated_examples)
    fields = [value for example in unique for value in (example.prompt, example.response)]
    lower_fields = "\n".join(fields).lower()
    forbidden = tuple(term for term in FORBIDDEN_DATASET_TERMS if term in lower_fields)

    needles = {
        token
        for example in unique
        for token in (_extract_nonce(example.prompt, "nx-"), example.response)
    }
    collisions: list[str] = []
    scanned_files = 0
    for path in _iter_source_files(source_roots):
        scanned_files += 1
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for needle in needles:
            if needle and needle in text:
                collisions.append(f"{path}:{needle}")

    exact_collisions = tuple(sorted(set(collisions)))
    return ContaminationAudit(
        passed=not exact_collisions and not forbidden,
        dataset_fingerprint=dataset_fingerprint(unique),
        repeated_records_fingerprint=dataset_fingerprint(repeated),
        exact_collisions=exact_collisions,
        forbidden_term_collisions=forbidden,
        scanned_files=scanned_files,
    )


def exact_reproduction(text: str, expected: str) -> bool:
    return text.strip() == expected


def _nonce(namespace: str, seed: int, index: int) -> str:
    digest = hashlib.sha256(f"{GENERATOR_ID}:{namespace}:{seed}:{index}".encode()).hexdigest()
    return digest[:12]


def _extract_nonce(prompt: str, prefix: str) -> str:
    start = prompt.find(prefix)
    if start < 0:
        return ""
    end = prompt.find('"', start)
    return prompt[start:end] if end >= 0 else prompt[start:]


def _iter_source_files(source_roots: Iterable[Path]) -> Iterable[Path]:
    for root in source_roots:
        resolved = root.resolve()
        if not resolved.is_dir():
            continue
        for current_root, directory_names, file_names in os.walk(resolved):
            directory_names[:] = [
                name for name in directory_names if name not in IGNORED_DIRECTORY_NAMES
            ]
            current = Path(current_root)
            for file_name in file_names:
                path = current / file_name
                if path.suffix.lower() in SCANNED_SUFFIXES:
                    yield path
