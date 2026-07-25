from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
import yaml


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceFamily(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]+$")
    name: str = Field(min_length=3)
    official_url: HttpUrl
    use: str = Field(min_length=10)
    content_copied: Literal[False]
    holdout_policy: str = Field(min_length=10)


class RepresentativeTask(StrictModel):
    id: str = Field(pattern=r"^rep-dev-[0-9]{3}$")
    source_family: str
    title: str = Field(min_length=3)
    user_request: str = Field(min_length=10)
    category: str
    case_type: Literal["positive", "no_tool", "ambiguity", "missing_state", "permission"]
    primary_failure_seam: str = Field(min_length=3)
    capabilities: list[str] = Field(min_length=1)
    setup: str = Field(min_length=5)
    success_contract: str = Field(min_length=10)
    execution_status: Literal["design_only"]


class ValidationPlan(StrictModel):
    development_use: str
    exact_repeat: str
    semantic_validation: str
    source_validation: str
    temporal_holdout: str
    anti_benchmaxxing: str


class RepresentativePortfolio(StrictModel):
    schema_version: Literal[1]
    id: Literal["representative-task-pilot-v1"]
    status: Literal["design_only"]
    lane: Literal["harness-capability-diagnostic"]
    task_count: Literal[15]
    source_family_count: Literal[5]
    derivation_policy: str
    source_families: list[SourceFamily]
    tasks: list[RepresentativeTask]
    validation_plan: ValidationPlan

    @model_validator(mode="after")
    def require_balanced_independent_sources(self) -> "RepresentativePortfolio":
        if len(self.source_families) != self.source_family_count:
            raise ValueError("source family count does not match the declared count")
        source_ids = [source.id for source in self.source_families]
        if len(set(source_ids)) != len(source_ids):
            raise ValueError("source family ids must be unique")
        if len(self.tasks) != self.task_count:
            raise ValueError("task count does not match the declared count")
        task_ids = [task.id for task in self.tasks]
        if len(set(task_ids)) != len(task_ids):
            raise ValueError("task ids must be unique")
        requests = [" ".join(task.user_request.split()).casefold() for task in self.tasks]
        if len(set(requests)) != len(requests):
            raise ValueError("task requests must be unique after normalization")
        counts = Counter(task.source_family for task in self.tasks)
        if set(counts) != set(source_ids):
            raise ValueError("every task source must resolve to the source registry")
        if set(counts.values()) != {3}:
            raise ValueError("each source family must contribute exactly three tasks")
        required_cases = {"positive", "no_tool", "ambiguity", "missing_state", "permission"}
        if not required_cases.issubset(task.case_type for task in self.tasks):
            raise ValueError("portfolio is missing a required positive or negative case type")
        return self


def load_representative_portfolio(path: Path) -> RepresentativePortfolio:
    payload = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    return RepresentativePortfolio.model_validate(payload)
