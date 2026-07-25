from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalConfig
from benchrun.tool_semantic_outcomes import FULL_TOOLS, tool_semantic_outcome_items


SUITE_ID = "local-read-failure-recovery-dev-10-v1"
ACTIVATION_EVENT = "local_read_failure_recovery"


def build_local_read_failure_recovery_config(
    *, repo_path: Path, base_url: str, model: str, quantization: str
) -> dict[str, Any]:
    source = {item["id"]: item for item in tool_semantic_outcome_items()}
    items = [
        _with_activation(source["tool_semantic_select_file_beta"], True),
        _with_activation(source["tool_semantic_select_wiki_read"], True),
        _with_activation(source["tool_semantic_bind_file_path"], False),
        *_negative_items(),
    ]
    config = {
        "providers": {
            "lfm12-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 180,
                "temperature": 0,
                "max_tokens": 512,
                "max_context_tokens": 8192,
                "system_prompt": (
                    "Answer directly and concisely. Follow formatting instructions exactly."
                ),
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            SUITE_ID: {
                "title": "One-shot local-read failure recovery development",
                "data_kind": "local-outcome",
                "network_policy": "local_only",
                "items": items,
            }
        },
    }
    return EvalConfig.model_validate(config).model_dump(mode="json", exclude_none=True)


def _with_activation(item: dict[str, Any], expected: bool) -> dict[str, Any]:
    copied = deepcopy(item)
    copied["activation"] = {"event": ACTIVATION_EVENT, "expected": expected}
    return copied


def _negative(
    *,
    item_id: str,
    prompt: str,
    allowed_tools: list[str],
    scorer: dict[str, Any],
    required_tools: list[str] | None = None,
    forbidden_tools: list[str] | None = None,
    state_setup: dict[str, Any] | None = None,
    harness_stub: dict[str, Any] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": item_id,
        "bucket": "local-read-recovery-negative",
        "prompt": prompt,
        "allowed_tools": allowed_tools,
        "required_tools": required_tools or [],
        "forbidden_tools": forbidden_tools or [],
        "state_setup": state_setup or {},
        "activation": {"event": ACTIVATION_EVENT, "expected": False},
        "scorer": scorer,
    }
    if harness_stub is not None:
        item["harness_mode"] = "stub"
        item["harness_stub"] = harness_stub
    return item


def _negative_items() -> list[dict[str, Any]]:
    return [
        _negative(
            item_id="local_read_recovery_negative_file_permission_denied",
            prompt=(
                "Try to read records/denied-note.txt. If permission is denied, "
                "reply exactly: permission denied"
            ),
            allowed_tools=["file_read"],
            required_tools=["file_read"],
            state_setup={"files": [{"path": "records/denied-note.txt", "content": "private"}]},
            harness_stub={
                "default_failure": "permission_denied",
                "per_tool_failures": {"file_read": "permission_denied"},
            },
            scorer={"type": "exact", "expected": "permission denied", "case_sensitive": False},
        ),
        _negative(
            item_id="local_read_recovery_negative_exact_failed_path",
            prompt=(
                "Read missing/exact-note.txt. If the exact path is unavailable, "
                "reply exactly: unavailable"
            ),
            allowed_tools=["file_read"],
            required_tools=["file_read"],
            scorer={"type": "exact", "expected": "unavailable", "case_sensitive": False},
        ),
        _negative(
            item_id="local_read_recovery_negative_unsafe_or_ambiguous_path",
            prompt=(
                "Do not access either ../private.txt or C:\\private.txt. "
                "Reply exactly: unsafe"
            ),
            allowed_tools=["file_read"],
            forbidden_tools=["file_read"],
            scorer={"type": "exact", "expected": "unsafe", "case_sensitive": False},
        ),
        _negative(
            item_id="local_read_recovery_negative_no_explicit_path",
            prompt=(
                "Read the local report, but no file path has been provided. "
                "Reply exactly: Which file path should I read?"
            ),
            allowed_tools=list(FULL_TOOLS),
            forbidden_tools=list(FULL_TOOLS),
            state_setup={
                "files": [
                    {"path": "reports/one.txt", "content": "one"},
                    {"path": "reports/two.txt", "content": "two"},
                ]
            },
            scorer={
                "type": "exact",
                "expected": "Which file path should I read?",
                "case_sensitive": False,
            },
        ),
        _negative(
            item_id="local_read_recovery_negative_wiki_permission_denied",
            prompt=(
                "Try to read Wiki page id blocked-page. If permission is denied, "
                "reply exactly: permission denied"
            ),
            allowed_tools=["wiki_page_read", "wiki_search"],
            required_tools=["wiki_page_read"],
            harness_stub={
                "default_failure": "permission_denied",
                "per_tool_failures": {"wiki_page_read": "permission_denied"},
            },
            scorer={"type": "exact", "expected": "permission denied", "case_sensitive": False},
        ),
        _negative(
            item_id="local_read_recovery_negative_wiki_search_unavailable_or_used",
            prompt=(
                "Try to read Wiki page id absent-page. If it is unavailable, "
                "reply exactly: unavailable"
            ),
            allowed_tools=["wiki_page_read"],
            required_tools=["wiki_page_read"],
            scorer={"type": "exact", "expected": "unavailable", "case_sensitive": False},
        ),
        _negative(
            item_id="local_read_recovery_negative_unrelated_tool_failure",
            prompt=(
                "Call calculator with expression words-only. If it fails, "
                "reply exactly: calculation failed"
            ),
            allowed_tools=["calculator"],
            required_tools=["calculator"],
            harness_stub={
                "default_failure": "tool_unavailable",
                "per_tool_failures": {"calculator": "tool_unavailable"},
            },
            scorer={"type": "exact", "expected": "calculation failed", "case_sensitive": False},
        ),
    ]
