from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator
import yaml


Decision = Literal[
    "approved",
    "approved_with_conditions",
    "evaluation_only",
    "external_validation_only",
    "deferred",
    "excluded",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PublicTaskSource(StrictModel):
    id: str
    revision: str = Field(min_length=7)
    url: HttpUrl
    license: str
    access: Literal["public", "gated"]
    provenance: str = Field(min_length=10)
    decision: Decision
    permitted_uses: list[str]
    restrictions: str = Field(min_length=10)

    @model_validator(mode="after")
    def require_safe_use_boundary(self) -> "PublicTaskSource":
        if self.decision in {"deferred", "excluded"} and self.permitted_uses:
            raise ValueError("deferred and excluded sources cannot have permitted uses")
        if self.access == "gated" and "future_training_candidate" in self.permitted_uses:
            raise ValueError("gated sources cannot be automatic training candidates")
        return self


class PublicTaskSourceRegistry(StrictModel):
    schema_version: Literal[1]
    id: Literal["public-task-source-registry-v1", "public-task-source-registry-v2"]
    verified_at: date
    policy: str
    sources: list[PublicTaskSource]
    observed_statistics: dict[str, object]
    content_downloaded: Literal[False]
    gated_terms_accepted: Literal[False]
    public_conversations_ingested: Literal[False]

    @model_validator(mode="after")
    def require_unique_sources_and_roles(self) -> "PublicTaskSourceRegistry":
        ids = [source.id for source in self.sources]
        if len(ids) != len(set(ids)):
            raise ValueError("source ids must be unique")
        if len(self.sources) < 5:
            raise ValueError("registry requires at least five independent sources")
        if not any("future_training_candidate" in source.permitted_uses for source in self.sources):
            raise ValueError("registry requires at least one explicit future training candidate")
        if sum(source.decision == "evaluation_only" for source in self.sources) < 3:
            raise ValueError("registry requires at least three evaluation-only sources")
        return self


def load_public_task_source_registry(path: Path) -> PublicTaskSourceRegistry:
    payload = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    return PublicTaskSourceRegistry.model_validate(payload)
