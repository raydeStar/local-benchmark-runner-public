from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class TargetCaseConfig(BaseModel):
    suite: str
    test: str
    bucket: str | None = None


class TargetConfig(BaseModel):
    adapter: str
    repo_path: Path
    shell: str = "powershell"
    artifact_root: Path = Path("artifacts/harness")
    env: dict[str, str] = Field(default_factory=dict)
    suites: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)
    cases: list[TargetCaseConfig] = Field(default_factory=list)
    stage: bool = False
    all: bool = False
    max_iters: int = 1
    repeats: int = 1
    judge: str = "none"
    buckets: dict[str, str] = Field(default_factory=dict)


class ReferenceBenchmarkConfig(BaseModel):
    command: list[str]
    cwd: Path = Path(".")
    env: dict[str, str] = Field(default_factory=dict)
    output_path: Path | None = None
    clean_output_path: bool = False
    model_endpoint: str | None = None
    model_name: str | None = None
    benchmark_family: str | None = None
    official_task: str | None = None
    dataset: str | None = None
    expected_samples: int | None = None
    score_kind: str | None = None
    leaderboard_comparable: bool = False
    methodology: str | None = None
    notes: str | None = None
    source_url: str | None = None


class HarnessBenchmarkConfig(BaseModel):
    source_run: Path
    repo_path: Path
    suite: str
    artifact_root: Path = Path("artifacts/harness")
    env: dict[str, str] = Field(default_factory=dict)
    allowed_tools: list[str] = Field(default_factory=list)
    limit: int | None = None
    judge: str = "none"
    max_iters: int = 1
    min_score: float = 7.5
    max_response_chars: int = 1800
    benchmark_family: str | None = None
    official_task: str | None = None
    dataset: str | None = None
    expected_samples: int | None = None
    methodology: str | None = None
    notes: str | None = None


class DirectEvalTaskConfig(BaseModel):
    id: str
    prompt: str
    bucket: str | None = None
    contains: list[str] = Field(default_factory=list)
    excludes: list[str] = Field(default_factory=list)
    regex: list[str] = Field(default_factory=list)
    equals: str | None = None
    json_equals: Any | None = None
    max_chars: int | None = None
    case_sensitive: bool = True


class DirectEvalConfig(BaseModel):
    base_url: str = "http://localhost:1234/v1"
    model: str
    temperature: float = 0
    max_tokens: int = 256
    timeout_seconds: int = 120
    repeats: int = 1
    system_prompt: str = "Answer directly and concisely."
    tasks: list[DirectEvalTaskConfig] = Field(default_factory=list)


class BenchConfig(BaseModel):
    targets: dict[str, TargetConfig] = Field(default_factory=dict)
    reference_benchmarks: dict[str, ReferenceBenchmarkConfig] = Field(default_factory=dict)
    harness_benchmarks: dict[str, HarnessBenchmarkConfig] = Field(default_factory=dict)
    direct_evals: dict[str, DirectEvalConfig] = Field(default_factory=dict)


def load_config(path: Path) -> BenchConfig:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return BenchConfig.model_validate(data)
