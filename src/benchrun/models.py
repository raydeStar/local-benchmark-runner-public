from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class CaseResult(BaseModel):
    suite: str
    test_id: str
    bucket: str | None = None
    status: str | None = None
    passed: bool
    prompt: str | None = None
    expected_answer: str | None = None
    raw_model_output: str | None = None
    parsed_answer: str | None = None
    is_valid: bool | None = None
    parse_error: str | None = None
    runtime_error: str | None = None
    failure_kind: str | None = None
    overall_score: float | None = None
    threshold: float | None = None
    profile: str | None = None
    metric_scores: dict[str, float] = Field(default_factory=dict)
    hard_gates: list[str] = Field(default_factory=list)
    latency_ms: int | None = None
    first_token_ms: int | None = None
    prompt_build_ms: float | None = None
    model_calls: int | None = None
    peak_vram_mb: int | None = None
    tokens_in: int | None = None
    tokens_out: int | None = None
    total_tokens: int | None = None
    estimated_cost: float | None = None
    temperature: float | None = None
    seed: int | None = None
    max_tokens: int | None = None
    attempts: int | None = None
    retry_count: int | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    harness_trace: dict[str, Any] | None = None
    observed_state: Any | None = None
    scorer_version: str | None = None
    artifact_path: str | None = None
    final_path: str | None = None
    score_path: str | None = None
    steps_path: str | None = None
    observation_path: str | None = None
    diagnostics_path: str | None = None
    diagnostics: dict[str, Any] | None = None
    timings_ms: dict[str, float | None] = Field(default_factory=dict)
    final_response: str | None = None
    problems: list[str] = Field(default_factory=list)
    required_fixes: list[str] = Field(default_factory=list)
    failure_labels: list[str] = Field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.suite}/{self.test_id}"


class RunRecord(BaseModel):
    label: str
    target: str
    adapter: str
    git_sha: str | None = None
    git_dirty: bool | None = None
    command: list[str] = Field(default_factory=list)
    exit_code: int
    started_at: datetime
    ended_at: datetime
    artifact_path: str | None = None
    copied_artifact_path: str | None = None
    stdout_path: str | None = None
    stderr_path: str | None = None
    cases: list[CaseResult] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def pass_rate(self) -> float:
        if not self.cases:
            return 0.0
        return sum(1 for case in self.cases if case.passed) / len(self.cases)

    @property
    def average_score(self) -> float | None:
        scores = [case.overall_score for case in self.cases if case.overall_score is not None]
        if not scores:
            return None
        return sum(scores) / len(scores)


class CaseDelta(BaseModel):
    key: str
    before: CaseResult | None = None
    after: CaseResult | None = None
    score_delta: float | None = None
    status: str


class ComparisonReport(BaseModel):
    before_label: str
    after_label: str
    before_run_path: str
    after_run_path: str
    total_before: int
    total_after: int
    pass_rate_before: float
    pass_rate_after: float
    pass_rate_delta: float
    average_score_before: float | None
    average_score_after: float | None
    average_score_delta: float | None
    regressions: list[CaseDelta] = Field(default_factory=list)
    improvements: list[CaseDelta] = Field(default_factory=list)
    new_failures: list[CaseDelta] = Field(default_factory=list)
    resolved_failures: list[CaseDelta] = Field(default_factory=list)
    added: list[CaseDelta] = Field(default_factory=list)
    removed: list[CaseDelta] = Field(default_factory=list)
    unchanged: list[CaseDelta] = Field(default_factory=list)
    hard_gate_changes: list[CaseDelta] = Field(default_factory=list)
    slowest_cases: list[CaseResult] = Field(default_factory=list)

    def has_regressions(self) -> bool:
        return bool(self.regressions or self.new_failures or self.hard_gate_changes)


def write_json(path: Path, model: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")


def read_run_record(path: Path) -> RunRecord:
    run_json = path if path.name == "run.json" else path / "run.json"
    return RunRecord.model_validate_json(run_json.read_text(encoding="utf-8-sig"))
