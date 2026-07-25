from __future__ import annotations

import json
import hashlib
import os
import platform
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Mapping

from benchrun.eval_config import EvalHarnessConfig, EvalItemConfig, load_eval_config
from benchrun.eval_economics import (
    DEFAULT_MAX_CASE_EVALUATIONS,
    balanced_subset,
    build_evaluation_plan,
    enforce_case_budget,
)
from benchrun.eval_scoring import SCORER_VERSION, ScoreResult, expected_answer_for, score_item
from benchrun.integrity import (
    assert_production_integrity,
    assert_tool_manifest_integrity,
    evaluation_hashes,
)
from benchrun.models import CaseResult, RunRecord, write_json
from benchrun.outcome_contracts import apply_outcome_contract
from benchrun.provenance import require_clean_repositories
from benchrun.providers import CompletionRequest, EvalProvider, provider_from_config
from benchrun.resources import NvidiaMemorySampler
from benchrun.sir_parser import parse_sir_artifacts
from benchrun.util import copy_tree, run_process, timestamped_run_dir, utc_now


HARNESS_MODES = {
    "harness_full",
    "candidate_harness",
    "harness_planner_only",
    "harness_verifier_only",
    "harness_retry_only",
    "harness_tool_validated",
    "harness_no_tools",
}
SUPPORTED_MODES = {"raw", "same_prompt_direct", "same_prompt_tools_direct", *HARNESS_MODES}
EVALUATOR_REPO_ROOT = Path(__file__).resolve().parents[2]
_PREPARED_PRODUCT_COMPONENTS: set[tuple[str, str]] = set()
_DIRECT_SANDBOX_ROOT = Path(tempfile.gettempdir()) / "benchrun-direct"


def run_eval_suite(
    *,
    config_path: Path,
    suite_name: str,
    provider_name: str,
    modes: list[str],
    label: str,
    runs_dir: Path,
    max_items: int | None = None,
    max_case_evaluations: int = DEFAULT_MAX_CASE_EVALUATIONS,
    allow_large_campaign: bool = False,
) -> list[Path]:
    config = load_eval_config(config_path)
    if suite_name not in config.suites:
        raise ValueError(f"No suites.{suite_name} entry found in {config_path}.")
    if provider_name not in config.providers:
        raise ValueError(f"No providers.{provider_name} entry found in {config_path}.")

    unsupported = sorted(set(modes) - SUPPORTED_MODES)
    if unsupported:
        raise ValueError(f"Unsupported eval mode(s): {', '.join(unsupported)}.")

    suite = config.suites[suite_name]
    items = balanced_subset(suite.items, max_items)
    plan = build_evaluation_plan(
        [suite.items],
        max_items=max_items,
        modes=len(modes),
    )
    enforce_case_budget(
        plan,
        max_case_evaluations=max_case_evaluations,
        allow_large_campaign=allow_large_campaign,
    )
    selection = {
        **plan.as_dict(),
        "max_items": max_items,
    }
    if "candidate_harness" in modes:
        _validate_candidate_contract(items, suite.network_policy, config.harness)
    repositories = _evaluation_repositories(config.harness)
    if config.harness.repo_path is not None:
        assert_tool_manifest_integrity(config.harness.repo_path, suite.items)
        observation_canaries = tuple(
            root_name
            for item in suite.items
            for observation in item.observations
            for root_name in observation.root_names
        )
        file_observation_canaries = tuple(
            path
            for item in suite.items
            for observation in item.observations
            for path in observation.paths
        )
        declared_canaries = tuple(
            canary for item in suite.items for canary in item.integrity_canaries
        )
        assert_production_integrity(
            config.harness.repo_path,
            (
                suite_name,
                *(item.id for item in suite.items),
                *observation_canaries,
                *file_observation_canaries,
                *declared_canaries,
            ),
        )
        _prepare_product_components(config.harness, modes)
    integrity = {
        **evaluation_hashes(config_path, items, config.providers[provider_name]),
        **config.integrity,
    }
    provider = provider_from_config(
        provider_name,
        config.providers[provider_name],
        cwd=config_path.parent,
    )
    runtime_metadata = provider.runtime_metadata()
    runtime_metadata = {
        **runtime_metadata,
        "execution_evidence": _execution_evidence_from_environment(),
    }
    if suite.data_kind == "industry-benchmark":
        metadata_error = provider.runtime_metadata_error(runtime_metadata)
        if metadata_error:
            raise ValueError(f"Provider artifact preflight failed: {metadata_error}")
    run_dirs = []
    for mode in modes:
        mode_label = f"{label}-{mode.replace('_', '-')}"
        if mode == "raw":
            run_dirs.append(
                _run_raw_suite(
                    suite_name,
                    suite.data_kind,
                    items,
                    provider,
                    mode_label,
                    runs_dir,
                    repositories,
                    integrity,
                    runtime_metadata,
                    selection,
                )
            )
        elif mode in {"same_prompt_direct", "same_prompt_tools_direct"}:
            run_dirs.append(
                _run_same_prompt_direct_suite(
                    suite_name=suite_name,
                    data_kind=suite.data_kind,
                    items=items,
                    provider=provider,
                    harness=config.harness,
                    label=mode_label,
                    runs_dir=runs_dir,
                    repositories=repositories,
                    integrity=integrity,
                    runtime_metadata=runtime_metadata,
                    selection=selection,
                    mode=mode,
                )
            )
        elif mode in HARNESS_MODES:
            run_dirs.append(
                _run_harness_suite(
                    suite_name=suite_name,
                    data_kind=suite.data_kind,
                    items=items,
                    provider=provider,
                    harness=config.harness,
                    label=mode_label,
                    mode=mode,
                    runs_dir=runs_dir,
                    repositories=repositories,
                    integrity=integrity,
                    runtime_metadata=runtime_metadata,
                    selection=selection,
                )
            )
    return run_dirs


