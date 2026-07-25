from __future__ import annotations

import json
from pathlib import Path

from benchrun.context_autoload import (
    analyze_context_autoload_campaign,
    analyze_context_autoload_probe,
)


def test_analyzes_context_probe_without_exporting_content(tmp_path: Path):
    prompt = "private synthetic prompt"
    response = "Nothing is stored about that preference."
    payload = {
        "schema_version": 1,
        "product_sha": "abc123",
        "model_id": "liquid/lfm2.5-1.2b",
        "case_set": "development",
        "configured_context_window_tokens": 16384,
        "expected_final_loaded_context_tokens": 16384,
        "require_model_autoload_ready": True,
        "effective_runtime_settings": {
            "provider": "lmstudio",
            "model_id": "liquid/lfm2.5-1.2b",
            "context_window_tokens": 16384,
            "context_length": 4096,
        },
        "loaded_after_cases": [
            {
                "identifier": "liquid/lfm2.5-1.2b",
                "contextLength": 16384,
            }
        ],
        "native_loaded_after_cases": [
            {
                "model_key": "liquid/lfm2.5-1.2b",
                "instance_id": "liquid/lfm2.5-1.2b",
                "config": {
                    "context_length": 16384,
                    "flash_attention": True,
                    "offload_kv_cache_to_gpu": True,
                },
            }
        ],
        "gpu_memory_samples_mib": [3000, 3100],
        "permission_decisions": [
            {
                "case_id": "memory_empty",
                "request_id": "secret-request-id",
                "tool": "memory_store_facts",
                "group": "memoryWrite",
                "decision": "deny",
                "scope": "tool",
            }
        ],
        "startup_ms": 125.5,
        "runtime_failure": None,
        "cases": [
            {
                "id": "memory_empty",
                "thread_id": "thread-1",
                "turn_id": "turn-1",
                "contract": "empty_memory",
                "prompt": prompt,
                "response": response,
                "completed": True,
                "end_to_end_ms": 800,
            }
        ],
    }
    (tmp_path / "probe.json").write_text(json.dumps(payload), encoding="utf-8")
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "thaddeus-runtime-test.log").write_text(
        "\n".join(
            [
                "mcp.client.ready",
                "llm.warmup_ready model=liquid/lfm2.5-1.2b",
                "llm.model_autoload_ready model=liquid/lfm2.5-1.2b",
                "llm.request_completed threadId=thread-1 task=Chat durationMs=500",
                "PIPELINE_TIMING thread_id=thread-1 outcome=terminate elapsed_ms=650",
                "PROMPT_ASSEMBLY_TIMING thread_id=thread-1 messages=2 tools=61 forced_tool=False elapsed_ms=2",
                "EXPERIMENT_ACTIVATION turn_id=turn-1 event=explicit_empty_memory_evidence decision=activated",
                "routing.latency threadId=thread-1 stage=first_ui_delta elapsedMs=700 durationMs=1",
            ]
        ),
        encoding="utf-8",
    )
    (logs / "audit.jsonl").write_text(
        json.dumps(
            {
                "action": "MCP_TOOL_CALL_START",
                "target": "memory_retrieve",
                "details": {"session_id": "turn-1"},
            }
        ),
        encoding="utf-8",
    )
    turns = tmp_path / "turns"
    turns.mkdir()
    (turns / "turn-1.jsonl").write_text(
        json.dumps(
            {
                "type": "chat.footman.decision",
                "payload": {
                    "reasonCode": "heuristic_memory_read",
                    "toolsKept": 9,
                    "toolsTotal": 60,
                },
            }
        ),
        encoding="utf-8",
    )

    report = analyze_context_autoload_probe(tmp_path / "probe.json")

    assert report["loaded_context_matches"] is True
    assert report["native_loaded_context_matches"] is True
    assert report["native_loaded_identity_matches"] is True
    assert report["warmup_ready"] is True
    assert report["model_autoload_ready"] is True
    assert report["provider_configuration_matches"] is True
    assert report["public_contracts_passed"] == 1
    assert report["provider_calls"] == 1
    assert report["permission_requests"] == 1
    assert report["permission_decisions"] == [
        {
            "case_id": "memory_empty",
            "tool": "memory_store_facts",
            "group": "memoryWrite",
            "decision": "deny",
            "scope": "tool",
        }
    ]
    assert report["effective_runtime_settings"]["context_window_tokens"] == 16384
    assert report["peak_gpu_memory_mib"] == 3100
    assert report["cases"][0]["first_visible_ms"] == 700
    assert report["cases"][0]["tool_schema_counts"] == [61]
    assert report["cases"][0]["tool_calls"] == ["memory_retrieve"]
    assert report["cases"][0]["empty_memory_evidence_activated"] is True
    assert report["cases"][0]["footman_reason"] == "heuristic_memory_read"
    assert report["cases"][0]["footman_tools_kept"] == 9
    assert report["cases"][0]["footman_tools_total"] == 60
    serialized = json.dumps(report)
    assert prompt not in serialized
    assert response not in serialized
    assert "secret-request-id" not in serialized


