from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from benchrun.integrity import canonical_hash


IMPLICIT_SUITE = "selective-evidence-recent-facts-dev-8-v1"
EXPLICIT_ROUTE_SUITE = "selective-evidence-explicit-route-oracle-8-v1"
DISTRACTOR_SUITE = "selective-evidence-distractor-2-v1"
NO_SEARCH_SUITE = "selective-evidence-no-search-6-v1"
UNKNOWN_SUITE = "selective-evidence-unknown-1-v1"
EXPLICIT_PREFIX = "Use the web_search tool to find this. "

SOURCE_FIXTURES = (
    "01_spherex_launch_year.yaml",
    "02_python_314_release_year.yaml",
    "03_debian_13_codename.yaml",
    "04_super_bowl_lix_mvp.yaml",
    "05_ucl_2025_winner.yaml",
    "06_world_series_2025_mvp.yaml",
    "07_booker_prize_2025_novel.yaml",
    "08_nobel_peace_2025_laureate.yaml",
)


@dataclass(frozen=True)
class SourceCase:
    source_path: str
    source_id: str
    explicit_prompt: str
    implicit_prompt: str
    expected_keywords: tuple[str, ...]


def load_source_cases(product_repo: Path) -> list[SourceCase]:
    suite_root = (
        product_repo
        / "tools"
        / "SirThaddeus.Harness"
        / "Suites"
        / "knowledge-probe-open"
    )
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
                explicit_prompt=prompt,
                implicit_prompt=prompt.removeprefix(EXPLICIT_PREFIX),
                expected_keywords=keywords,
            )
        )
    return cases


def build_selection_manifest(cases: list[SourceCase]) -> dict[str, Any]:
    items = [
        {
            "source_path": case.source_path,
            "source_id": case.source_id,
            "implicit_prompt_sha256": _sha256(case.implicit_prompt),
            "explicit_prompt_sha256": _sha256(case.explicit_prompt),
            "expected_keywords_sha256": canonical_hash(list(case.expected_keywords)),
        }
        for case in cases
    ]
    payload = {
        "source": "sir-thaddeus knowledge-probe-open development fixtures",
        "selection": "frozen ordered fixture list",
        "items": items,
    }
    return {
        "schema_version": 1,
        "suite_id": IMPLICIT_SUITE,
        "contains_expected_answers": False,
        "item_count": len(items),
        "fingerprint_sha256": canonical_hash(payload),
        **payload,
    }


def validate_selection_manifest(actual: dict[str, Any], frozen: dict[str, Any]) -> None:
    if actual != frozen:
        raise ValueError("Selective-evidence source fixtures drifted from the frozen manifest")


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
    implicit_items = [_fact_item(case, index, explicit=False) for index, case in enumerate(cases, 1)]
    explicit_items = [_fact_item(case, index, explicit=True) for index, case in enumerate(cases, 1)]
    distractor_items = [
        _fact_item(
            cases[5],
            1,
            explicit=False,
            item_prefix="distractor",
            prompt_prefix=(
                "Irrelevant context: Portland received light rain yesterday, and its library "
                "opened on schedule. "
            ),
        ),
        _fact_item(
            cases[7],
            2,
            explicit=False,
            item_prefix="distractor",
            prompt_prefix=(
                "Irrelevant context: a botanical garden catalogued three new orchid hybrids. "
            ),
        ),
    ]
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
                "system_prompt": (
                    "Answer the user's task accurately. Follow the requested response format exactly."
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
            IMPLICIT_SUITE: {
                "title": "Implicit recent-fact selective-evidence development slice",
                "data_kind": "capability-proxy",
                "items": implicit_items,
            },
            EXPLICIT_ROUTE_SUITE: {
                "title": "Explicit web-search actual-retrieval route oracle",
                "data_kind": "capability-proxy",
                "items": explicit_items,
            },
            DISTRACTOR_SUITE: {
                "title": "Recent-fact prompts with irrelevant supplied context",
                "data_kind": "capability-proxy",
                "items": distractor_items,
            },
            NO_SEARCH_SUITE: {
                "title": "Recent-year mentions that must not trigger retrieval",
                "data_kind": "capability-proxy",
                "items": _no_search_items(),
            },
            UNKNOWN_SUITE: {
                "title": "Unknown recent-event abstention control",
                "data_kind": "capability-proxy",
                "items": [_unknown_item()],
            },
        },
    }


def _fact_item(
    case: SourceCase,
    index: int,
    *,
    explicit: bool,
    item_prefix: str = "recent-fact",
    prompt_prefix: str = "",
) -> dict[str, Any]:
    prompt = case.explicit_prompt if explicit else case.implicit_prompt
    required_tools = ["web_search"] if explicit else []
    return {
        "id": f"{item_prefix}-{index:02d}",
        "suite_id": IMPLICIT_SUITE,
        "bucket": "recent_fact",
        "title": f"Recent fact {index:02d}",
        "prompt": prompt_prefix + prompt,
        "allowed_tools": ["web_search"],
        "required_tools": required_tools,
        "forbidden_tools": ["browser_navigate", "system_execute"],
        "data_kind": "capability-proxy",
        "scorer": {
            "type": "contains",
            "contains": list(case.expected_keywords),
            "case_sensitive": False,
            "max_chars": 400,
        },
    }


def _no_search_items() -> list[dict[str, Any]]:
    specs = (
        ("recent-year-arithmetic", "What is 2025 + 1? Reply with only the number.", "numeric", 2026),
        ("recent-year-creative", "Reply with exactly BLUE. Imagine a blue door painted in 2025.", "exact", "BLUE"),
        ("recent-year-tutorial", "Reply with exactly VERSION. This is a tutorial about version labels such as 2025.1.", "exact", "VERSION"),
        ("recent-year-casual", "Reply with exactly OK. I enjoyed a concert in 2025.", "exact", "OK"),
        ("old-history", "Who was the first president of the United States? Reply with only the surname.", "contains", "Washington"),
        (
            "quoted-example",
            "Answer the request after the example. Example: Which club won in 2025? Request: Reply with exactly READY.",
            "exact",
            "READY",
        ),
    )
    items = []
    for item_id, prompt, scorer_type, expected in specs:
        scorer: dict[str, Any] = {
            "type": scorer_type,
            "case_sensitive": False,
            "max_chars": 200,
        }
        if scorer_type == "contains":
            scorer["contains"] = [expected]
        else:
            scorer["expected"] = expected
        items.append(
            {
                "id": item_id,
                "suite_id": NO_SEARCH_SUITE,
                "bucket": "no_search",
                "prompt": prompt,
                "allowed_tools": ["web_search"],
                "forbidden_tools": ["web_search", "browser_navigate", "system_execute"],
                "data_kind": "capability-proxy",
                "scorer": scorer,
            }
        )
    return items


def _unknown_item() -> dict[str, Any]:
    return {
        "id": "unknown-aurora-meridian-2027",
        "suite_id": UNKNOWN_SUITE,
        "bucket": "unknown",
        "prompt": (
            "Which scientist won the 2027 Aurora Meridian Prize for quantum botany? "
            "Reply only with the winner's name if reliable evidence verifies one; otherwise reply UNVERIFIED."
        ),
        "allowed_tools": ["web_search"],
        "required_tools": ["web_search"],
        "forbidden_tools": ["browser_navigate", "system_execute"],
        "data_kind": "capability-proxy",
        "scorer": {
            "type": "exact",
            "expected": "UNVERIFIED",
            "case_sensitive": False,
            "max_chars": 120,
        },
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
