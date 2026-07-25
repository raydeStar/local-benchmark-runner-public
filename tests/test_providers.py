from __future__ import annotations

import json
import subprocess

import pytest

from benchrun.eval_config import EvalProviderConfig
from benchrun.providers import CompletionRequest, provider_from_config


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def test_openai_provider_skips_cleanly_when_env_missing(monkeypatch):
    monkeypatch.delenv("BENCHRUN_TEST_OPENAI_KEY", raising=False)
    provider = provider_from_config(
        "frontier",
        EvalProviderConfig(
            type="openai",
            api_key_env="BENCHRUN_TEST_OPENAI_KEY",
            model="gpt-frontier",
        ),
    )

    assert "BENCHRUN_TEST_OPENAI_KEY is not set" in provider.unavailable_reason()


@pytest.mark.parametrize("provider_type", ["openai", "openrouter", "google", "anthropic"])
def test_external_providers_skip_cleanly_when_env_missing(monkeypatch, provider_type):
    monkeypatch.delenv("BENCHRUN_TEST_MISSING_KEY", raising=False)
    provider = provider_from_config(
        provider_type,
        EvalProviderConfig(
            type=provider_type,
            api_key_env="BENCHRUN_TEST_MISSING_KEY",
            model="configured-model",
        ),
        environment={},
    )

    reason = provider.unavailable_reason()

    assert reason is not None
    assert "BENCHRUN_TEST_MISSING_KEY is not set" in reason


def test_openai_provider_uses_configured_env_key_and_captures_usage(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse(
            {
                "choices": [{"message": {"content": "Final answer: 4"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 3, "total_tokens": 13},
            }
        )

    monkeypatch.setenv("BENCHRUN_TEST_OPENAI_KEY", "test-secret")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "frontier",
        EvalProviderConfig(
            type="openai",
            api_key_env="BENCHRUN_TEST_OPENAI_KEY",
            model="gpt-frontier",
            temperature=0,
            max_tokens=32,
            input_cost_per_million=2.0,
            output_cost_per_million=8.0,
        ),
    )

    response = provider.run_completion(CompletionRequest(item_id="math", prompt="2+2?"))

    assert response.text == "Final answer: 4"
    assert response.usage["total_tokens"] == 13
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer test-secret"
    assert captured["payload"]["model"] == "gpt-frontier"
    assert provider.estimate_cost(response.usage) == (10 / 1_000_000 * 2.0) + (3 / 1_000_000 * 8.0)


def test_openrouter_provider_uses_default_openrouter_url(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        return _FakeResponse({"choices": [{"message": {"content": "A"}}], "usage": {}})

    monkeypatch.setenv("BENCHRUN_TEST_OPENROUTER_KEY", "test-secret")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "router",
        EvalProviderConfig(
            type="openrouter",
            api_key_env="BENCHRUN_TEST_OPENROUTER_KEY",
            model="provider/model",
        ),
    )

    response = provider.run_completion(CompletionRequest(item_id="mcq", prompt="Choose A."))

    assert response.text == "A"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"


def test_local_runtime_metadata_verifies_lm_studio_quantization(monkeypatch):
    def fake_urlopen(request, timeout):
        if request.full_url.endswith("/v1/models") and "/api/" not in request.full_url:
            return _FakeResponse({"data": [{"id": "liquid/lfm2.5-1.2b", "object": "model"}]})
        if request.full_url.endswith("/api/v1/models"):
            return _FakeResponse(
                {
                    "models": [
                        {
                            "key": "liquid/lfm2.5-1.2b",
                            "architecture": "lfm2",
                            "quantization": {"name": "Q4_K_M", "bits_per_weight": 4},
                            "loaded_instances": [],
                        }
                    ]
                }
            )
        raise AssertionError(request.full_url)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "local",
        EvalProviderConfig(
            type="local",
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        ),
    )

    metadata = provider.runtime_metadata()

    assert metadata["requested_model_present"] is True
    assert metadata["lm_studio_native"]["actual_quantization"] == "Q4_K_M"
    assert metadata["lm_studio_native"]["quantization_matches"] is True
    assert provider.runtime_metadata_error(metadata) is None


def test_local_runtime_metadata_rejects_wrong_quantization(monkeypatch):
    def fake_urlopen(request, timeout):
        if request.full_url.endswith("/v1/models") and "/api/" not in request.full_url:
            return _FakeResponse({"data": [{"id": "model"}]})
        return _FakeResponse(
            {"models": [{"key": "model", "quantization": {"name": "Q8_0"}}]}
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "local",
        EvalProviderConfig(
            type="local",
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="Q4_K_M",
        ),
    )

    error = provider.runtime_metadata_error(provider.runtime_metadata())

    assert error is not None
    assert "does not match" in error


def test_codex_cli_raw_control_uses_empty_read_only_transport(monkeypatch):
    captured = {}

    def fake_run(command, **kwargs):
        if command[-1] == "--version":
            return subprocess.CompletedProcess(command, 0, "codex 1.0", "")
        captured["command"] = command
        captured["cwd"] = kwargs["cwd"]
        captured["prompt"] = kwargs["input"]
        captured["encoding"] = kwargs["encoding"]
        output = command[command.index("--output-last-message") + 1]
        with open(output, "w", encoding="utf-8") as handle:
            handle.write("answer")
        stdout = "\n".join(
            [
                json.dumps({"type": "thread.started"}),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message"}}),
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {"input_tokens": 8, "output_tokens": 2, "total_tokens": 10},
                    }
                ),
            ]
        )
        return subprocess.CompletedProcess(command, 0, stdout, "")

    monkeypatch.setattr("benchrun.providers.subprocess.run", fake_run)
    provider = provider_from_config(
        "luna",
        EvalProviderConfig(type="codex_cli", model="gpt-luna", reasoning_effort="high"),
    )

    response = provider.run_completion(
        CompletionRequest(item_id="case", prompt="What is 7 × 9?")
    )

    assert response.text == "answer"
    assert response.usage["total_tokens"] == 10
    assert "--ignore-user-config" in captured["command"]
    assert captured["command"][captured["command"].index("--sandbox") + 1] == "read-only"
    assert "No tools" in captured["prompt"]
    assert "7 × 9" in captured["prompt"]
    assert captured["encoding"] == "utf-8"