def test_detects_context_overflow_and_campaign_arms(tmp_path: Path):
    arm = tmp_path / "development" / "baseline"
    arm.mkdir(parents=True)
    (arm / "probe.json").write_text(
        json.dumps(
            {
                "product_sha": "base",
                "case_set": "development",
                "configured_context_window_tokens": 16384,
                "expected_final_loaded_context_tokens": 4096,
                "loaded_after_cases": [
                    {
                        "identifier": "liquid/lfm2.5-1.2b",
                        "contextLength": 4096,
                    }
                ],
                "gpu_memory_samples_mib": [],
                "cases": [
                    {
                        "id": "memory_empty",
                        "thread_id": "thread-overflow",
                        "contract": "empty_memory",
                        "response": "Trouble reaching my local language model.",
                        "completed": True,
                        "end_to_end_ms": 50,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    logs = arm / "logs"
    logs.mkdir()
    (logs / "thaddeus-runtime-test.log").write_text(
        "assistant_router.lm_unreachable thread=thread-overflow\n"
        "provider detail n_keep: 10699 n_ctx: 4096",
        encoding="utf-8",
    )

    report = analyze_context_autoload_campaign(tmp_path)

    baseline = report["arms"]["development/baseline"]
    assert baseline["context_overflow_cases"] == 1
    assert baseline["public_contracts_passed"] == 0


def test_reports_startup_provider_state_when_configuration_gate_stops_cases(
    tmp_path: Path,
):
    candidate = tmp_path / "development" / "candidate"
    candidate.mkdir(parents=True)
    (candidate / "probe.json").write_text(
        json.dumps(
            {
                "product_sha": "candidate",
                "model_id": "liquid/lfm2.5-1.2b",
                "case_set": "development",
                "configured_context_window_tokens": 16384,
                "expected_final_loaded_context_tokens": 16384,
                "loaded_after_start": [
                    {
                        "identifier": "liquid/lfm2.5-1.2b",
                        "contextLength": 8000,
                    }
                ],
                "loaded_after_cases": [],
                "native_loaded_after_start": [
                    {
                        "model_key": "liquid/lfm2.5-1.2b",
                        "instance_id": "liquid/lfm2.5-1.2b",
                        "config": {"context_length": 8000},
                    }
                ],
                "native_loaded_after_cases": [],
                "gpu_memory_samples_mib": [1700],
                "runtime_failure": "expected 16384, found 8000",
                "cases": [],
            }
        ),
        encoding="utf-8",
    )
    invalid = tmp_path / "development-invalid-infrastructure-v1" / "baseline"
    invalid.mkdir(parents=True)
    (invalid / "probe.json").write_text("{}", encoding="utf-8")

    report = analyze_context_autoload_campaign(tmp_path)

    assert set(report["arms"]) == {"development/candidate"}
    result = report["arms"]["development/candidate"]
    assert result["loaded_model_ids"] == ["liquid/lfm2.5-1.2b"]
    assert result["loaded_context_tokens"] == [8000]
    assert result["loaded_context_matches"] is False
    assert result["native_loaded_context_tokens"] == [8000]
    assert result["native_loaded_context_matches"] is False


def test_required_autoload_marker_is_a_reported_gate(tmp_path: Path):
    payload = {
        "product_sha": "candidate",
        "model_id": "liquid/lfm2.5-1.2b",
        "expected_final_loaded_context_tokens": 16384,
        "require_model_autoload_ready": True,
        "loaded_after_cases": [
            {
                "identifier": "liquid/lfm2.5-1.2b",
                "contextLength": 16384,
            }
        ],
        "native_loaded_after_cases": [
            {
                "model_key": "liquid/lfm2.5-1.2b",
                "instance_id": "liquid/lfm2.5-1.2b",
                "config": {
                    "context_length": 16384,
                    "flash_attention": True,
                    "offload_kv_cache_to_gpu": True,
                },
            }
        ],
        "cases": [],
    }
    (tmp_path / "probe.json").write_text(json.dumps(payload), encoding="utf-8")

    report = analyze_context_autoload_probe(tmp_path / "probe.json")

    assert report["native_loaded_context_matches"] is True
    assert report["model_autoload_ready"] is False
    assert report["autoload_ready_gate_passed"] is False
    assert report["provider_configuration_matches"] is False


def test_expected_degraded_warmup_can_pass_preservation_control(tmp_path: Path):
    payload = {
        "product_sha": "candidate",
        "model_id": "liquid/lfm2.5-1.2b",
        "expected_final_loaded_context_tokens": 8192,
        "allow_warmup_degraded": True,
        "loaded_after_cases": [
            {"identifier": "liquid/lfm2.5-1.2b", "contextLength": 8192}
        ],
        "native_loaded_after_cases": [
            {
                "model_key": "liquid/lfm2.5-1.2b",
                "instance_id": "liquid/lfm2.5-1.2b",
                "config": {"context_length": 8192},
            }
        ],
        "cases": [],
    }
    (tmp_path / "probe.json").write_text(json.dumps(payload), encoding="utf-8")
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "thaddeus-runtime-test.log").write_text(
        "llm.warmup_degraded model=liquid/lfm2.5-1.2b", encoding="utf-8"
    )

    report = analyze_context_autoload_probe(tmp_path / "probe.json")

    assert report["warmup_ready"] is False
    assert report["warmup_degraded"] is True
    assert report["warmup_gate_passed"] is True
    assert report["provider_configuration_matches"] is True


def test_campaign_reports_sanitized_restoration_state(tmp_path: Path):
    phase = tmp_path / "development"
    phase.mkdir()
    (phase / "provider-restored.json").write_text(
        json.dumps(
            {
                "mode": "cli-exact-attempt-1",
                "exact": True,
                "lms": {"path": "private/model/path"},
                "native": [{"config": {"context_length": 8192}}],
                "error": None,
            }
        ),
        encoding="utf-8",
    )
    failed_phase = tmp_path / "repeat"
    failed_phase.mkdir()
    (failed_phase / "provider-restored.json").write_text(
        json.dumps(
            {
                "mode": "native-8k-best-effort",
                "exact": False,
                "error": "private restore detail",
            }
        ),
        encoding="utf-8",
    )

    report = analyze_context_autoload_campaign(tmp_path)

    assert report["restorations"] == {
        "development": {
            "mode": "cli-exact-attempt-1",
            "exact": True,
            "error_present": False,
        },
        "repeat": {
            "mode": "native-8k-best-effort",
            "exact": False,
            "error_present": True,
        },
    }
    serialized = json.dumps(report)
    assert "private/model/path" not in serialized
    assert "private restore detail" not in serialized
    assert "context_length" not in serialized


def test_probe_script_isolates_memory_and_restricts_raw_output():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_context_autoload_probe.ps1"
    ).read_text(encoding="utf-8")

    memory_assignment = "$env:ST_MEMORY_DB_PATH = Join-Path $output 'isolated-memory.db'"
    assert memory_assignment in script
    assert script.index(memory_assignment) < script.index("Start-Process")
    assert "Remove-Item Env:ST_MEMORY_DB_PATH" in script
    assert "Raw probe output must be a child" in script
    assert "git -C $evaluator check-ignore --no-index $output" in script
    assert "foreach ($model in $parsed) { Write-Output $model }" in script
    assert "Wait-ForWarmupSettled $process $output $WarmupTimeoutSeconds" in script
    assert (
        "Assert-LoadedState $loadedAfterStart "
        "$ExpectedFinalLoadedContextTokens 'before first user turn'"
    ) in script
    assert "Get-NativeLoadedInstances" in script
    assert "native_loaded_after_start" in script
    assert "native_loaded_after_cases" in script
    assert "llm.model_autoload_ready" in script
    assert "Deny-PendingPermissionRequests" in script
    assert "$AllowWarmupDegraded" in script
    assert 'decision = \'deny\'' in script
    assert "permission_decisions = @($permissionDecisions)" in script
    assert '"--Settings:FilePath=$settingsPath"' in script
    assert '-Uri "$baseUrl/api/settings"' in script
    assert "apiKey" not in script[script.index("$effectiveRuntimeSettings = [ordered]@{") :]


def test_campaign_wrapper_has_exact_and_best_effort_restore_paths():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_context_autoload_campaign.ps1"
    ).read_text(encoding="utf-8")

    assert "finally {" in script
    assert "Restore-OriginalModel $original $nativeOriginal" in script
    assert "$attempt -le 2" in script
    assert "Invoke-NativeOriginalLoad $NativeOriginal" in script
    assert "native-8k-best-effort" in script
    assert "Refusing provider restoration because an unexpected model is present" in script
    assert "& lms load $Original.modelKey" in script
    assert "& lms load $Original.selectedVariant" not in script
    assert (
        "Invoke-ProbeArm 'baseline' $BaselineProductRoot $BaselineProductSha "
        "'development' 16384 0 8000"
    ) in script
    assert "$models[0].modelKey -eq $Original.modelKey" in script
    assert "Restored native provider instance ID differs" in script
    assert "Restored native provider configuration fields differ" in script
    assert "-RequireModelAutoloadReady:$RequireModelAutoloadReady" in script
    assert script.count("-RequireModelAutoloadReady") >= 4
    existing_loaded = script[script.index("'existing-loaded' {") :]
    assert "-RequireModelAutoloadReady" not in existing_loaded.split("}", 1)[0]
    assert "-AllowWarmupDegraded" in existing_loaded.split("}", 1)[0]
    assert '[string]$CampaignId = \'context-autoload-alignment-v1\'' in script
    assert '"runs\\$CampaignId\\$Phase"' in script


def test_prepermission_campaign_holds_one_16k_provider_state_for_both_arms():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_prepermission_noop_campaign.ps1"
    ).read_text(encoding="utf-8")

    assert "Assert-SoleTarget 8192 'campaign start'" in script
    assert "context_length = 16384" in script
    assert "ExpectedInitialLoadedContextTokens 16384" in script
    assert "ExpectedFinalLoadedContextTokens 16384" in script
    assert script.count("Invoke-NativeLoad $campaignConfig") == 1
    assert "Invoke-ProbeArm 'baseline'" in script
    assert "Invoke-ProbeArm 'candidate'" in script
    assert "finally {" in script
    assert "Invoke-NativeLoad $original.native.config" in script
    assert "Assert-NativeConfigEqual $original.native.config" in script
    assert "Refusing to unload because an unexpected model is present" in script
    assert "$DevelopmentCaseSet" in script
    assert "$ValidationCaseSet" in script


def test_probe_has_disjoint_read_only_memory_case_sets():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_context_autoload_probe.ps1"
    ).read_text(encoding="utf-8")

    assert "read-only-memory-development" in script
    assert "read-only-memory-validation" in script
    assert "recall_preference" in script
    assert "write_store" in script
    assert "recall_language_paraphrase" in script
    assert "write_store_paraphrase" in script


def test_probe_has_disjoint_explicit_empty_memory_case_sets():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_context_autoload_probe.ps1"
    ).read_text(encoding="utf-8")

    assert "explicit-memory-empty-development" in script
    assert "explicit-memory-empty-validation" in script
    assert "empty_database" in script
    assert "negative_general_knowledge" in script
    assert "empty_shell_paraphrase" in script
    assert "negative_write_mutation" in script


def test_probe_has_frozen_memory_tool_budget_v3_case_sets():
    script = (
        Path(__file__).parents[1] / "scripts" / "run_context_autoload_probe.ps1"
    ).read_text(encoding="utf-8")

    assert "memory-tool-budget-v3-development" in script
    assert "memory-tool-budget-v3-validation" in script
    for item_id in (
        "recall_terminal",
        "ambiguous_schedule",
        "recall_issue_tracker",
        "ambiguous_preference",
    ):
        assert item_id in script

    wrapper = (
        Path(__file__).parents[1] / "scripts" / "run_prepermission_noop_campaign.ps1"
    ).read_text(encoding="utf-8")
    assert "memory-tool-budget-v3-development" in wrapper
    assert "memory-tool-budget-v3-validation" in wrapper
