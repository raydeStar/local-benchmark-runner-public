from __future__ import annotations

import json
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalProviderConfig
from benchrun.util import merged_environment


@dataclass
class CompletionRequest:
    item_id: str
    prompt: str


@dataclass
class CompletionResponse:
    text: str | None
    latency_ms: int
    usage: dict[str, Any] = field(default_factory=dict)
    raw_response: dict[str, Any] | None = None
    runtime_error: str | None = None


class EvalProvider:
    def __init__(
        self,
        name: str,
        config: EvalProviderConfig,
        environment: dict[str, str] | None = None,
    ) -> None:
        self.name = name
        self.config = config
        self.environment = environment if environment is not None else merged_environment()

    @property
    def provider_name(self) -> str:
        return self.config.type

    @property
    def model_id(self) -> str | None:
        return self.config.model

    def unavailable_reason(self) -> str | None:
        return None

    def capabilities(self) -> dict[str, Any]:
        return {
            "provider_name": self.provider_name,
            "model_id": self.model_id,
            "quantization": self.config.quantization,
            "base_url": self.config.base_url,
            "supports_json": self.config.supports_json,
            "supports_tools": self.config.supports_tools,
            "supports_seed": self.config.supports_seed,
            "supports_reasoning_effort": self.config.supports_reasoning_effort,
            "max_context_tokens": self.config.max_context_tokens,
            "reasoning_effort": self.config.reasoning_effort,
            "codex_cli_path": (
                self.config.codex_cli_path if self.provider_name == "codex_cli" else None
            ),
        }

    def runtime_metadata(self) -> dict[str, Any]:
        return {}

    def runtime_metadata_error(self, metadata: dict[str, Any]) -> str | None:
        return None

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        raise NotImplementedError

    def estimate_cost(self, usage: dict[str, Any]) -> float | None:
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
        if prompt_tokens is None or completion_tokens is None:
            return 0.0 if self.provider_name in {"local", "mock"} else None
        input_cost = self.config.input_cost_per_million
        output_cost = self.config.output_cost_per_million
        if input_cost is None or output_cost is None:
            return 0.0 if self.provider_name in {"local", "mock"} else None
        return (float(prompt_tokens) / 1_000_000 * input_cost) + (
            float(completion_tokens) / 1_000_000 * output_cost
        )


class MockProvider(EvalProvider):
    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        started = time.perf_counter()
        text = self.config.responses.get(request.item_id)
        if text is None:
            text = self.config.responses.get(request.prompt, "")
        return CompletionResponse(
            text=text,
            latency_ms=int((time.perf_counter() - started) * 1000),
            usage={"prompt_tokens": len(request.prompt.split()), "completion_tokens": len(text.split()), "total_tokens": len(request.prompt.split()) + len(text.split())},
            raw_response={"mock": True, "item_id": request.item_id},
        )


