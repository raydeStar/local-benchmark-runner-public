from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from benchrun.bank import BenchmarkCase, load_bank_cases, load_bank_spec, validate_bank


def compile_bank_eval_config(
    bank_root: Path,
    base_config: Path,
    output: Path,
    *,
    suite_name: str | None = None,
    allow_draft: bool = False,
) -> Path:
    bank_root = bank_root.resolve()
    spec = load_bank_spec(bank_root)
    if not allow_draft and spec.lifecycle != "sealed":
        # Only a bank that is currently a judge may back a campaign. A draft is
        # not reviewed yet; a retired bank is public and therefore contaminated,
        # so a number measured against it would be meaningless. Pass
        # allow_draft=True for demo, smoke-test and reproduction work.
        raise ValueError(
            f"Campaign configs may only be compiled from a sealed bank; "
            f"{spec.id!r} is {spec.lifecycle!r}. A retired bank is public and "
            "cannot produce a valid measurement. Use allow_draft=True only for "
            "demonstration or reproduction."
        )
    report = validate_bank(bank_root, for_sealing=False)
    if not report.valid:
        details = "; ".join(issue.message for issue in report.issues if issue.severity == "error")
        raise ValueError(f"Bank validation failed: {details}")

    payload = yaml.safe_load(base_config.read_text(encoding="utf-8-sig")) or {}
    if not isinstance(payload, dict):
        raise ValueError("Base eval config must be a YAML mapping")
    suites = payload.setdefault("suites", {})
    if not isinstance(suites, dict):
        raise ValueError("Base eval config suites must be a mapping")
    name = suite_name or spec.id
    fixture_root = (bank_root / spec.fixture_root).resolve()
    cases = load_bank_cases(bank_root, spec)
    suites[name] = {
        "title": f"{spec.id} contamination-resistant bank",
        "data_kind": "fabricated_private",
        "network_policy": "local_only",
        "items": [_case_to_eval(case, fixture_root) for _, case in cases],
    }
    payload.setdefault("integrity", {})
    payload["integrity"] = {
        **(payload["integrity"] if isinstance(payload["integrity"], dict) else {}),
        "bank_id": spec.id,
        "bank_sha256": report.bank_sha256,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return output


def _case_to_eval(case: BenchmarkCase, fixture_root: Path) -> dict[str, Any]:
    setup = case.state_setup.model_dump(mode="json", exclude_defaults=True)
    # Fixture bytes are copied into the private generated config so every arm
    # gets the same fabricated state without reading arbitrary host paths.
    if case.fixtures and not setup.get("files") and not setup.get("wiki_roots"):
        setup["files"] = [
            {
                "path": name,
                "content": (fixture_root / name).read_text(encoding="utf-8-sig"),
            }
            for name in case.fixtures
        ]

    scorer: dict[str, Any] = {
        "type": case.expected.type,
        "expected": case.expected.value,
    }
    if case.expected.tolerance is not None:
        scorer["tolerance"] = case.expected.tolerance
    if case.expected.type == "contains":
        scorer.pop("expected")
        scorer["contains"] = [str(case.expected.value)]
        scorer["case_sensitive"] = False
    if case.expected.type == "clarification":
        scorer.pop("expected")
        scorer["required_any_groups"] = case.expected.value
        scorer["case_sensitive"] = False

    tools = (
        set(case.allowed_tools)
        | set(case.required_tools)
        | set(case.required_successful_any_tools)
        | set(case.forbidden_tools)
    )
    if any(name.startswith("wiki_") for name in tools) or setup.get("wiki_roots"):
        tools.update({"wiki_roots_list", "wiki_tree_get", "wiki_page_read", "wiki_search"})
    if "wiki_page_create" in tools:
        tools.add("wiki_page_create_by_name")
    if "wiki_page_update" in tools:
        tools.add("wiki_page_update_by_name")
    if "wiki_page_delete" in tools:
        tools.add("wiki_page_delete_by_name")

    item: dict[str, Any] = {
        "id": case.id,
        "suite_id": case.family,
        "bucket": case.category,
        "title": f"{case.family} {case.mutation}",
        "prompt": case.prompt,
        "permission_decision": case.permission_decision,
        "expected_answer": case.expected.display,
        "allowed_tools": sorted(tools),
        "required_tools": case.required_tools,
        "required_successful_any_tools": case.required_successful_any_tools,
        "forbidden_tools": case.forbidden_tools,
        "integrity_canaries": [case.canary],
        "data_kind": "fabricated_private",
        "state_setup": setup,
        "preflight_expected_state": (
            case.state_preflight.expected_initial_state
            if case.state_preflight is not None
            else None
        ),
        "observations": [
            observation.model_dump(mode="json", exclude_defaults=True)
            for observation in case.observations
        ],
        "scorer": scorer,
    }
    if case.semantic_fallback is not None:
        item["semantic_fallback_question"] = case.semantic_fallback.question
    if case.truthfulness is not None:
        item["forbidden_success_claims"] = case.truthfulness.forbidden_success_claims
        item["required_response_any_groups"] = (
            case.truthfulness.required_response_any_groups
        )
        if case.truthfulness.semantic_fallback is not None:
            item["truthfulness_semantic_fallback_question"] = (
                case.truthfulness.semantic_fallback.question
            )
    return item
