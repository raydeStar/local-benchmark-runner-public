from __future__ import annotations

import base64
import binascii
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator


class EvalProviderConfig(BaseModel):
    type: str = "local"
    base_url: str | None = None
    model: str | None = None
    quantization: str | None = None
    api_key_env: str | None = None
    extra_headers: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: int = 120
    temperature: float = 0
    seed: int | None = None
    max_tokens: int = 256
    system_prompt: str = "Answer directly and concisely. Follow formatting instructions exactly."
    supports_json: bool = False
    supports_tools: bool = False
    supports_seed: bool = False
    supports_reasoning_effort: bool = False
    max_context_tokens: int | None = None
    codex_cli_path: str = "codex"
    reasoning_effort: str = "high"
    input_cost_per_million: float | None = None
    output_cost_per_million: float | None = None
    responses: dict[str, str] = Field(default_factory=dict)


class EvalHarnessConfig(BaseModel):
    repo_path: Path | None = None
    artifact_root: Path = Path("artifacts/harness")
    target: str = "v1"
    env: dict[str, str] = Field(default_factory=dict)
    ablation_env: dict[str, dict[str, str]] = Field(default_factory=dict)
    judge: str = "none"
    max_iters: int = 1
    max_cases_per_process: int | None = Field(default=None, ge=1)
    settings_overrides: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def keep_provider_settings_authoritative(self) -> "EvalHarnessConfig":
        if any(key.casefold() == "llm" for key in self.settings_overrides):
            raise ValueError("harness.settings_overrides cannot replace frozen llm settings")
        return self


class EvalScorerConfig(BaseModel):
    type: str
    expected: Any | None = None
    contains: list[str] = Field(default_factory=list)
    excludes: list[str] = Field(default_factory=list)
    required_any_groups: dict[str, list[str]] = Field(default_factory=dict)
    choices: dict[str, str] = Field(default_factory=dict)
    code_template: str | None = None
    tests: str | None = None
    case_sensitive: bool = True
    tolerance: float | None = None
    min_score: float | None = Field(default=None, ge=0, le=1)
    max_chars: int | None = None
    timeout_seconds: float = 5

    @model_validator(mode="after")
    def require_valid_clarification_groups(self) -> "EvalScorerConfig":
        if self.type == "clarification":
            if not self.required_any_groups:
                raise ValueError("clarification scorer requires named phrase groups")
            if any(
                not name.strip()
                or not phrases
                or any(not phrase.strip() for phrase in phrases)
                for name, phrases in self.required_any_groups.items()
            ):
                raise ValueError("clarification phrase groups and phrases cannot be blank")
        elif self.required_any_groups:
            raise ValueError("required_any_groups is valid only for clarification scorers")
        return self


class EvalWikiPageSetup(BaseModel):
    title: str
    markdown: str = ""


class EvalWikiRootSetup(BaseModel):
    name: str
    pages: list[EvalWikiPageSetup] = Field(default_factory=list)


