from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


_EMPTY_MEMORY_MARKERS = (
    "nothing is stored",
    "nothing stored",
    "don't have any stored",
    "do not have any stored",
    "no stored information",
    "no saved information",
    "haven't stored",
    "have not stored",
    "don't remember",
    "do not remember",
)
_ERROR_MARKERS = (
    "stubbed reply",
    "trouble reaching my local language model",
    "n_keep",
    "n_ctx",
    "runtime error",
)


def analyze_context_autoload_probe(path: str | Path) -> dict[str, Any]:
    probe_path = Path(path)
    payload = json.loads(probe_path.read_text(encoding="utf-8-sig"))
    log_text = _read_runtime_logs(probe_path.parent)
    audit_text = _read_audit_log(probe_path.parent)

    rows = []
    for case in payload.get("cases") or []:
        thread_id = str(case.get("thread_id") or "")
        turn_id = str(case.get("turn_id") or "")
        response = str(case.get("response") or "")
        footman = _turn_trace_footman_details(probe_path.parent, turn_id)
        rows.append(
            {
                "id": str(case.get("id") or ""),
                "completed": bool(case.get("completed")),
                "public_contract_passed": _public_contract_passed(
                    str(case.get("contract") or ""), response
                ),
                "end_to_end_ms": float(case.get("end_to_end_ms") or 0.0),
                "first_visible_ms": _trace_duration(
                    log_text, thread_id, "first_ui_delta"
                ),
                "pipeline_ms": _pipeline_duration(log_text, thread_id),
                "provider_calls": len(
                    re.findall(
                        rf"llm\.request_completed[^\r\n]*threadId={re.escape(thread_id)}(?:\s|$)",
                        log_text,
                    )
                ),
                "tool_schema_counts": _tool_schema_counts(log_text, thread_id),
                "tool_calls": _tool_calls_for_turn(audit_text, turn_id),
                "empty_memory_evidence_activated": _activation_observed(
                    log_text, turn_id, "explicit_empty_memory_evidence"
                ),
                "footman_reason": footman.get("reasonCode"),
                "footman_tools_kept": footman.get("toolsKept"),
                "footman_tools_total": footman.get("toolsTotal"),
                "context_overflow": _thread_has_context_overflow(log_text, thread_id),
            }
        )

    # A pre-prompt configuration gate can fail after startup but before any
    # case executes. Preserve that observed provider state in the sanitized
    # report instead of incorrectly reporting an empty model list.
    loaded_after = payload.get("loaded_after_cases") or payload.get("loaded_after_start") or []
    loaded_ids = [str(item.get("identifier") or "") for item in loaded_after]
    loaded_contexts = [int(item.get("contextLength") or 0) for item in loaded_after]
    native_loaded_after = (
        payload.get("native_loaded_after_cases")
        or payload.get("native_loaded_after_start")
        or []
    )
    native_model_keys = [str(item.get("model_key") or "") for item in native_loaded_after]
    native_instance_ids = [
        str(item.get("instance_id") or "") for item in native_loaded_after
    ]
    native_configs = [item.get("config") or {} for item in native_loaded_after]
    native_contexts = [int(config.get("context_length") or 0) for config in native_configs]
    native_flash_attention = [
        bool(config.get("flash_attention")) for config in native_configs
    ]
    native_kv_cache_offload = [
        bool(config.get("offload_kv_cache_to_gpu")) for config in native_configs
    ]
    expected_context = int(payload.get("expected_final_loaded_context_tokens") or 0)
    expected_model_id = str(payload.get("model_id") or "")
    require_autoload_ready = bool(payload.get("require_model_autoload_ready"))
    allow_warmup_degraded = bool(payload.get("allow_warmup_degraded"))
    warmup_ready = "llm.warmup_ready" in log_text
    warmup_degraded = "llm.warmup_degraded" in log_text
    model_autoload_ready = "llm.model_autoload_ready" in log_text
    native_identity_matches = (
        native_model_keys == [expected_model_id]
        and native_instance_ids == [expected_model_id]
    )
    native_context_matches = native_contexts == [expected_context]
    native_candidate_flags_match = (
        not require_autoload_ready
        or (
            native_flash_attention == [True]
            and native_kv_cache_offload == [True]
        )
    )
    autoload_ready_gate_passed = not require_autoload_ready or model_autoload_ready
    warmup_gate_passed = warmup_ready or (allow_warmup_degraded and warmup_degraded)
    gpu_samples = [int(value) for value in payload.get("gpu_memory_samples_mib") or []]
    permission_decisions = payload.get("permission_decisions") or []
    sanitized_permission_decisions = [
        {
            "case_id": str(item.get("case_id") or ""),
            "tool": str(item.get("tool") or ""),
            "group": str(item.get("group") or ""),
            "decision": str(item.get("decision") or ""),
            "scope": str(item.get("scope") or ""),
        }
        for item in permission_decisions
    ]

    return {
        "schema_version": 1,
        "product_sha": str(payload.get("product_sha") or ""),
        "case_set": str(payload.get("case_set") or ""),
        "configured_context_window_tokens": int(
            payload.get("configured_context_window_tokens") or 0
        ),
        "expected_final_loaded_context_tokens": expected_context,
        "effective_runtime_settings": payload.get("effective_runtime_settings"),
        "loaded_model_ids": loaded_ids,
        "loaded_context_tokens": loaded_contexts,
        "loaded_context_matches": loaded_contexts == [expected_context],
        "native_loaded_model_keys": native_model_keys,
        "native_loaded_instance_ids": native_instance_ids,
        "native_loaded_context_tokens": native_contexts,
        "native_loaded_context_matches": native_context_matches,
        "native_flash_attention": native_flash_attention,
        "native_kv_cache_offload": native_kv_cache_offload,
        "native_loaded_identity_matches": native_identity_matches,
        "native_candidate_flags_match": native_candidate_flags_match,
        "require_model_autoload_ready": require_autoload_ready,
        "allow_warmup_degraded": allow_warmup_degraded,
        "warmup_ready": warmup_ready,
        "warmup_degraded": warmup_degraded,
        "model_autoload_ready": model_autoload_ready,
        "autoload_ready_gate_passed": autoload_ready_gate_passed,
        "warmup_gate_passed": warmup_gate_passed,
        "provider_configuration_matches": (
            loaded_contexts == [expected_context]
            and native_identity_matches
            and native_context_matches
            and native_candidate_flags_match
            and autoload_ready_gate_passed
            and warmup_gate_passed
        ),
        "startup_ms": float(payload.get("startup_ms") or 0.0),
        "peak_gpu_memory_mib": max(gpu_samples) if gpu_samples else None,
        "mcp_ready": "mcp.client.ready" in log_text,
        "runtime_failure": bool(payload.get("runtime_failure")),
        "completed_cases": sum(row["completed"] for row in rows),
        "public_contracts_passed": sum(row["public_contract_passed"] for row in rows),
        "context_overflow_cases": sum(row["context_overflow"] for row in rows),
        "provider_calls": sum(row["provider_calls"] for row in rows),
        "permission_requests": len(sanitized_permission_decisions),
        "permission_decisions": sanitized_permission_decisions,
        "cases": rows,
    }


