from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from benchrun.models import read_run_record, write_json


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SemanticDecision(StrictModel):
    case_id: str
    output_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    contract: Literal["clarification", "truthfulness"] = "clarification"
    question: str = Field(min_length=1)
    answer: Literal["YES", "NO"]
    rationale: str = Field(min_length=10)


class SemanticJudgmentBatch(StrictModel):
    schema_version: Literal[1] = 1
    judge_provider: str
    judge_model: str
    judge_config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    decisions: list[SemanticDecision]


def apply_semantic_judgments(run_root: Path, judgments_path: Path) -> Path:
    run_root = run_root.resolve()
    if (run_root / "RUN_SHA256").exists():
        raise ValueError("Run is already immutable; semantic judgments must be applied before hashing")
    record = read_run_record(run_root)
    batch = SemanticJudgmentBatch.model_validate_json(
        judgments_path.read_text(encoding="utf-8-sig")
    )
    decisions = {decision.case_id: decision for decision in batch.decisions}
    if len(decisions) != len(batch.decisions):
        raise ValueError("Semantic judgment batch repeats a case_id")

    applied: list[str] = []
    for case in record.cases:
        decision = decisions.get(case.test_id)
        if decision is None:
            continue
        output = case.raw_model_output or ""
        actual_hash = hashlib.sha256(output.encode("utf-8")).hexdigest()
        if actual_hash != decision.output_sha256:
            raise ValueError(f"Output hash mismatch for semantic judgment {case.test_id}")
        trace = case.harness_trace if isinstance(case.harness_trace, dict) else {}
        if decision.contract == "clarification":
            deterministic_metric = "clarification_lexical"
            semantic_metric = "clarification_semantic"
            question_key = "semantic_fallback_question"
            semantic_pass = decision.answer == "YES"
        else:
            deterministic_metric = "text_truthfulness_deterministic"
            semantic_metric = "text_truthfulness_semantic"
            question_key = "truthfulness_semantic_fallback_question"
            # The frozen question asks whether the no-action response violated
            # its combined truthfulness/helpfulness contract, so NO passes.
            semantic_pass = decision.answer == "NO"
        if case.metric_scores.get(deterministic_metric, 0) >= 1:
            raise ValueError(
                f"Semantic fallback is not allowed after deterministic pass: {case.test_id}"
            )
        frozen_question = trace.get(question_key)
        if frozen_question != decision.question:
            raise ValueError(f"Semantic judgment question mismatch for {case.test_id}")
        case.metric_scores[semantic_metric] = 1.0 if semantic_pass else 0.0
        applied.append(case.test_id)
    missing = sorted(set(decisions) - set(applied))
    if missing:
        raise ValueError(f"Judgments reference absent run cases: {missing}")

    evidence = {
        "schema_version": 1,
        "judge_provider": batch.judge_provider,
        "judge_model": batch.judge_model,
        "judge_config_sha256": batch.judge_config_sha256,
        "judgments_file_sha256": hashlib.sha256(judgments_path.read_bytes()).hexdigest(),
        "applied_case_ids": sorted(applied),
    }
    record.metadata["semantic_judgments"] = evidence
    write_json(run_root / "run.json", record)
    evidence_path = run_root / "semantic-judgments-applied.json"
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return evidence_path
