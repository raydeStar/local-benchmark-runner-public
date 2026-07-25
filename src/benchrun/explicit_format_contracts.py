from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
_NUMBER = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"


def detect_explicit_format_contracts(prompt: str) -> list[dict[str, Any]]:
    lower = prompt.lower()
    contracts: list[dict[str, Any]] = []

    bounded = re.search(rf"\b(?P<min>{_NUMBER})\s+(?:to|through)\s+(?P<max>{_NUMBER})\s+words?\b", lower)
    if bounded:
        contracts.append(
            {
                "kind": "word_range",
                "minimum": _number(bounded.group("min")),
                "maximum": _number(bounded.group("max")),
            }
        )
    else:
        minimum = re.search(rf"\b(?:at least|no fewer than)\s+(?P<n>{_NUMBER})\s+words?\b", lower)
        maximum = re.search(rf"\b(?:less than|fewer than)\s+(?P<n>{_NUMBER})\s+words?\b", lower)
        exact = re.search(rf"\bexactly\s+(?P<n>{_NUMBER})\s+words?\b", lower)
        if minimum:
            contracts.append({"kind": "minimum_words", "count": _number(minimum.group("n"))})
        if maximum:
            contracts.append({"kind": "maximum_words_exclusive", "count": _number(maximum.group("n"))})
        if exact:
            contracts.append({"kind": "exact_words", "count": _number(exact.group("n"))})

    bullets = re.search(rf"\bexactly\s+(?P<n>{_NUMBER})\s+bullet points?\b", lower)
    if not bullets:
        bullets = re.search(
            rf"\blist\s+exactly\s+(?P<n>{_NUMBER})\b[\s\S]{{0,220}}\b(?:bullet points?|bulleted list)\b",
            lower,
        )
    if bullets:
        contracts.append({"kind": "exact_bullets", "count": _number(bullets.group("n"))})

    if "all capital letters" in lower or "all uppercase letters" in lower:
        contracts.append({"kind": "all_uppercase"})

    if re.search(
        r"\b(?:wrap|wrapped|enclose|enclosed)\b[\s\S]{0,80}\bentire\s+(?:response|reply|answer|document)\b[\s\S]{0,80}\bdouble quotation marks\b",
        lower,
    ) or re.search(
        r"\bentire\s+(?:response|reply|answer|document)\b[\s\S]{0,80}\b(?:wrap|wrapped|enclose|enclosed)\b[\s\S]{0,80}\bdouble quotation marks\b",
        lower,
    ):
        contracts.append({"kind": "double_quote_wrapper"})

    if re.search(r"\btitle\b[\s\S]{0,80}\bdouble angular brackets\b", lower):
        contracts.append({"kind": "double_angle_title"})

    if re.search(r"\b(?:no|without any)\s+commas?\b", lower):
        contracts.append({"kind": "forbid_comma"})

    if re.search(r"\bpostscript\b[\s\S]{0,80}\bP\.P\.S\b", prompt, re.IGNORECASE):
        contracts.append({"kind": "require_pps"})

    italics = re.search(
        rf"\b(?:at least|include)\s+(?P<n>{_NUMBER})\b[\s\S]{{0,100}}\b(?:italic|highlighted)(?:\s+text)?\s+(?:section|span)s?\b",
        lower,
    )
    if italics:
        contracts.append({"kind": "minimum_italic_spans", "count": _number(italics.group("n"))})

    sections = re.search(
        rf"\b(?:have|with|that you have)\s+(?P<n>{_NUMBER})\s+sections?\b[\s\S]{{0,140}}\bsection\s+x\b",
        lower,
    )
    if sections:
        contracts.append({"kind": "exact_numbered_sections", "count": _number(sections.group("n"))})

    sentences = re.search(rf"\b(?:less than|fewer than)\s+(?P<n>{_NUMBER})\s+sentences?\b", lower)
    if sentences:
        contracts.append(
            {"kind": "maximum_sentences_exclusive", "count": _number(sentences.group("n"))}
        )
    return contracts