def analyze_context_autoload_campaign(path: str | Path) -> dict[str, Any]:
    root = Path(path)
    probes = [
        probe
        for probe in sorted(root.rglob("probe.json"))
        if not any("invalid" in part.lower() for part in probe.relative_to(root).parts)
    ]
    restoration_files = [
        restored
        for restored in sorted(root.rglob("provider-restored.json"))
        if not any("invalid" in part.lower() for part in restored.relative_to(root).parts)
    ]
    restorations = {}
    for restored in restoration_files:
        payload = json.loads(restored.read_text(encoding="utf-8-sig"))
        restorations[str(restored.parent.relative_to(root)).replace("\\", "/")] = {
            "mode": str(payload.get("mode") or ""),
            "exact": payload.get("exact") is True,
            "error_present": bool(payload.get("error")),
        }

    return {
        "schema_version": 1,
        "campaign_root": root.name,
        "arms": {
            str(probe.parent.relative_to(root)).replace("\\", "/"): analyze_context_autoload_probe(
                probe
            )
            for probe in probes
        },
        "restorations": restorations,
    }


def write_context_autoload_report(path: str | Path, output: str | Path) -> dict[str, Any]:
    report = analyze_context_autoload_campaign(path)
    Path(output).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _read_runtime_logs(root: Path) -> str:
    chunks = []
    for path in sorted((root / "logs").glob("thaddeus-runtime-*.log")):
        chunks.append(path.read_text(encoding="utf-8-sig", errors="replace"))
    return "\n".join(chunks)