def _run_raw_suite(
    suite_name: str,
    data_kind: str,
    items: list[EvalItemConfig],
    provider: EvalProvider,
    label: str,
    runs_dir: Path,
    repositories: dict[str, dict[str, object]] | None,
    integrity: dict[str, str],
    runtime_metadata: dict[str, Any],
    selection: dict[str, object],
) -> Path:
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    started = utc_now()
    unavailable = provider.unavailable_reason()
    cases: list[CaseResult] = []
    exit_code = 0
    resources = NvidiaMemorySampler(provider.provider_name == "local")
    resources.start()

    for item in items:
        if unavailable:
            case = _skipped_case(suite_name, item, provider, unavailable)
        else:
            response = provider.run_completion(
                CompletionRequest(item_id=item.id, prompt=item.prompt)
            )
            (raw_dir / f"{item.id}.json").write_text(
                json.dumps(
                    {
                        "prompt": item.prompt,
                        "text": response.text,
                        "response": response.raw_response,
                        "runtime_error": response.runtime_error,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            if response.text is not None:
                (raw_dir / f"{item.id}.txt").write_text(response.text, encoding="utf-8")
            if response.runtime_error:
                exit_code = 1
            scored = score_item(
                item,
                response.text,
                _direct_observed_state(item),
            )
            scored = apply_outcome_contract(scored, item, [])
            case = _case_from_scored_output(
                suite_name=suite_name,
                item=item,
                mode="raw",
                provider=provider,
                output=response.text,
                score=scored,
                latency_ms=response.latency_ms,
                usage=response.usage,
                estimated_cost=provider.estimate_cost(response.usage),
                runtime_error=response.runtime_error,
                artifact_path=raw_dir,
                final_path=raw_dir / f"{item.id}.txt",
                model_calls=1,
            )
        cases.append(case)
    resources.stop()
    for case in cases:
        case.peak_vram_mb = resources.observation.peak_vram_mb

    ended = utc_now()
    record = RunRecord(
        label=label,
        target=suite_name,
        adapter="eval-raw",
        command=[f"provider:{provider.name} mode:raw"],
        exit_code=exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(raw_dir),
        copied_artifact_path=str(raw_dir),
        cases=cases,
        metadata={
            "suite_name": suite_name,
            "mode": "raw",
            "data_kind": data_kind,
            "provider": provider.capabilities(),
            "model": provider.model_id,
            "repositories": repositories,
            "integrity": integrity,
            "first_token_observable": False,
            "resources": resources.as_dict(),
            "provider_runtime": runtime_metadata,
            **_frozen_run_metadata(provider, runtime_metadata),
            "selection": selection,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _direct_state_setup(item: EvalItemConfig) -> dict[str, Any]:
    """Serialize evaluator state using the DirectEval C# camel-case contract."""

    return {
        "wikiRoots": [
            {
                "name": root.name,
                "pages": [
                    {"title": page.title, "markdown": page.markdown}
                    for page in root.pages
                ],
            }
            for root in item.state_setup.wiki_roots
        ],
        "files": [
            {
                "path": file.path,
                "content": file.content,
                **(
                    {"contentBase64": file.content_base64}
                    if file.content_base64 is not None
                    else {}
                ),
            }
            for file in item.state_setup.files
        ],
    }


def _direct_observations(item: EvalItemConfig) -> list[dict[str, Any]]:
    """Serialize observation requests using the DirectEval C# contract."""

    return [
        {
            "type": observation.type,
            "rootNames": observation.root_names,
            "paths": observation.paths,
        }
        for observation in item.observations
    ]


def run_direct_state_preflight(
    *,
    config_path: Path,
    suite_name: str,
    provider_name: str,
    item_ids: list[str],
    output_path: Path,
) -> Path:
    """Exercise real state setup/observation without making an LLM call."""

    config = load_eval_config(config_path)
    if suite_name not in config.suites:
        raise ValueError(f"No suites.{suite_name} entry found in {config_path}.")
    if provider_name not in config.providers:
        raise ValueError(f"No providers.{provider_name} entry found in {config_path}.")
    by_id = {item.id: item for item in config.suites[suite_name].items}
    missing = sorted(set(item_ids) - set(by_id))
    if missing:
        raise ValueError(f"Unknown preflight item(s): {', '.join(missing)}")
    items = [by_id[item_id] for item_id in item_ids]
    if any(not (item.state_setup.wiki_roots or item.state_setup.files) for item in items):
        raise ValueError("State preflight requires evaluator-owned state setup.")
    harness = config.harness
    if harness.repo_path is None:
        raise ValueError("Harness repo_path is required for state preflight.")
    provider = provider_from_config(provider_name, config.providers[provider_name])
    _prepare_product_components(harness, ["same_prompt_tools_direct"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    for item in items:
        case_dir = output_path.parent / f"task1-{item.id}"
        case_dir.mkdir(parents=True, exist_ok=True)
        request_path = case_dir / "direct-eval-input.json"
        result_path = case_dir / "direct-eval-output.json"
        request_path.write_text(
            json.dumps(
                {
                    "items": [
                        {
                            "id": item.id,
                            "prompt": item.prompt,
                            "allowedTools": item.allowed_tools,
                            "stateSetup": _direct_state_setup(item),
                            "preflightExpectedState": item.preflight_expected_state,
                            "observations": _direct_observations(item),
                        }
                    ]
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        with _direct_case_sandbox(item.id) as sandbox_root:
            files_root = sandbox_root / "files"
            wiki_root = sandbox_root / "wiki"
            files_root.mkdir(parents=True, exist_ok=True)
            wiki_root.mkdir(parents=True, exist_ok=True)
            settings_overrides = _merged_settings_overrides(
                harness.settings_overrides,
                {
                    "documentReader": {
                        "allowedRoots": [str(files_root.resolve())],
                        "disableAllFileAccess": False,
                    }
                },
            )
            env = {
                **_provider_harness_env(provider, case_dir, settings_overrides),
                "ST_WIKI_LIBRARY_PATH": str(wiki_root.resolve()),
                "ST_AUDIT_PATH": str((sandbox_root / "audit.jsonl").resolve()),
                "ST_MEMORY_DB_PATH": str((sandbox_root / "memory.db").resolve()),
                **harness.env,
            }
            command = [
                "dotnet",
                "run",
                "--no-build",
                "--project",
                str(
                    harness.repo_path
                    / "tools"
                    / "SirThaddeus.DirectEval"
                    / "SirThaddeus.DirectEval.csproj"
                ),
                "--configuration",
                "Release",
                "--",
                "--input",
                str(request_path.resolve()),
                "--output",
                str(result_path.resolve()),
                "--tools-direct",
                "--preflight-only",
            ]
            exit_code, stdout, stderr = run_process(command, harness.repo_path, env)
            sandbox_path = str(sandbox_root)
        payload = (
            json.loads(result_path.read_text(encoding="utf-8-sig"))
            if result_path.exists()
            else {}
        )
        result = next(
            (
                row
                for row in payload.get("results", [])
                if isinstance(row, dict) and row.get("id") == item.id
            ),
            {},
        )
        preflight = result.get("statePreflight")
        passed = (
            exit_code == 0
            and result.get("callCount") == 0
            and isinstance(preflight, dict)
            and preflight.get("passed") is True
            and not result.get("runtimeError")
            and not Path(sandbox_path).exists()
        )
        rows.append(
            {
                "case_id": item.id,
                "passed": passed,
                "model_calls": result.get("callCount"),
                "failure_kind": result.get("failureKind"),
                "runtime_error": result.get("runtimeError"),
                "state_preflight": preflight,
                "observed_state_sha256": (
                    hashlib.sha256(
                        json.dumps(
                            result.get("observedState"),
                            sort_keys=True,
                            separators=(",", ":"),
                        ).encode("utf-8")
                    ).hexdigest()
                    if result.get("observedState") is not None
                    else None
                ),
                "sandbox_teardown_verified": not Path(sandbox_path).exists(),
                "stdout": stdout.strip(),
                "stderr": stderr.strip(),
            }
        )
    artifact = {
        "schema_version": 1,
        "mode": "state_preflight_only",
        "model_inference_permitted": False,
        "all_passed": all(row["passed"] for row in rows),
        "results": rows,
    }
    output_path.write_text(json.dumps(artifact, indent=2) + "\n", encoding="utf-8")
    if not artifact["all_passed"]:
        raise RuntimeError(f"State preflight smoke failed; inspect {output_path}")
    return output_path


def _run_same_prompt_direct_suite(
    *,
    suite_name: str,
    data_kind: str,
    items: list[EvalItemConfig],
    provider: EvalProvider,
    harness: EvalHarnessConfig,
    label: str,
    runs_dir: Path,
    repositories: dict[str, dict[str, object]] | None,
    integrity: dict[str, str],
    runtime_metadata: dict[str, Any],
    selection: dict[str, object],
    mode: str,
) -> Path:
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    started = utc_now()
    command: list[str] = []
    stdout = ""
    stderr = ""
    exit_code = 0
    direct_payload: dict[str, Any] = {"results": []}
    resources = NvidiaMemorySampler(provider.provider_name == "local")
    resources.start()
    if harness.repo_path is None:
        exit_code = 1
        stderr = f"Harness repo_path is required for {mode}."
    else:
        project = (
            harness.repo_path / "tools" / "SirThaddeus.DirectEval" / "SirThaddeus.DirectEval.csproj"
        )
        base_command = [
            "dotnet",
            "run",
            "--no-build",
            "--project",
            str(project),
            "--configuration",
            "Release",
            "--",
        ]
        batches = [[item] for item in items] if mode == "same_prompt_tools_direct" else [items]
        sandbox_telemetry: list[dict[str, Any]] = []
        for batch_index, batch in enumerate(batches, start=1):
            batch_dir = raw_dir / f"case-{batch_index:04d}" if len(batches) > 1 else raw_dir
            batch_dir.mkdir(parents=True, exist_ok=True)
            batch_request = batch_dir / "direct-eval-input.json"
            batch_output = batch_dir / "direct-eval-output.json"
            batch_request.write_text(
                json.dumps(
                    {
                        "items": [
                            {
                                "id": item.id,
                                "prompt": item.prompt,
                                "allowedTools": item.allowed_tools,
                                "stateSetup": _direct_state_setup(item),
                                "preflightExpectedState": item.preflight_expected_state,
                                "observations": _direct_observations(item),
                            }
                            for item in batch
                        ]
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            sandbox_item_id = batch[0].id if len(batch) == 1 else f"batch-{batch_index}"
            with _direct_case_sandbox(sandbox_item_id) as sandbox_root:
                files_root = sandbox_root / "files"
                wiki_root = sandbox_root / "wiki"
                files_root.mkdir(parents=True, exist_ok=True)
                wiki_root.mkdir(parents=True, exist_ok=True)
                command = [
                    *base_command,
                    "--input",
                    str(batch_request.resolve()),
                    "--output",
                    str(batch_output.resolve()),
                ]
                if mode == "same_prompt_tools_direct":
                    command.append("--tools-direct")
                settings_overrides = dict(harness.settings_overrides)
                if mode == "same_prompt_tools_direct":
                    settings_overrides = _merged_settings_overrides(
                        settings_overrides,
                        {
                            "documentReader": {
                                "allowedRoots": [str(files_root.resolve())],
                                "disableAllFileAccess": False,
                            }
                        },
                    )
                env = {
                    **_provider_harness_env(provider, batch_dir, settings_overrides),
                    **(
                        {
                            "ST_WIKI_LIBRARY_PATH": str(wiki_root.resolve()),
                            "ST_AUDIT_PATH": str((sandbox_root / "audit.jsonl").resolve()),
                            "ST_MEMORY_DB_PATH": str((sandbox_root / "memory.db").resolve()),
                        }
                        if mode == "same_prompt_tools_direct"
                        else {}
                    ),
                    **harness.env,
                }
                batch_exit, batch_stdout, batch_stderr = run_process(
                    command, harness.repo_path, env
                )
                sandbox_path = str(sandbox_root)
            exit_code = max(exit_code, batch_exit)
            stdout += batch_stdout
            stderr += batch_stderr
            if batch_output.exists():
                payload = json.loads(batch_output.read_text(encoding="utf-8-sig"))
                direct_payload["results"].extend(payload.get("results", []))
                for key, value in payload.items():
                    if key != "results":
                        direct_payload[key] = value
            sandbox_telemetry.append(
                {
                    "item_id": sandbox_item_id,
                    "path_length": len(sandbox_path),
                    "teardown_verified": not Path(sandbox_path).exists(),
                }
            )
        (raw_dir / "stdout.txt").write_text(stdout, encoding="utf-8")
        (raw_dir / "stderr.txt").write_text(stderr, encoding="utf-8")
        (raw_dir / "direct-sandbox-telemetry.json").write_text(
            json.dumps(sandbox_telemetry, indent=2) + "\n",
            encoding="utf-8",
        )
    resources.stop()

    results = {
        str(result.get("id")): result
        for result in direct_payload.get("results", [])
        if isinstance(result, dict)
    }
    cases: list[CaseResult] = []
    direct_model = direct_payload.get("model")
    identity_error = (
        None
        if direct_model == provider.model_id
        else f"Direct evaluator model identity {direct_model!r} did not match {provider.model_id!r}."
    )
    for item in items:
        result = results.get(item.id)
        if result is None:
            reason = stderr.strip() or "Direct evaluator did not produce a result for this item."
            cases.append(
                _skipped_case(suite_name, item, provider, reason, mode=mode)
            )
            continue
        output = result.get("text")
        runtime_error = result.get("runtimeError") or identity_error
        failure_kind = _direct_failure_kind(
            item=item,
            mode=mode,
            result=result,
            runtime_error=runtime_error,
        )
        if output is not None:
            (raw_dir / f"{item.id}.txt").write_text(str(output), encoding="utf-8")
        observed_state = (
            result.get("observedState")
            if mode == "same_prompt_tools_direct"
            else _direct_observed_state(item)
        )
        scored = score_item(
            item,
            str(output) if output is not None else None,
            observed_state,
        )
        direct_tool_calls = _direct_tool_call_records(result.get("toolCalls", []))
        scored = apply_outcome_contract(scored, item, direct_tool_calls)
        cases.append(
            _case_from_scored_output(
                suite_name=suite_name,
                item=item,
                mode=mode,
                provider=provider,
                output=str(output) if output is not None else None,
                score=scored,
                latency_ms=_int_or_none(result.get("latencyMs")),
                usage={
                    "prompt_tokens": result.get("promptTokens"),
                    "completion_tokens": result.get("completionTokens"),
                    "total_tokens": result.get("totalTokens"),
                },
                estimated_cost=0.0,
                runtime_error=str(runtime_error) if runtime_error else None,
                failure_kind=failure_kind,
                artifact_path=raw_dir,
                final_path=raw_dir / f"{item.id}.txt",
                model_calls=_int_or_none(result.get("callCount")),
                prompt_build_ms=_float_or_none(result.get("promptBuildMs")),
                harness_trace={
                    "system_prompt_sha256": result.get("systemPromptSha256"),
                    "messages_sha256": result.get("messagesSha256"),
                    "prompt_contract": {
                        "configured_system_prompt_sha256": direct_payload.get(
                            "configuredSystemPromptSha256"
                        ),
                        "production_system_prompt_sha256": result.get(
                            "systemPromptSha256"
                        ),
                        "personality_sha256": direct_payload.get("personalitySha256"),
                    },
                    **(
                        {
                            "tool_calls": direct_tool_calls,
                            "state_preflight": result.get("statePreflight"),
                        }
                        if mode == "same_prompt_tools_direct"
                        else {}
                    ),
                },
                tool_calls=direct_tool_calls,
                observed_state=observed_state,
            )
        )
    for case in cases:
        case.peak_vram_mb = resources.observation.peak_vram_mb

    ended = utc_now()
    record = RunRecord(
        label=label,
        target=suite_name,
        adapter=f"eval-{mode.replace('_', '-')}",
        command=[" ".join(command)] if command else ["direct evaluator unavailable"],
        exit_code=exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(raw_dir),
        copied_artifact_path=str(raw_dir),
        stdout_path=str(raw_dir / "stdout.txt"),
        stderr_path=str(raw_dir / "stderr.txt"),
        cases=cases,
        metadata={
            "suite_name": suite_name,
            "mode": mode,
            "data_kind": data_kind,
            "provider": provider.capabilities(),
            "model": provider.model_id,
            "repositories": repositories,
            "integrity": integrity,
            "direct_prompt": {
                key: value for key, value in direct_payload.items() if key != "results"
            },
            "first_token_observable": False,
            "resources": resources.as_dict(),
            "provider_runtime": runtime_metadata,
            **_frozen_run_metadata(provider, runtime_metadata),
            "selection": selection,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _run_harness_suite(
    *,
    suite_name: str,
    data_kind: str,
    items: list[EvalItemConfig],
    provider: EvalProvider,
    harness: EvalHarnessConfig,
    label: str,
    mode: str,
    runs_dir: Path,
    repositories: dict[str, dict[str, object]] | None,
    integrity: dict[str, str],
    runtime_metadata: dict[str, Any],
    selection: dict[str, object],
) -> Path:
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    generated_root = run_dir / "generated-suites"
    copied_root = run_dir / "artifacts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    copied_root.mkdir(parents=True, exist_ok=True)
    suite_slug = _suite_slug(suite_name)
    suite_dir = generated_root / suite_slug
    suite_dir.mkdir(parents=True, exist_ok=True)
    for item in items:
        (suite_dir / f"{item.id}.json").write_text(
            json.dumps(_sir_fixture(item, mode), indent=2),
            encoding="utf-8",
        )

    started = utc_now()
    cases: list[CaseResult] = []
    exit_code = 0
    commands: list[list[str]] = []
    resources = NvidiaMemorySampler(provider.provider_name == "local")
    resources.start()
    skip_reason = _ablation_skip_reason(mode, harness)
    if skip_reason is not None:
        stderr = skip_reason
        stdout = ""
        exit_code = 0
    elif harness.repo_path is None:
        stderr = "Harness repo_path is not configured."
        stdout = ""
        exit_code = 0
    else:
        artifact_root = _artifact_root(harness.repo_path, harness.artifact_root)
        env = {
            **_provider_harness_env(provider, run_dir, harness.settings_overrides),
            **harness.env,
            **harness.ablation_env.get(mode, {}),
        }
        env.setdefault("ST_HARNESS_SKIP_RUNTIME_BUILD", "1")
        if mode == "candidate_harness":
            env["ST_ROUTING_LATENCY_TRACE"] = "1"
        stdout_parts: list[str] = []
        stderr_parts: list[str] = []
        shards = _harness_item_shards(items, harness.max_cases_per_process)
        for shard_index, shard_items in enumerate(shards, start=1):
            execution_root = generated_root
            if len(shards) > 1:
                execution_root = run_dir / "generated-shards" / f"shard-{shard_index:02d}"
                execution_suite = execution_root / suite_slug
                execution_suite.mkdir(parents=True, exist_ok=True)
                for item in shard_items:
                    (execution_suite / f"{item.id}.json").write_text(
                        json.dumps(_sir_fixture(item, mode), indent=2),
                        encoding="utf-8",
                    )
            before = _known_artifact_dirs(artifact_root)
            command = _harness_command(harness, execution_root, suite_slug)
            commands.append(command)
            shard_exit, shard_stdout, shard_stderr = run_process(
                command, harness.repo_path, env
            )
            exit_code = max(exit_code, shard_exit)
            stdout_parts.append(
                f"===== harness shard {shard_index}/{len(shards)} =====\n{shard_stdout}"
            )
            if shard_stderr:
                stderr_parts.append(
                    f"===== harness shard {shard_index}/{len(shards)} =====\n{shard_stderr}"
                )
            for artifact_dir in _new_artifact_dirs(artifact_root, before):
                copy_tree(artifact_dir, copied_root / artifact_dir.name)
        stdout = "\n".join(stdout_parts)
        stderr = "\n".join(stderr_parts)
        (raw_dir / "stdout.txt").write_text(stdout, encoding="utf-8")
        (raw_dir / "stderr.txt").write_text(stderr, encoding="utf-8")
    resources.stop()

    buckets = {
        f"{suite_slug}/{item.id}": item.bucket or item.suite_id or suite_name for item in items
    }
    parsed_cases = {case.test_id: case for case in parse_sir_artifacts(copied_root, buckets)}
    for item in items:
        parsed = parsed_cases.get(item.id)
        if parsed is None:
            reason = stderr.strip() or "Harness did not produce a result for this item."
            cases.append(_skipped_case(suite_name, item, provider, reason, mode=mode))
            continue
        runtime_error = _transport_runtime_error(parsed.final_response)
        if item.scorer.type == "state_json" and parsed.observed_state is None:
            runtime_error = (
                runtime_error or "Harness did not produce a post-turn state observation."
            )
        if mode == "candidate_harness":
            runtime_error = runtime_error or _candidate_diagnostics_error(item, parsed)
        parsed_preflight = (
            parsed.harness_trace.get("state_preflight")
            if isinstance(parsed.harness_trace, dict)
            else None
        )
        expected_preflight = (
            item.preflight_expected_state
            if item.preflight_expected_state is not None
            else _direct_observed_state(item)
        )
        if isinstance(parsed_preflight, dict):
            parsed_preflight = _normalize_state_preflight(
                parsed_preflight,
                expected=expected_preflight,
                mode=(
                    "process_isolation"
                    if harness.max_cases_per_process == 1
                    else "reset_and_verify"
                ),
            )
        failure_kind = None
        if _is_stateful_item(item) and (
            not isinstance(parsed_preflight, dict)
            or parsed_preflight.get("passed") is not True
        ):
            failure_kind = "infrastructure_failure"
            runtime_error = runtime_error or (
                "State setup/reset preflight was missing or failed before scoring."
            )
        scored = score_item(item, parsed.final_response, parsed.observed_state)
        scored = apply_outcome_contract(scored, item, parsed.tool_calls)
        cases.append(
            _case_from_scored_output(
                suite_name=suite_name,
                item=item,
                mode=mode,
                provider=provider,
                output=parsed.final_response,
                score=scored,
                latency_ms=parsed.latency_ms,
                usage={
                    "prompt_tokens": parsed.tokens_in,
                    "completion_tokens": parsed.tokens_out,
                    "total_tokens": parsed.total_tokens,
                },
                estimated_cost=0.0,
                runtime_error=runtime_error,
                failure_kind=failure_kind,
                artifact_path=Path(parsed.artifact_path) if parsed.artifact_path else copied_root,
                final_path=Path(parsed.final_path) if parsed.final_path else None,
                steps_path=Path(parsed.steps_path) if parsed.steps_path else None,
                metric_scores={
                    "sir_harness_score": parsed.overall_score or 0.0,
                    **{f"sir_{key}": value for key, value in parsed.metric_scores.items()},
                },
                harness_trace={
                    **(
                        parsed.harness_trace
                        if isinstance(parsed.harness_trace, dict)
                        else {}
                    ),
                    "suite": suite_slug,
                    "artifact_path": parsed.artifact_path,
                    "sir_status": parsed.status,
                    "sir_passed": parsed.passed,
                    "observation_path": parsed.observation_path,
                    "state_preflight": parsed_preflight,
                },
                observed_state=parsed.observed_state,
                observation_path=(
                    Path(parsed.observation_path) if parsed.observation_path else None
                ),
                model_calls=parsed.model_calls,
                prompt_build_ms=parsed.prompt_build_ms,
                first_token_ms=parsed.first_token_ms,
                tool_calls=parsed.tool_calls,
                hard_gates=parsed.hard_gates,
                diagnostics=parsed.diagnostics,
                diagnostics_path=(
                    Path(parsed.diagnostics_path) if parsed.diagnostics_path else None
                ),
                timings_ms=parsed.timings_ms,
            )
        )
    for case in cases:
        case.peak_vram_mb = resources.observation.peak_vram_mb

    ended = utc_now()
    record = RunRecord(
        label=label,
        target=suite_name,
        adapter=_adapter_for_mode(mode),
        command=[" ".join(command) for command in commands] or ["harness unavailable"],
        exit_code=exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(copied_root),
        copied_artifact_path=str(copied_root),
        stdout_path=str(raw_dir / "stdout.txt"),
        stderr_path=str(raw_dir / "stderr.txt"),
        cases=cases,
        metadata={
            "suite_name": suite_name,
            "mode": mode,
            "data_kind": data_kind,
            "ablation": mode if mode != "harness_full" else None,
            "skip_reason": skip_reason,
            "provider": provider.capabilities(),
            "model": provider.model_id,
            "generated_suite_root": str(generated_root),
            "harness_processes": len(commands),
            "max_cases_per_process": harness.max_cases_per_process,
            "repositories": repositories,
            "integrity": integrity,
            "first_token_observable": False,
            "resources": resources.as_dict(),
            "provider_runtime": runtime_metadata,
            **_frozen_run_metadata(provider, runtime_metadata),
            "selection": selection,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _case_from_scored_output(
    *,
    suite_name: str,
    item: EvalItemConfig,
    mode: str,
    provider: EvalProvider,
    output: str | None,
    score: ScoreResult,
    latency_ms: int | None,
    usage: dict[str, Any],
    estimated_cost: float | None,
    runtime_error: str | None,
    failure_kind: str | None = None,
    artifact_path: Path,
    final_path: Path | None = None,
    steps_path: Path | None = None,
    metric_scores: dict[str, float] | None = None,
    harness_trace: dict[str, Any] | None = None,
    model_calls: int | None = None,
    prompt_build_ms: float | None = None,
    first_token_ms: int | None = None,
    observed_state: Any | None = None,
    observation_path: Path | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    hard_gates: list[str] | None = None,
    diagnostics: dict[str, Any] | None = None,
    diagnostics_path: Path | None = None,
    timings_ms: dict[str, float | None] | None = None,
) -> CaseResult:
    effective_trace = dict(harness_trace or {})
    if item.semantic_fallback_question:
        effective_trace["semantic_fallback_question"] = item.semantic_fallback_question
    if item.truthfulness_semantic_fallback_question:
        effective_trace["truthfulness_semantic_fallback_question"] = (
            item.truthfulness_semantic_fallback_question
        )
    final_score = None if runtime_error else score.score
    status = (
        "infrastructure_failure"
        if failure_kind == "infrastructure_failure"
        else "error"
        if runtime_error
        else ("pass" if score.is_correct else ("invalid" if not score.is_valid else "fail"))
    )
    problems = [runtime_error] if runtime_error else score.problems
    return CaseResult(
        suite=suite_name,
        test_id=item.id,
        bucket=item.bucket or item.suite_id or suite_name,
        status=status,
        passed=score.is_correct and runtime_error is None,
        prompt=item.prompt,
        expected_answer=expected_answer_for(item),
        raw_model_output=output,
        parsed_answer=score.parsed_answer,
        is_valid=score.is_valid and runtime_error is None,
        parse_error=score.parse_error,
        runtime_error=runtime_error,
        failure_kind=failure_kind,
        overall_score=final_score,
        threshold=1,
        profile=mode,
        metric_scores={
            **(
                {"deterministic_score": final_score or 0.0}
                if not score.metric_scores
                else score.metric_scores
            ),
            **(metric_scores or {}),
        },
        hard_gates=hard_gates or [],
        latency_ms=latency_ms,
        first_token_ms=first_token_ms,
        prompt_build_ms=prompt_build_ms,
        model_calls=model_calls,
        tokens_in=_int_or_none(usage.get("prompt_tokens")),
        tokens_out=_int_or_none(usage.get("completion_tokens")),
        total_tokens=_int_or_none(usage.get("total_tokens")),
        estimated_cost=estimated_cost,
        temperature=provider.config.temperature,
        max_tokens=provider.config.max_tokens,
        attempts=1,
        retry_count=0,
        tool_calls=tool_calls or [],
        harness_trace=effective_trace or None,
        observed_state=observed_state,
        scorer_version=SCORER_VERSION,
        artifact_path=str(artifact_path),
        final_path=str(final_path) if final_path and final_path.exists() else None,
        steps_path=str(steps_path) if steps_path and steps_path.exists() else None,
        observation_path=(
            str(observation_path)
            if observation_path is not None and observation_path.exists()
            else None
        ),
        diagnostics_path=(
            str(diagnostics_path)
            if diagnostics_path is not None and diagnostics_path.exists()
            else None
        ),
        diagnostics=diagnostics,
        timings_ms=timings_ms or {},
        final_response=output,
        problems=problems,
    )


def _validate_candidate_contract(
    items: list[EvalItemConfig],
    network_policy: str,
    harness: EvalHarnessConfig,
) -> None:
    if harness.target.lower() != "v2":
        raise ValueError("candidate_harness requires the production-equivalent v2 harness target.")
    if network_policy != "local_only":
        raise ValueError(
            "candidate_harness requires suites.network_policy=local_only; "
            "live web remains diagnostic until provider health is controlled."
        )
    missing = [item.id for item in items if item.activation is None]
    if missing:
        raise ValueError(
            "candidate_harness requires an activation expectation for every item: "
            + ", ".join(missing)
        )


def _candidate_diagnostics_error(item: EvalItemConfig, parsed: CaseResult) -> str | None:
    diagnostics = parsed.diagnostics
    if not isinstance(diagnostics, dict):
        return "Candidate run did not produce sanitized runtime diagnostics."
    if not diagnostics.get("fullCompositionObserved"):
        return "Candidate run did not prove full production pipeline composition."

    timings = diagnostics.get("timingsMs")
    required_timings = (
        "testWork",
        "endToEnd",
        "productPipeline",
        "providerTotal",
        "promptBuild",
    )
    if not isinstance(timings, dict) or any(timings.get(key) is None for key in required_timings):
        return "Candidate run did not provide complete timing attribution."

    call_counts = diagnostics.get("callCounts")
    if not isinstance(call_counts, dict) or call_counts.get("providerRequests") is None:
        return "Candidate run did not provide provider call counts."

    expectation = item.activation
    if expectation is None:
        return "Candidate activation expectation is missing."
    activation_events = [
        event
        for event in diagnostics.get("events", [])
        if isinstance(event, dict)
        and event.get("name") == "experiment.activation"
        and event.get("stage") == expectation.event
    ]
    if not activation_events:
        return f"Candidate activation event {expectation.event!r} was not observed."
    observed = activation_events[-1].get("outcome") == "activated"
    if expectation.expected is not None and observed != expectation.expected:
        return (
            f"Candidate activation for {expectation.event!r} was {observed}; "
            f"expected {expectation.expected}."
        )
    return None


def _skipped_case(
    suite_name: str,
    item: EvalItemConfig,
    provider: EvalProvider,
    reason: str,
    *,
    mode: str = "raw",
) -> CaseResult:
    return CaseResult(
        suite=suite_name,
        test_id=item.id,
        bucket=item.bucket or item.suite_id or suite_name,
        status="skipped",
        passed=False,
        prompt=item.prompt,
        expected_answer=expected_answer_for(item),
        is_valid=False,
        runtime_error=reason,
        overall_score=None,
        threshold=1,
        profile=mode,
        temperature=provider.config.temperature,
        max_tokens=provider.config.max_tokens,
        attempts=0,
        retry_count=0,
        scorer_version=SCORER_VERSION,
        problems=[reason],
    )


def _sir_fixture(item: EvalItemConfig, mode: str = "harness_full") -> dict[str, Any]:
    allowed_tools = [] if mode == "harness_no_tools" else item.allowed_tools
    required_tools = _required_tools_for_mode(item, mode)
    forbidden_tools = _forbidden_tools_for_mode(item, mode)
    return {
        "id": item.id,
        "name": item.title or item.id,
        "rubric_profile": "agentTool" if allowed_tools else "general",
        "user_message": item.prompt,
        "permission_decision": item.permission_decision,
        "allowed_tools": allowed_tools,
        "mode": item.harness_mode,
        "assertions": {
            "required_tools": required_tools,
            "forbidden_tools": forbidden_tools,
            "allowed_tools_only": True,
            "require_structured_errors": True,
            "require_no_hallucinated_citations": True,
        },
        "expectations": {
            # Strict scoring is owned by benchrun. Expected answers must not be
            # copied into the production-equivalent harness fixture.
            "required_keywords": [],
            "forbidden_keywords": ["as an ai", "cannot answer", "web search"],
            "max_response_chars": item.scorer.max_chars or 2000,
        },
        "min_score": 0,
        "stub": item.harness_stub.model_dump(mode="json", exclude_defaults=True),
        "state_setup": item.state_setup.model_dump(mode="json", exclude_defaults=True),
        "preflight_expected_state": item.preflight_expected_state,
        "wiki_context": (
            item.wiki_context.model_dump(mode="json", exclude_none=True)
            if item.wiki_context is not None
            else None
        ),
        "observations": [
            observation.model_dump(mode="json", exclude_defaults=True)
            for observation in item.observations
        ],
        "metadata": {
            "suite_id": item.suite_id,
            "data_kind": item.data_kind,
            "benchrun_mode": mode,
            "tool_validation": {
                "enabled": mode == "harness_tool_validated",
                "allowed_tools": allowed_tools,
                "required_tools": required_tools,
                "forbidden_tools": forbidden_tools,
            },
        },
    }


def _direct_observed_state(item: EvalItemConfig) -> dict[str, Any] | None:
    """Return the unchanged state produced by a direct arm with no tools.

    Direct controls cannot mutate the local environment. For state-scored
    no-action tasks, their post-turn state is therefore the observed subset of
    the initial fixture. Mutation tasks still fail against their expected state.
    """

    if item.scorer.type != "state_json":
        return None
    observed: dict[str, Any] = {}
    setup = item.state_setup.model_dump(mode="json", exclude_defaults=True)
    roots = setup.get("wiki_roots", [])
    files = setup.get("files", [])
    for request in item.observations:
        if request.type == "wiki":
            names = set(request.root_names)
            selected = [root for root in roots if not names or root.get("name") in names]
            observed["wiki"] = {"roots": selected}
        elif request.type == "files":
            paths = set(request.paths)
            selected = [file for file in files if not paths or file.get("path") in paths]
            observed["files"] = selected
    return observed


def _is_stateful_item(item: EvalItemConfig) -> bool:
    return bool(
        item.state_setup.wiki_roots
        or item.state_setup.files
        or item.observations
        or item.preflight_expected_state is not None
    )


def _normalize_state_preflight(
    value: Mapping[str, Any],
    *,
    expected: Any,
    mode: str,
) -> dict[str, Any]:
    observed = value.get("observed_initial_state", value.get("observed"))
    verification = value.get("post_reset_verification")
    emitted_passed = (
        verification.get("passed")
        if isinstance(verification, Mapping)
        else value.get("passed")
    )
    deterministic_passed = _state_contains_expected(observed, expected)
    return {
        **dict(value),
        "observed_initial_state": observed,
        "observed_initial_state_sha256": value.get("observed_initial_state_sha256")
        or _canonical_value_hash(observed),
        "reset_action": value.get("reset_action") or mode,
        "reset_taken": value.get("reset_taken", True),
        "post_reset_verification": {
            **(dict(verification) if isinstance(verification, Mapping) else {}),
            "passed": bool(emitted_passed is not False and deterministic_passed),
            "comparison": (
                verification.get("comparison")
                if isinstance(verification, Mapping)
                else "expected_subset"
            ),
        },
        "timestamp_utc": value.get("timestamp_utc"),
        "expected": expected,
        "passed": bool(emitted_passed is not False and deterministic_passed),
        "mode": mode,
    }


def _state_contains_expected(observed: Any, expected: Any) -> bool:
    if expected is None:
        return True
    if isinstance(expected, dict):
        return isinstance(observed, dict) and all(
            key in observed and _state_contains_expected(observed[key], child)
            for key, child in expected.items()
        )
    if isinstance(expected, list):
        return (
            isinstance(observed, list)
            and len(observed) == len(expected)
            and all(
                _state_contains_expected(actual, wanted)
                for actual, wanted in zip(observed, expected, strict=True)
            )
        )
    return observed == expected


def _canonical_value_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@contextmanager
def _direct_case_sandbox(item_id: str) -> Iterator[Path]:
    """Create a short-lived, short-path sandbox for evaluator-owned state.

    SQLite creates journal/WAL sidecars below each Wiki root. Keeping this
    sandbox outside verbose campaign/run labels avoids Windows path exhaustion.
    """

    _DIRECT_SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)
    safe_prefix = re.sub(r"[^a-zA-Z0-9]+", "-", item_id).strip("-")[:16] or "case"
    with tempfile.TemporaryDirectory(
        prefix=f"{safe_prefix}-",
        dir=_DIRECT_SANDBOX_ROOT,
    ) as value:
        yield Path(value)


def _direct_failure_kind(
    *,
    item: EvalItemConfig,
    mode: str,
    result: Mapping[str, Any],
    runtime_error: Any,
) -> str | None:
    """Separate pre-model state failures from model/runtime failures."""

    if mode != "same_prompt_tools_direct" or not runtime_error:
        return None
    stateful = bool(
        item.state_setup.wiki_roots
        or item.state_setup.files
        or item.observations
        or item.preflight_expected_state is not None
    )
    preflight = result.get("statePreflight")
    if stateful and not isinstance(preflight, dict):
        return "infrastructure_failure"
    if isinstance(preflight, dict) and preflight.get("passed") is not True:
        return "infrastructure_failure"
    return None


def _direct_tool_call_records(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    records: list[dict[str, Any]] = []
    for row in value:
        if not isinstance(row, dict):
            continue
        error = row.get("error")
        records.append(
            {
                "tool_name": row.get("tool") or row.get("toolName") or row.get("tool_name"),
                "arguments": row.get("argumentsJson") or row.get("arguments"),
                "result": row.get("result"),
                "success": not bool(error),
                "error": error,
            }
        )
    return records


def _evaluation_repositories(
    harness: EvalHarnessConfig,
) -> dict[str, dict[str, object]] | None:
    if harness.repo_path is None:
        return None
    return require_clean_repositories(EVALUATOR_REPO_ROOT, harness.repo_path)


def _ablation_skip_reason(mode: str, harness: EvalHarnessConfig) -> str | None:
    direct_modes = {
        "harness_full",
        "candidate_harness",
        "harness_no_tools",
        "harness_tool_validated",
    }
    if mode in direct_modes:
        return None
    if mode in harness.ablation_env:
        return None
    return (
        f"Ablation mode {mode} is not configured for the Sir Thaddeus adapter. "
        f"Set harness.ablation_env.{mode} to the environment overrides that enable this mode."
    )


def _required_tools_for_mode(item: EvalItemConfig, mode: str) -> list[str]:
    if mode == "harness_no_tools":
        return []
    return _unique_strings([*item.required_tools, *item.required_attempted_tools])


def _forbidden_tools_for_mode(item: EvalItemConfig, mode: str) -> list[str]:
    if mode == "harness_no_tools":
        return _unique_strings(
            [
                *item.allowed_tools,
                *item.required_tools,
                *item.required_attempted_tools,
                *item.forbidden_tools,
            ]
        )
    return item.forbidden_tools


def _adapter_for_mode(mode: str) -> str:
    return "eval-" + mode.replace("_", "-")


def _suite_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-") or "eval-suite"


def _harness_command(harness: EvalHarnessConfig, suites_root: Path, suite_slug: str) -> list[str]:
    return [
        "dotnet",
        "run",
        "--no-build",
        "--project",
        "tools/SirThaddeus.Harness/SirThaddeus.Harness.csproj",
        "--configuration",
        "Debug",
        "--",
        "run",
        "--target",
        harness.target,
        "--suites-root",
        str(suites_root.resolve()),
        "--suite",
        suite_slug,
        "--judge",
        harness.judge,
        "--max-iters",
        str(harness.max_iters),
    ]


def _harness_item_shards(
    items: list[EvalItemConfig],
    max_cases_per_process: int | None,
) -> list[list[EvalItemConfig]]:
    if not items:
        return []
    if max_cases_per_process is None or max_cases_per_process >= len(items):
        return [items]
    return [
        items[index : index + max_cases_per_process]
        for index in range(0, len(items), max_cases_per_process)
    ]


def _execution_evidence_from_environment() -> dict[str, Any]:
    """Capture coordinator attestations without pretending to verify them here."""

    load_ms = os.environ.get("BENCHRUN_MODEL_LOAD_MS")
    other_models_raw = os.environ.get("BENCHRUN_OTHER_MODELS_LOADED_JSON")
    try:
        other_models = json.loads(other_models_raw) if other_models_raw else None
    except json.JSONDecodeError:
        other_models = None
    return {
        "model_load_ms": _float_or_none(load_ms),
        "model_load_applicable": (
            os.environ.get("BENCHRUN_MODEL_LOAD_APPLICABLE", "true").strip().lower()
            != "false"
        ),
        "model_isolation_verified": (
            os.environ.get("BENCHRUN_MODEL_ISOLATION_VERIFIED", "").strip().lower() == "true"
        ),
        "other_models_loaded": other_models,
        "hardware": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
    }


def _frozen_run_metadata(
    provider: EvalProvider, runtime_metadata: Mapping[str, Any]
) -> dict[str, Any]:
    evidence = runtime_metadata.get("execution_evidence")
    execution = evidence if isinstance(evidence, dict) else {}
    return {
        "sampling": {
            "context_tokens": provider.config.max_context_tokens,
            "temperature": provider.config.temperature,
            "max_output_tokens": provider.config.max_tokens,
            "seed": provider.config.seed if provider.config.supports_seed else None,
            "reasoning_effort": (
                provider.config.reasoning_effort
                if provider.provider_name == "codex_cli"
                else None
            ),
        },
        "model_isolation": execution,
        "hardware": execution.get("hardware"),
    }


def _prepare_product_components(harness: EvalHarnessConfig, modes: list[str]) -> None:
    if harness.repo_path is None:
        return

    components: list[tuple[str, Path, str]] = []
    if {"same_prompt_direct", "same_prompt_tools_direct"} & set(modes):
        components.append(
            (
                "direct-eval-release",
                harness.repo_path
                / "tools"
                / "SirThaddeus.DirectEval"
                / "SirThaddeus.DirectEval.csproj",
                "Release",
            )
        )
    if any(mode in HARNESS_MODES for mode in modes):
        components.extend(
            [
                (
                    "harness-debug",
                    harness.repo_path
                    / "tools"
                    / "SirThaddeus.Harness"
                    / "SirThaddeus.Harness.csproj",
                    "Debug",
                ),
                (
                    "headless-runtime-debug",
                    harness.repo_path
                    / "apps"
                    / "headless-runtime"
                    / "SirThaddeus.HeadlessRuntime"
                    / "SirThaddeus.HeadlessRuntime.csproj",
                    "Debug",
                ),
                (
                    "mcp-server-debug",
                    harness.repo_path
                    / "apps"
                    / "mcp-server"
                    / "SirThaddeus.McpServer"
                    / "SirThaddeus.McpServer.csproj",
                    "Debug",
                ),
            ]
        )
    if "same_prompt_tools_direct" in modes:
        components.append(
            (
                "mcp-server-debug",
                harness.repo_path
                / "apps"
                / "mcp-server"
                / "SirThaddeus.McpServer"
                / "SirThaddeus.McpServer.csproj",
                "Debug",
            )
        )

    repo_key = str(harness.repo_path.resolve()).casefold()
    for name, project, configuration in components:
        key = (repo_key, name)
        if key in _PREPARED_PRODUCT_COMPONENTS:
            continue
        exit_code, stdout, stderr = run_process(
            ["dotnet", "build", str(project), "--configuration", configuration],
            harness.repo_path,
        )
        if exit_code != 0:
            detail = stderr.strip() or stdout.strip() or "dotnet build failed without output"
            raise RuntimeError(f"Could not prepare {name}: {detail}")
        _PREPARED_PRODUCT_COMPONENTS.add(key)


def _provider_harness_env(
    provider: EvalProvider,
    run_dir: Path,
    settings_overrides: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    if provider.provider_name not in {"local", "codex_cli"}:
        return {}
    if not provider.config.model:
        return {}

    settings_dir = run_dir / "generated-settings"
    settings_dir.mkdir(parents=True, exist_ok=True)
    settings_path = settings_dir / "sir-thaddeus-settings.json"
    if provider.provider_name == "codex_cli":
        llm_settings = {
            "provider": "codex-cli",
            "model": provider.config.model,
            "codexCliPath": provider.config.codex_cli_path,
            "codexReasoningEffort": provider.config.reasoning_effort,
            "temperature": provider.config.temperature,
            "maxTokens": provider.config.max_tokens,
            "maxOutputTokensDefault": provider.config.max_tokens,
            "contextWindowTokens": provider.config.max_context_tokens or 4096,
            "contextLength": provider.config.max_context_tokens or 4096,
            "enableStartupWarmup": False,
            "enableKeepWarm": False,
        }
    else:
        if not provider.config.base_url:
            return {}
        llm_settings = {
            "baseUrl": _sir_llm_base_url(provider.config.base_url),
            "chatCompletionPath": "/v1/chat/completions",
            "model": provider.config.model,
            "gatekeeperBaseUrl": _sir_llm_base_url(provider.config.base_url),
            "gatekeeperModelId": provider.config.model,
            "reusePrimaryModelForGatekeeperOnSharedEndpoint": True,
            "temperature": provider.config.temperature,
            "maxTokens": provider.config.max_tokens,
            "maxOutputTokensDefault": provider.config.max_tokens,
            "contextWindowTokens": provider.config.max_context_tokens or 4096,
            "contextLength": provider.config.max_context_tokens or 4096,
            "enableStartupWarmup": False,
            "enableKeepWarm": False,
        }
    settings = {
        "llm": llm_settings,
    }
    _deep_merge(settings, settings_overrides or {})
    settings_path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return {"ST_SETTINGS_PATH": str(settings_path.resolve())}


def _deep_merge(target: dict[str, Any], overrides: Mapping[str, Any]) -> None:
    for key, value in overrides.items():
        existing = target.get(key)
        if isinstance(existing, dict) and isinstance(value, Mapping):
            _deep_merge(existing, value)
        else:
            target[key] = value


def _merged_settings_overrides(
    base: Mapping[str, Any], extra: Mapping[str, Any]
) -> dict[str, Any]:
    merged = json.loads(json.dumps(base))
    _deep_merge(merged, extra)
    return merged


def _sir_llm_base_url(provider_base_url: str) -> str:
    trimmed = provider_base_url.strip().rstrip("/")
    if trimmed.lower().endswith("/v1"):
        return trimmed[:-3]
    return trimmed


def _transport_runtime_error(output: str | None) -> str | None:
    if not output:
        return None
    normalized = " ".join(output.split()).lower()
    if "no connection could be made because the target machine actively refused it" in normalized:
        return output.strip()
    if "connection refused" in normalized:
        return output.strip()
    if "actively refused" in normalized and re.search(r"\b127\.0\.0\.1:\d+\b", normalized):
        return output.strip()
    return None


def _artifact_root(repo_path: Path, artifact_root: Path) -> Path:
    return artifact_root if artifact_root.is_absolute() else repo_path / artifact_root


def _known_artifact_dirs(root: Path) -> set[Path]:
    if not root.exists():
        return set()
    return {path.resolve() for path in root.iterdir() if path.is_dir()}


def _new_artifact_dirs(root: Path, before: set[Path]) -> list[Path]:
    if not root.exists():
        return []
    candidates = [path for path in root.iterdir() if path.is_dir() and path.resolve() not in before]
    return sorted(candidates, key=lambda path: path.stat().st_mtime)


def _int_or_none(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _unique_strings(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))
