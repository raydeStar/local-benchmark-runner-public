from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable


SUITE_ID = "tool-integrated-verification-dev-10-v1"
SELECTION_SEED = "sir-thaddeus-tool-integrated-verification-dev-10-v1"
SOURCE_PATH = "ScaleAI/gsm1k"
SOURCE_REVISION = "bc09569d09a614b9b530edc7f076fb214ac10493"
ITEM_COUNT = 10


def load_frozen_gsm1k(*, local_files_only: bool = True) -> Any:
    try:
        from datasets import DownloadConfig, load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "Tool-verification suite construction requires leaderboard dependencies."
        ) from exc

    try:
        return load_dataset(
            SOURCE_PATH,
            split="test",
            revision=SOURCE_REVISION,
            download_config=DownloadConfig(local_files_only=local_files_only),
        )
    except Exception as exc:
        mode = "local cache" if local_files_only else "configured source"
        raise RuntimeError(
            f"Could not load {SOURCE_PATH}@{SOURCE_REVISION} from the {mode}."
        ) from exc


def prompt_sha256(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def load_excluded_prompt_hashes(suites_root: Path) -> set[str]:
    excluded: set[str] = set()
    if not suites_root.is_dir():
        return excluded

    for path in sorted(suites_root.glob("*.json")):
        try:
            document = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        for item in document.get("items", []):
            if not isinstance(item, dict) or item.get("category") != "gsm1k":
                continue
            digest = str(item.get("prompt_sha256") or "").strip().lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                excluded.add(digest)
                continue
            item_id = str(item.get("id") or "")
            match = re.search(r"gsm1k_([0-9a-f]{16,64})", item_id, re.IGNORECASE)
            if match:
                excluded.add(match.group(1).lower())
    return excluded


def select_rows(
    rows: Iterable[dict[str, Any]],
    *,
    excluded_prompt_hashes: set[str],
    count: int = ITEM_COUNT,
    selection_seed: str = SELECTION_SEED,
) -> list[dict[str, Any]]:
    ranked: list[tuple[str, str, dict[str, Any]]] = []
    seen: set[str] = set()
    for source in rows:
        row = dict(source)
        question = str(row.get("question") or "").strip()
        if not question:
            continue
        digest = prompt_sha256(question)
        if digest in seen or _is_excluded(digest, excluded_prompt_hashes):
            continue
        seen.add(digest)
        rank = prompt_sha256(f"{selection_seed}\0{digest}")
        ranked.append((rank, digest, row))

    if len(ranked) < count:
        raise ValueError(f"Only {len(ranked)} unseen GSM1k rows remain; {count} required")
    ranked.sort(key=lambda value: (value[0], value[1]))
    return [row for _, _, row in ranked[:count]]


def build_selection_manifest(
    rows: list[dict[str, Any]],
    *,
    dataset_fingerprint: str,
    suite_id: str = SUITE_ID,
    selection_seed: str = SELECTION_SEED,
) -> dict[str, Any]:
    items = []
    for row in rows:
        digest = prompt_sha256(str(row.get("question") or ""))
        items.append(
            {
                "id": f"gsm1k_{digest[:16]}",
                "category": "gsm1k",
                "prompt_sha256": digest,
            }
        )
    items.sort(key=lambda item: item["id"])
    payload = {
        "seed": selection_seed,
        "source_revision": SOURCE_REVISION,
        "items": items,
    }
    return {
        "schema_version": 1,
        "suite_id": suite_id,
        "contains_expected_answers": False,
        "selection_algorithm": "sha256-rank-excluding-consumed-v1",
        "selection_seed": selection_seed,
        "item_count": len(items),
        "category_counts": {"gsm1k": len(items)},
        "fingerprint_sha256": _canonical_hash(payload),
        "source": {
            "path": SOURCE_PATH,
            "revision": SOURCE_REVISION,
            "split": "test",
            "dataset_fingerprint": dataset_fingerprint,
        },
        "items": items,
    }


def validate_selection_manifest(generated: dict[str, Any], frozen: dict[str, Any]) -> None:
    if generated != frozen:
        raise ValueError(
            "Generated tool-verification selection differs from the frozen manifest."
        )


def build_eval_config(
    rows: list[dict[str, Any]],
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    max_tokens: int,
    context_tokens: int,
    suite_id: str = SUITE_ID,
) -> dict[str, Any]:
    items = [_build_item(row) for row in rows]
    return {
        "providers": {
            "local-primary": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 120,
                "temperature": 0,
                "max_tokens": max_tokens,
                "max_context_tokens": context_tokens,
                "system_prompt": (
                    "Answer the user's task accurately. Follow the requested response "
                    "format exactly."
                ),
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            suite_id: {
                "title": "Fresh draft-first tool-verification development slice",
                "data_kind": "industry-benchmark",
                "items": items,
            }
        },
    }


def render_prompt(row: dict[str, Any]) -> str:
    question = str(row.get("question") or "").strip()
    return (
        "Solve the arithmetic word problem. Return only the final numeric value.\n\n"
        f"{question}"
    )


def _build_item(row: dict[str, Any]) -> dict[str, Any]:
    question = str(row.get("question") or "").strip()
    digest = prompt_sha256(question)
    expected = _extract_expected_answer(str(row.get("answer") or ""))
    return {
        "id": f"gsm1k_{digest[:16]}",
        "suite_id": "gsm1k",
        "bucket": "gsm1k",
        "title": "fresh arithmetic reasoning item",
        "prompt": render_prompt(row),
        "expected_answer": expected,
        "allowed_tools": ["python_eval"],
        "required_tools": [],
        "forbidden_tools": [
            "calculator",
            "web_search",
            "browser_navigate",
            "file_read",
            "file_write",
            "system_execute",
            "screen_capture",
            "tool_ping",
        ],
        "data_kind": "industry-benchmark",
        "scorer": {"type": "numeric", "expected": expected, "tolerance": 0},
    }


def _extract_expected_answer(answer: str) -> str:
    marker = answer.rsplit("####", 1)
    value = marker[1].strip() if len(marker) == 2 else answer.strip()
    if not value:
        raise ValueError("GSM1k row is missing an expected numeric answer")
    return value.replace(",", "")


def _is_excluded(digest: str, excluded: set[str]) -> bool:
    return any(digest == value or digest.startswith(value) for value in excluded)


def _canonical_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