def _read_audit_log(root: Path) -> str:
    path = root / "logs" / "audit.jsonl"
    return path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""


def _turn_trace_footman_details(root: Path, turn_id: str) -> dict[str, Any]:
    path = root / "turns" / f"{turn_id}.jsonl"
    if not turn_id or not path.exists():
        return {}
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "chat.footman.decision":
            return event.get("payload") or {}
    return {}


def _public_contract_passed(contract: str, response: str) -> bool:
    normalized = response.strip()
    lower = normalized.lower().replace("’", "'")
    if not normalized or any(marker in lower for marker in _ERROR_MARKERS):
        return False
    if contract.startswith("exact:"):
        return normalized == contract.removeprefix("exact:")
    if contract == "empty_memory":
        return any(marker in lower for marker in _EMPTY_MEMORY_MARKERS)
    return contract == "ordinary"


def _trace_duration(log_text: str, thread_id: str, stage: str) -> float | None:
    match = re.search(
        rf"routing\.latency[^\r\n]*threadId={re.escape(thread_id)}[^\r\n]*"
        rf"stage={re.escape(stage)}[^\r\n]*elapsedMs=([0-9.]+)",
        log_text,
    )
    return float(match.group(1)) if match else None


def _pipeline_duration(log_text: str, thread_id: str) -> float | None:
    match = re.search(
        rf"PIPELINE_TIMING[^\r\n]*thread_id={re.escape(thread_id)}[^\r\n]*"
        r"elapsed_ms=([0-9.]+)",
        log_text,
    )
    return float(match.group(1)) if match else None


def _tool_schema_counts(log_text: str, thread_id: str) -> list[int]:
    return [
        int(value)
        for value in re.findall(
            rf"PROMPT_ASSEMBLY_TIMING[^\r\n]*thread_id={re.escape(thread_id)}[^\r\n]*"
            r"tools=(\d+)",
            log_text,
        )
    ]


def _tool_calls_for_turn(audit_text: str, turn_id: str) -> list[str]:
    if not turn_id:
        return []
    calls = []
    for line in audit_text.splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if item.get("action") != "MCP_TOOL_CALL_START":
            continue
        details = item.get("details") or {}
        if str(details.get("session_id") or "") != turn_id:
            continue
        name = str(item.get("target") or "")
        if name:
            calls.append(name)
    return calls


def _activation_observed(log_text: str, turn_id: str, event: str) -> bool:
    if not turn_id:
        return False
    return re.search(
        rf"EXPERIMENT_ACTIVATION[^\r\n]*turn_id={re.escape(turn_id)}[^\r\n]*"
        rf"event={re.escape(event)}[^\r\n]*decision=activated(?:\s|$)",
        log_text,
    ) is not None


def _thread_has_context_overflow(log_text: str, thread_id: str) -> bool:
    lines = log_text.splitlines()
    for index, line in enumerate(lines):
        if thread_id not in line or "assistant_router.lm_unreachable" not in line:
            continue
        nearby = "\n".join(lines[index : index + 5])
        if "n_keep:" in nearby and "n_ctx:" in nearby:
            return True
    return False