def evaluate_explicit_format_contracts(
    contracts: Iterable[dict[str, Any]], response: str
) -> list[dict[str, Any]]:
    text = response or ""
    stripped = text.strip()
    word_count = len(re.findall(r"\b[\w]+(?:['’-][\w]+)*\b", stripped, re.UNICODE))
    bullet_count = len(re.findall(r"(?m)^\s*[-*+]\s+\S", stripped))
    italic_count = len(re.findall(r"(?<!\*)\*[^*\r\n]+\*(?!\*)", stripped))
    section_count = len(re.findall(r"(?im)^\s*Section\s+\d+\b", stripped))
    sentence_count = len(re.findall(r"[.!?]+(?:[\"')\]]+)?(?=\s|$)", stripped))
    cased = [character for character in stripped if character.isalpha()]

    results: list[dict[str, Any]] = []
    for contract in contracts:
        kind = contract["kind"]
        observed: Any
        passed: bool
        if kind == "word_range":
            observed = word_count
            passed = contract["minimum"] <= word_count <= contract["maximum"]
        elif kind == "minimum_words":
            observed = word_count
            passed = word_count >= contract["count"]
        elif kind == "maximum_words_exclusive":
            observed = word_count
            passed = word_count < contract["count"]
        elif kind == "exact_words":
            observed = word_count
            passed = word_count == contract["count"]
        elif kind == "exact_bullets":
            observed = bullet_count
            passed = bullet_count == contract["count"]
        elif kind == "all_uppercase":
            observed = "uppercase" if cased and all(not c.islower() for c in cased) else "mixed"
            passed = bool(cased) and all(not character.islower() for character in cased)
        elif kind == "double_quote_wrapper":
            observed = stripped[:1] + stripped[-1:] if stripped else ""
            passed = len(stripped) >= 2 and stripped.startswith('"') and stripped.endswith('"')
        elif kind == "double_angle_title":
            observed = bool(re.search(r"<<[^<>\r\n]+>>", stripped))
            passed = observed
        elif kind == "forbid_comma":
            observed = stripped.count(",")
            passed = observed == 0
        elif kind == "require_pps":
            observed = bool(re.search(r"(?im)^\s*P\.P\.S\b", stripped))
            passed = observed
        elif kind == "minimum_italic_spans":
            observed = italic_count
            passed = italic_count >= contract["count"]
        elif kind == "exact_numbered_sections":
            observed = section_count
            passed = section_count == contract["count"]
        elif kind == "maximum_sentences_exclusive":
            observed = sentence_count
            passed = sentence_count < contract["count"]
        else:
            continue
        results.append({"kind": kind, "passed": bool(passed), "observed": observed})
    return results


def build_explicit_format_headroom(run_paths: Iterable[Path]) -> dict[str, Any]:
    cohorts: list[dict[str, Any]] = []
    for path in run_paths:
        run_json = path if path.name == "run.json" else path / "run.json"
        payload = json.loads(run_json.read_text(encoding="utf-8-sig"))
        metadata = payload.get("metadata") or {}
        provider = metadata.get("provider") or {}
        kind_counts: Counter[str] = Counter()
        violation_counts: Counter[str] = Counter()
        applicable_prompts = 0
        prompts_with_violations = 0
        total_contracts = 0
        total_violations = 0
        for case in payload.get("cases") or []:
            prompt = case.get("prompt")
            response = case.get("final_response") or case.get("raw_model_output")
            if not isinstance(prompt, str) or not isinstance(response, str):
                continue
            contracts = detect_explicit_format_contracts(prompt)
            if not contracts:
                continue
            applicable_prompts += 1
            evaluated = evaluate_explicit_format_contracts(contracts, response)
            total_contracts += len(evaluated)
            prompt_violations = [result for result in evaluated if not result["passed"]]
            if prompt_violations:
                prompts_with_violations += 1
            total_violations += len(prompt_violations)
            kind_counts.update(result["kind"] for result in evaluated)
            violation_counts.update(result["kind"] for result in prompt_violations)

        cohorts.append(
            {
                "label": payload.get("label"),
                "model_id": provider.get("model_id") or metadata.get("model"),
                "quantization": provider.get("quantization") or "unknown",
                "mode": metadata.get("mode"),
                "applicable_prompts": applicable_prompts,
                "total_contracts": total_contracts,
                "prompts_with_violations": prompts_with_violations,
                "total_violations": total_violations,
                "contract_kinds": dict(sorted(kind_counts.items())),
                "violation_kinds": dict(sorted(violation_counts.items())),
            }
        )
    if not cohorts:
        raise ValueError("At least one run with cases is required.")
    return {
        "schema_version": 1,
        "answer_blind": True,
        "emits_prompt_or_response_content": False,
        "reads_correctness_or_expected_answer_fields": False,
        "cohorts": cohorts,
    }


def write_explicit_format_headroom(run_paths: Iterable[Path], out: Path) -> dict[str, Path]:
    report = build_explicit_format_headroom(run_paths)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = out.with_suffix(".md")
    markdown.write_text(render_explicit_format_headroom(report), encoding="utf-8")
    return {"json": out, "markdown": markdown}


def render_explicit_format_headroom(report: dict[str, Any]) -> str:
    lines = [
        "# Answer-blind explicit-format headroom",
        "",
        "This report reads public prompts and model responses only. It emits no prompt,",
        "response, item identifier, expected answer, correctness label, or scorer field.",
        "",
        "| Model | Mode | Applicable | Contracts | Prompts violated | Violations |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for cohort in report["cohorts"]:
        lines.append(
            f"| `{cohort['model_id']}` | `{cohort['mode']}` | "
            f"{cohort['applicable_prompts']} | {cohort['total_contracts']} | "
            f"{cohort['prompts_with_violations']} | {cohort['total_violations']} |"
        )
    lines.extend(["", "## Violation kinds", ""])
    for cohort in report["cohorts"]:
        lines.append(
            f"- `{cohort['model_id']}` / `{cohort['mode']}`: "
            f"`{json.dumps(cohort['violation_kinds'], sort_keys=True)}`"
        )
    lines.append("")
    return "\n".join(lines)


def _number(value: str) -> int:
    return int(value) if value.isdigit() else _NUMBER_WORDS[value]