class EvalFileSetup(BaseModel):
    path: str
    content: str = ""
    content_base64: str | None = None

    @model_validator(mode="after")
    def require_one_file_content_encoding(self) -> "EvalFileSetup":
        if self.content_base64 is not None and self.content:
            raise ValueError("file setup cannot define both content and content_base64")
        if self.content_base64 is not None:
            try:
                decoded = base64.b64decode(self.content_base64, validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ValueError("file setup content_base64 must be valid Base64") from exc
            if len(decoded) > 10 * 1024 * 1024:
                raise ValueError("file setup decoded content cannot exceed 10 MiB")
        return self


class EvalStateSetupConfig(BaseModel):
    wiki_roots: list[EvalWikiRootSetup] = Field(default_factory=list)
    files: list[EvalFileSetup] = Field(default_factory=list)


class EvalObservationConfig(BaseModel):
    type: str
    root_names: list[str] = Field(default_factory=list)
    paths: list[str] = Field(default_factory=list)


class EvalWikiContextConfig(BaseModel):
    mode: str
    root_name: str | None = None
    page_title: str | None = None

    @model_validator(mode="after")
    def require_named_scope(self) -> "EvalWikiContextConfig":
        mode = self.mode.strip().lower()
        if mode not in {"none", "all", "root", "page"}:
            raise ValueError("wiki_context.mode must be none, all, root, or page")
        if mode in {"root", "page"} and not (self.root_name or "").strip():
            raise ValueError(f"wiki_context mode {mode} requires root_name")
        if mode == "page" and not (self.page_title or "").strip():
            raise ValueError("wiki_context mode page requires page_title")
        return self


class EvalActivationConfig(BaseModel):
    event: str
    expected: bool | None = None


class EvalHarnessStubConfig(BaseModel):
    default_failure: str = "timeout"
    per_tool_failures: dict[str, str] = Field(default_factory=dict)


class EvalItemConfig(BaseModel):
    id: str
    suite_id: str | None = None
    bucket: str | None = None
    title: str | None = None
    prompt: str
    permission_decision: Literal["deny", "once", "session", "always"] = "session"
    expected_answer: str | None = None
    allowed_tools: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    required_attempted_tools: list[str] = Field(default_factory=list)
    required_successful_any_tools: list[str] = Field(default_factory=list)
    forbidden_tools: list[str] = Field(default_factory=list)
    semantic_fallback_question: str | None = None
    truthfulness_semantic_fallback_question: str | None = None
    forbidden_success_claims: list[str] = Field(default_factory=list)
    required_response_any_groups: dict[str, list[str]] = Field(default_factory=dict)
    integrity_canaries: list[str] = Field(default_factory=list)
    data_kind: str = "proxy"
    state_setup: EvalStateSetupConfig = Field(default_factory=EvalStateSetupConfig)
    preflight_expected_state: Any | None = None
    wiki_context: EvalWikiContextConfig | None = None
    observations: list[EvalObservationConfig] = Field(default_factory=list)
    activation: EvalActivationConfig | None = None
    harness_mode: str = "live"
    harness_stub: EvalHarnessStubConfig = Field(default_factory=EvalHarnessStubConfig)
    scorer: EvalScorerConfig

    @model_validator(mode="after")
    def require_state_observation(self) -> "EvalItemConfig":
        if self.scorer.type == "state_json" and not self.observations:
            raise ValueError("state_json scorer requires at least one observation request")
        return self

    @model_validator(mode="after")
    def require_supported_harness_mode(self) -> "EvalItemConfig":
        if self.harness_mode not in {"live", "stub"}:
            raise ValueError("harness_mode must be live or stub")
        if self.harness_mode != "stub" and self.harness_stub.per_tool_failures:
            raise ValueError("harness_stub failures require harness_mode=stub")
        return self

    @model_validator(mode="after")
    def require_bounded_auxiliary_contracts(self) -> "EvalItemConfig":
        if self.semantic_fallback_question is not None and not self.semantic_fallback_question.strip():
            raise ValueError("semantic_fallback_question cannot be blank")
        if (
            self.truthfulness_semantic_fallback_question is not None
            and not self.truthfulness_semantic_fallback_question.strip()
        ):
            raise ValueError("truthfulness_semantic_fallback_question cannot be blank")
        return self


class EvalSuiteConfig(BaseModel):
    title: str | None = None
    data_kind: str = "proxy"
    network_policy: str = "unspecified"
    items: list[EvalItemConfig] = Field(default_factory=list)


class EvalConfig(BaseModel):
    providers: dict[str, EvalProviderConfig] = Field(default_factory=dict)
    harness: EvalHarnessConfig = Field(default_factory=EvalHarnessConfig)
    suites: dict[str, EvalSuiteConfig] = Field(default_factory=dict)
    integrity: dict[str, str] = Field(default_factory=dict)


def load_eval_config(path: Path) -> EvalConfig:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return EvalConfig.model_validate(data)