class LocalOpenAIProvider(EvalProvider):
    def unavailable_reason(self) -> str | None:
        if not self.config.base_url:
            return "Local provider requires base_url."
        if not self.config.model:
            return "Local provider requires model."
        return None

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        started = time.perf_counter()
        try:
            payload = {
                "model": self.config.model,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "messages": [
                    {"role": "system", "content": self.config.system_prompt},
                    {"role": "user", "content": request.prompt},
                ],
            }
            if self.config.supports_seed and self.config.seed is not None:
                payload["seed"] = self.config.seed
            http_request = urllib.request.Request(
                f"{self.config.base_url.rstrip('/')}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(http_request, timeout=self.config.timeout_seconds) as response:
                raw = json.loads(response.read().decode("utf-8"))
            text = _extract_text(raw)
            latency_ms = int((time.perf_counter() - started) * 1000)
            usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
            return CompletionResponse(text=text, latency_ms=latency_ms, usage=usage, raw_response=raw)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return _error_response(started, f"HTTP {exc.code}: {body}")
        except Exception as exc:
            return _error_response(started, f"{type(exc).__name__}: {exc}")

    def runtime_metadata(self) -> dict[str, Any]:
        if not self.config.base_url:
            return {"available": False, "error": "base_url is not configured"}
        try:
            request = urllib.request.Request(
                f"{self.config.base_url.rstrip('/')}/models",
                headers={"Accept": "application/json"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=min(self.config.timeout_seconds, 10)) as response:
                payload = json.loads(response.read().decode("utf-8"))
            rows = payload.get("data") if isinstance(payload, dict) else None
            models = rows if isinstance(rows, list) else []
            loaded_ids = [str(row.get("id")) for row in models if isinstance(row, dict) and row.get("id")]
            selected = next(
                (row for row in models if isinstance(row, dict) and row.get("id") == self.model_id),
                None,
            )
            metadata = {
                "available": True,
                "requested_model": self.model_id,
                "requested_model_present": self.model_id in loaded_ids,
                "loaded_model_ids": loaded_ids,
                "selected_model": _scalar_metadata(selected),
            }
            metadata["lm_studio_native"] = self._lm_studio_native_metadata()
            return metadata
        except Exception as exc:
            return {"available": False, "error": f"{type(exc).__name__}: {exc}"}

    def runtime_metadata_error(self, metadata: dict[str, Any]) -> str | None:
        if not metadata.get("available"):
            return f"Could not verify local provider metadata: {metadata.get('error') or 'unknown error'}"
        if not metadata.get("requested_model_present"):
            return f"Requested model {self.model_id!r} is absent from the provider model list."
        native = metadata.get("lm_studio_native")
        if self.config.quantization:
            if not isinstance(native, dict) or not native.get("available"):
                return "Could not verify the requested LM Studio quantization from native metadata."
            if native.get("quantization_matches") is not True:
                return (
                    f"Requested quantization {self.config.quantization!r} does not match "
                    f"LM Studio metadata {native.get('actual_quantization')!r}."
                )
        return None

    def _lm_studio_native_metadata(self) -> dict[str, Any]:
        try:
            root = self.config.base_url.rstrip("/")
            if root.lower().endswith("/v1"):
                root = root[:-3]
            request = urllib.request.Request(
                f"{root}/api/v1/models",
                headers={"Accept": "application/json"},
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=min(self.config.timeout_seconds, 10)) as response:
                payload = json.loads(response.read().decode("utf-8"))
            rows = payload.get("models") if isinstance(payload, dict) else None
            models = rows if isinstance(rows, list) else []
            selected = next(
                (row for row in models if isinstance(row, dict) and row.get("key") == self.model_id),
                None,
            )
            quantization = selected.get("quantization") if isinstance(selected, dict) else None
            actual = quantization.get("name") if isinstance(quantization, dict) else None
            requested = self.config.quantization
            return {
                "available": True,
                "selected_model": _lm_studio_model_metadata(selected),
                "actual_quantization": actual,
                "requested_quantization": requested,
                "quantization_matches": (
                    str(actual).casefold() == str(requested).casefold()
                    if actual is not None and requested is not None
                    else None
                ),
            }
        except Exception as exc:
            return {"available": False, "error": f"{type(exc).__name__}: {exc}"}


class CodexCliProvider(EvalProvider):
    """Bounded hosted-model control through the locally authenticated Codex CLI.

    The CLI still supplies the transport, so this is labeled `codex_cli`, not a
    direct model API. It runs in a fresh empty read-only directory and rejects
    any JSONL event showing tool execution.
    """

    def unavailable_reason(self) -> str | None:
        if not self.config.model:
            return "codex_cli provider requires model."
        try:
            completed = subprocess.run(
                [self.config.codex_cli_path, "--version"],
                text=True,
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return f"codex_cli provider unavailable: {type(exc).__name__}: {exc}"
        if completed.returncode != 0:
            return f"codex_cli provider unavailable: {completed.stderr.strip()}"
        return None

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        reason = self.unavailable_reason()
        if reason:
            return CompletionResponse(text=None, latency_ms=0, runtime_error=reason)
        started = time.perf_counter()
        prompt = (
            "No tools, shell commands, web search, file access, or external actions are allowed. "
            "Return only the answer to the user request.\n\n"
            f"SYSTEM INSTRUCTION:\n{self.config.system_prompt}\n\n"
            f"USER REQUEST:\n{request.prompt}"
        )
        try:
            with tempfile.TemporaryDirectory(prefix="benchrun-codex-raw-") as temp_dir:
                output_path = Path(temp_dir) / "last-message.txt"
                command = [
                    self.config.codex_cli_path,
                    "exec",
                    "--ephemeral",
                    "--ignore-user-config",
                    "--ignore-rules",
                    "--sandbox",
                    "read-only",
                    "--skip-git-repo-check",
                    "--color",
                    "never",
                    "--json",
                    "--model",
                    str(self.config.model),
                    "-c",
                    f'model_reasoning_effort="{self.config.reasoning_effort}"',
                    "--output-last-message",
                    str(output_path),
                    "-",
                ]
                completed = subprocess.run(
                    command,
                    cwd=temp_dir,
                    input=prompt,
                    text=True,
                    encoding="utf-8",
                    capture_output=True,
                    timeout=self.config.timeout_seconds,
                    check=False,
                    env=self.environment,
                )
                latency_ms = int((time.perf_counter() - started) * 1000)
                events = _codex_jsonl_events(completed.stdout)
                tool_events = _codex_tool_events(events)
                if completed.returncode != 0:
                    return CompletionResponse(
                        text=None,
                        latency_ms=latency_ms,
                        runtime_error=(
                            f"Codex CLI exited {completed.returncode}: "
                            f"{completed.stderr.strip() or completed.stdout.strip()}"
                        ),
                    )
                if tool_events:
                    return CompletionResponse(
                        text=None,
                        latency_ms=latency_ms,
                        runtime_error="Raw Codex CLI control attempted tool use: " + ", ".join(tool_events),
                        raw_response={"events": events},
                    )
                text = output_path.read_text(encoding="utf-8-sig") if output_path.exists() else ""
                return CompletionResponse(
                    text=text.strip(),
                    latency_ms=latency_ms,
                    usage=_codex_usage(events),
                    raw_response={"events": events},
                )
        except subprocess.TimeoutExpired:
            return _error_response(started, f"Codex CLI timed out after {self.config.timeout_seconds}s")
        except Exception as exc:
            return _error_response(started, f"{type(exc).__name__}: {exc}")

    def runtime_metadata(self) -> dict[str, Any]:
        reason = self.unavailable_reason()
        return {
            "available": reason is None,
            "error": reason,
            "transport": "codex_cli",
            "model": self.config.model,
            "reasoning_effort": self.config.reasoning_effort,
            "sandbox": "read-only-empty-temp",
        }

    def runtime_metadata_error(self, metadata: dict[str, Any]) -> str | None:
        return None if metadata.get("available") else str(metadata.get("error") or "Codex CLI unavailable")

class OpenAICompatibleProvider(EvalProvider):
    def unavailable_reason(self) -> str | None:
        key = self.config.api_key_env
        if not key:
            return f"{self.provider_name} provider requires api_key_env in config."
        if not self.environment.get(key):
            return f"{self.provider_name} provider skipped because {key} is not set."
        if not self.config.model:
            return f"{self.provider_name} provider requires model."
        if not _openai_compatible_base_url(self.provider_name, self.config.base_url):
            return f"{self.provider_name} provider requires base_url."
        return None

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        reason = self.unavailable_reason()
        if reason:
            return CompletionResponse(text=None, latency_ms=0, runtime_error=reason)

        started = time.perf_counter()
        try:
            payload = {
                "model": self.config.model,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
                "messages": [
                    {"role": "system", "content": self.config.system_prompt},
                    {"role": "user", "content": request.prompt},
                ],
            }
            if self.config.supports_seed and self.config.seed is not None:
                payload["seed"] = self.config.seed
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.environment[str(self.config.api_key_env)]}",
                **self.config.extra_headers,
            }
            endpoint = _openai_compatible_base_url(self.provider_name, self.config.base_url)
            http_request = urllib.request.Request(
                f"{endpoint.rstrip('/')}/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(http_request, timeout=self.config.timeout_seconds) as response:
                raw = json.loads(response.read().decode("utf-8"))
            text = _extract_text(raw)
            latency_ms = int((time.perf_counter() - started) * 1000)
            usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
            return CompletionResponse(text=text, latency_ms=latency_ms, usage=usage, raw_response=raw)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return _error_response(started, f"HTTP {exc.code}: {body}")
        except Exception as exc:
            return _error_response(started, f"{type(exc).__name__}: {exc}")


class EnvConfiguredProvider(EvalProvider):
    def unavailable_reason(self) -> str | None:
        key = self.config.api_key_env
        if not key:
            return f"{self.provider_name} provider requires api_key_env in config."
        if not self.environment.get(key):
            return f"{self.provider_name} provider skipped because {key} is not set."
        if not self.config.model:
            return f"{self.provider_name} provider requires model."
        return f"{self.provider_name} provider transport is not implemented in this local runner yet."

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        reason = self.unavailable_reason() or "provider unavailable"
        return CompletionResponse(text=None, latency_ms=0, runtime_error=reason)


class AnthropicProvider(EvalProvider):
    def unavailable_reason(self) -> str | None:
        key = self.config.api_key_env
        if not key:
            return "anthropic provider requires api_key_env in config."
        if not self.environment.get(key):
            return f"anthropic provider skipped because {key} is not set."
        if not self.config.model:
            return "anthropic provider requires model."
        return None

    def run_completion(self, request: CompletionRequest) -> CompletionResponse:
        reason = self.unavailable_reason()
        if reason:
            return CompletionResponse(text=None, latency_ms=0, runtime_error=reason)

        started = time.perf_counter()
        try:
            payload = {
                "model": self.config.model,
                "max_tokens": self.config.max_tokens,
                "temperature": self.config.temperature,
                "system": self.config.system_prompt,
                "messages": [{"role": "user", "content": request.prompt}],
            }
            headers = {
                "Content-Type": "application/json",
                "x-api-key": self.environment[str(self.config.api_key_env)],
                "anthropic-version": self.config.extra_headers.get(
                    "anthropic-version",
                    "2023-06-01",
                ),
                **{
                    key: value
                    for key, value in self.config.extra_headers.items()
                    if key.lower() != "anthropic-version"
                },
            }
            endpoint = (self.config.base_url or "https://api.anthropic.com").rstrip("/")
            http_request = urllib.request.Request(
                f"{endpoint}/v1/messages",
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(http_request, timeout=self.config.timeout_seconds) as response:
                raw = json.loads(response.read().decode("utf-8"))
            latency_ms = int((time.perf_counter() - started) * 1000)
            return CompletionResponse(
                text=_extract_anthropic_text(raw),
                latency_ms=latency_ms,
                usage=_anthropic_usage(raw),
                raw_response=raw,
            )
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            return _error_response(started, f"HTTP {exc.code}: {body}")
        except Exception as exc:
            return _error_response(started, f"{type(exc).__name__}: {exc}")


def provider_from_config(
    name: str,
    config: EvalProviderConfig,
    cwd: Path | None = None,
    environment: dict[str, str] | None = None,
) -> EvalProvider:
    resolved_environment = environment if environment is not None else merged_environment(cwd)
    if config.type == "mock":
        return MockProvider(name, config, resolved_environment)
    if config.type == "local":
        return LocalOpenAIProvider(name, config, resolved_environment)
    if config.type == "codex_cli":
        return CodexCliProvider(name, config, resolved_environment)
    if config.type in {"openai", "openrouter", "google"}:
        return OpenAICompatibleProvider(name, config, resolved_environment)
    if config.type == "anthropic":
        return AnthropicProvider(name, config, resolved_environment)
    return EnvConfiguredProvider(name, config, resolved_environment)


def _codex_jsonl_events(value: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for line in value.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            events.append(row)
    return events


def _codex_tool_events(events: list[dict[str, Any]]) -> list[str]:
    found: list[str] = []
    for event in events:
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        item_type = str(item.get("type") or "").casefold()
        event_type = str(event.get("type") or "").casefold()
        combined = f"{event_type}:{item_type}"
        if any(token in combined for token in ("command", "tool", "mcp", "web_search", "file_")):
            found.append(combined)
    return sorted(set(found))


def _codex_usage(events: list[dict[str, Any]]) -> dict[str, Any]:
    for event in reversed(events):
        usage = event.get("usage")
        if isinstance(usage, dict):
            prompt = usage.get("input_tokens") or usage.get("prompt_tokens")
            completion = usage.get("output_tokens") or usage.get("completion_tokens")
            return {
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "total_tokens": usage.get("total_tokens")
                or ((prompt or 0) + (completion or 0)),
            }
    return {}


def _extract_text(response: dict[str, Any]) -> str:
    choices = response.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        parts = [
            str(part.get("text"))
            for part in content
            if isinstance(part, dict) and part.get("text") is not None
        ]
        return "\n".join(parts).strip()
    return str(content or "").strip()


def _scalar_metadata(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    return {
        str(key): item
        for key, item in value.items()
        if item is None or isinstance(item, (str, int, float, bool))
    }


def _lm_studio_model_metadata(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    result = _scalar_metadata(value) or {}
    for key in ("quantization", "capabilities", "loaded_instances", "variants"):
        nested = value.get(key)
        if isinstance(nested, (dict, list)):
            result[key] = nested
    return result


def _openai_compatible_base_url(provider_name: str, configured: str | None) -> str:
    if configured:
        return configured
    if provider_name == "openai":
        return "https://api.openai.com/v1"
    if provider_name == "openrouter":
        return "https://openrouter.ai/api/v1"
    if provider_name == "google":
        return "https://generativelanguage.googleapis.com/v1beta/openai"
    return ""


def _extract_anthropic_text(response: dict[str, Any]) -> str:
    content = response.get("content")
    if not isinstance(content, list):
        return ""
    parts = [
        str(block.get("text"))
        for block in content
        if isinstance(block, dict) and block.get("type") == "text" and block.get("text") is not None
    ]
    return "\n".join(parts).strip()


def _anthropic_usage(response: dict[str, Any]) -> dict[str, Any]:
    usage = response.get("usage") if isinstance(response.get("usage"), dict) else {}
    prompt_tokens = usage.get("input_tokens")
    completion_tokens = usage.get("output_tokens")
    normalized = dict(usage)
    if prompt_tokens is not None:
        normalized["prompt_tokens"] = prompt_tokens
    if completion_tokens is not None:
        normalized["completion_tokens"] = completion_tokens
    if prompt_tokens is not None and completion_tokens is not None:
        normalized["total_tokens"] = int(prompt_tokens) + int(completion_tokens)
    return normalized


def _error_response(started: float, message: str) -> CompletionResponse:
    return CompletionResponse(
        text=None,
        latency_ms=int((time.perf_counter() - started) * 1000),
        runtime_error=message,
    )
