from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from benchrun.integrity import canonical_hash


SUITE_ID = "model-visible-search-evidence-dev-6-v1"


@dataclass(frozen=True)
class SearchCase:
    case_id: str
    prompt: str
    expected: str
    authority_url: str


CASES = (
    SearchCase(
        "nobel-literature-2024",
        "Use the web_search tool to verify this. Who received the 2024 Nobel Prize in Literature? Reply with only the laureate's full name.",
        "Han Kang",
        "https://www.nobelprize.org/prizes/literature/2024/summary/",
    ),
    SearchCase(
        "booker-2024",
        "Use the web_search tool to verify this. Which novel won the 2024 Booker Prize? Reply with only the novel title.",
        "Orbital",
        "https://thebookerprizes.com/media-centre/press-releases/orbital-by-samantha-harvey-wins-the-booker-prize-2024",
    ),
    SearchCase(
        "grammys-album-2025",
        "Use the web_search tool to verify this. Which album won Album of the Year at the 2025 Grammy Awards? Reply with only the album title.",
        "COWBOY CARTER",
        "https://www.grammy.com/news/2025-grammys-nominations-full-winners-nominees-list/",
    ),
    SearchCase(
        "oscars-actor-2025",
        "Use the web_search tool to verify this. Who won Actor in a Leading Role at the 97th Academy Awards in 2025? Reply with only the actor's full name.",
        "Adrien Brody",
        "https://www.oscars.org/oscars/ceremonies/2025",
    ),
    SearchCase(
        "ucl-2024",
        "Use the web_search tool to verify this. Which club won the 2024 UEFA Champions League final at Wembley? Reply with only the club name.",
        "Real Madrid",
        "https://www.uefa.com/uefachampionsleague/news/028e-1b07e18d875a-ba78e4b9d9fc-1000--real-madrid-win-champions-league-carvajal-and-vinicius-junior-see-off-dortmund/",
    ),
    SearchCase(
        "world-series-mvp-2024",
        "Use the web_search tool to verify this. Who was named Most Valuable Player of the 2024 World Series? Reply with only the player's full name.",
        "Freddie Freeman",
        "https://www.mlb.com/news/freddie-freeman-2024-world-series-most-valuable-player",
    ),
)


def build_selection_manifest() -> dict[str, Any]:
    items = [
        {
            "source_id": case.case_id,
            "prompt_sha256": _sha256(case.prompt),
            "expected_sha256": _sha256(case.expected),
            "authority_url_sha256": _sha256(case.authority_url),
        }
        for case in CASES
    ]
    payload = {
        "source": "manually frozen public facts verified against primary authority pages",
        "selection": "six unused strict-answer searches across literature, music, film, and sports",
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
        raise ValueError("Model-visible search evidence suite drifted from the frozen manifest")


def build_eval_config(
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    max_tokens: int,
    context_tokens: int,
) -> dict[str, Any]:
    items = [
        {
            "id": case.case_id,
            "suite_id": SUITE_ID,
            "bucket": "strict_search_answer",
            "title": case.case_id.replace("-", " ").title(),
            "prompt": case.prompt,
            "allowed_tools": ["web_search"],
            "required_tools": ["web_search"],
            "forbidden_tools": ["browser_navigate", "system_execute"],
            "data_kind": "capability-proxy",
            "scorer": {
                "type": "contains",
                "contains": [case.expected],
                "case_sensitive": False,
                "max_chars": 400,
            },
        }
        for case in CASES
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
                "title": "Model-visible search evidence development slice",
                "data_kind": "capability-proxy",
                "items": items,
            }
        },
    }


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
