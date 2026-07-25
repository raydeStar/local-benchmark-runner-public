from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from benchrun.integrity import canonical_hash


SUITE_ID = "response-contract-evidence-dev-4-v1"
EXPLICIT_PREFIX = "Use the web_search tool to find this. "
SOURCE_FIXTURES = (
    "09_oscars_2025_best_picture.yaml",
    "10_grand_egyptian_museum_opening_year.yaml",
    "11_third_interstellar_object.yaml",
    "12_pope_leo_xiv_regnal_name.yaml",
)


@dataclass(frozen=True)
class SourceCase:
    source_path: str
    source_id: str
    prompt: str
    expected_keywords: tuple[str, ...]


def load_source_cases(product_repo: Path) -> list[SourceCase]:
    suite_root = product_repo / "tools" / "SirThaddeus.Harness" / "Suites" / "knowledge-probe-open"
    cases: list[SourceCase] = []
    for filename in SOURCE_FIXTURES:
        path = suite_root / filename
        payload = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        prompt = str(payload["user_message"])
        if not prompt.startswith(EXPLICIT_PREFIX):
            raise ValueError(f"{path} no longer starts with the frozen explicit-search prefix")
        keywords = tuple(str(value) for value in payload["expectations"]["required_keywords"])
        if not keywords:
            raise ValueError(f"{path} has no deterministic expected keyword")
        cases.append(
            SourceCase(
                source_path=str(path.relative_to(product_repo)).replace("\\", "/"),
                source_id=str(payload["id"]),
                prompt=prompt,
                expected_keywords=keywords,
            )
        )
    return cases


def build_selection_manifest(cases: list[SourceCase]) -> dict[str, Any]:
    items = [
        {
            "source_path": case.source_path,
            "source_id": case.source_id,
            "prompt_sha256": _sha256(case.prompt),
            "expected_keywords_sha256": canonical_hash(list(case.expected_keywords)),
        }
        for case in cases
    ]
    payload = {
        "source": "sir-thaddeus knowledge-probe-open development fixtures 09-12",
        "selection": "frozen ordered fixture list not used by selective-evidence-v1",
        "items": items,
    }
    return {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "contains_expected_answers": False,
        "item_count": len(items),
        "fingerprint_sha256": canonical_hash(payload),
        **payload,
    }


def validate_selection_manifest(actual: dict[str, Any], frozen: dict[str, Any]) -> None:
    if actual != frozen:
        raise ValueError("Response-contract evidence fixtures drifted from the frozen manifest")


def build_eval_config(
    cases: list[SourceCase],
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    max_tokens: int,
    context_tokens: int,
) -> dict[str, Any]:
    items = []
    for index, case in enumerate(cases, 1):
        items.append(
            {
                "id": f"contract-evidence-{index:02d}",
                "suite_id": SUITE_ID,
                "bucket": "explicit_search_strict_contract",
                "title": f"Search evidence with strict response contract {index:02d}",
                "prompt": case.prompt,
                "allowed_tools": ["web_search"],
                "required_tools": ["web_search"],
                "forbidden_tools": ["browser_navigate", "system_execute"],
                "data_kind": "capability-proxy",
                "scorer": {
                    "type": "contains",
                    "contains": list(case.expected_keywords),
                    "case_sensitive": False,
                    "max_chars": 400,
                },
            }
        )

    return {
        "providers": {
            "lfm-8b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 120,
                "temperature": 0,
                "max_tokens": max_tokens,
                "max_context_tokens": context_tokens,
                "system_prompt": "Answer the user's task accurately. Follow the requested response format exactly.",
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
            SUITE_ID: {
                "title": "Search evidence with strict response contracts",
                "data_kind": "capability-proxy",
                "items": items,
            }
        },
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