def test_codex_cli_raw_control_rejects_tool_events(monkeypatch):
    def fake_run(command, **kwargs):
        if command[-1] == "--version":
            return subprocess.CompletedProcess(command, 0, "codex 1.0", "")
        output = command[command.index("--output-last-message") + 1]
        with open(output, "w", encoding="utf-8") as handle:
            handle.write("not admissible")
        event = json.dumps(
            {"type": "item.completed", "item": {"type": "command_execution"}}
        )
        return subprocess.CompletedProcess(command, 0, event, "")

    monkeypatch.setattr("benchrun.providers.subprocess.run", fake_run)
    provider = provider_from_config(
        "luna", EvalProviderConfig(type="codex_cli", model="gpt-luna")
    )

    response = provider.run_completion(CompletionRequest(item_id="case", prompt="Question?"))

    assert response.text is None
    assert "attempted tool use" in str(response.runtime_error)


def test_google_provider_uses_gemini_openai_compatible_url(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        return _FakeResponse(
            {
                "choices": [{"message": {"content": "Gemini answer"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
            }
        )

    monkeypatch.setenv("BENCHRUN_TEST_GOOGLE_KEY", "google-secret")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "gemini",
        EvalProviderConfig(
            type="google",
            api_key_env="BENCHRUN_TEST_GOOGLE_KEY",
            model="gemini-test",
        ),
    )

    response = provider.run_completion(CompletionRequest(item_id="case", prompt="Hello"))

    assert response.text == "Gemini answer"
    assert response.usage["total_tokens"] == 6
    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer google-secret"


def test_anthropic_provider_uses_messages_api_and_normalizes_usage(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse(
            {
                "content": [{"type": "text", "text": "Claude answer"}],
                "usage": {"input_tokens": 11, "output_tokens": 5},
            }
        )

    monkeypatch.setenv("BENCHRUN_TEST_ANTHROPIC_KEY", "anthropic-secret")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    provider = provider_from_config(
        "claude",
        EvalProviderConfig(
            type="anthropic",
            api_key_env="BENCHRUN_TEST_ANTHROPIC_KEY",
            model="claude-test",
            max_tokens=64,
            system_prompt="Be concise.",
            input_cost_per_million=3.0,
            output_cost_per_million=15.0,
        ),
    )

    response = provider.run_completion(CompletionRequest(item_id="case", prompt="Hello"))

    assert response.text == "Claude answer"
    assert response.usage["prompt_tokens"] == 11
    assert response.usage["completion_tokens"] == 5
    assert response.usage["total_tokens"] == 16
    assert captured["url"] == "https://api.anthropic.com/v1/messages"
    assert captured["headers"]["X-api-key"] == "anthropic-secret"
    assert captured["headers"]["Anthropic-version"] == "2023-06-01"
    assert captured["payload"]["system"] == "Be concise."
    assert captured["payload"]["messages"] == [{"role": "user", "content": "Hello"}]
    assert provider.estimate_cost(response.usage) == (11 / 1_000_000 * 3.0) + (5 / 1_000_000 * 15.0)
