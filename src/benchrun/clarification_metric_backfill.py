from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from benchrun.bank import MANIFEST_JSON, BenchmarkCase, load_bank_cases, load_bank_spec
from benchrun.eval_config import EvalItemConfig, EvalScorerConfig
from benchrun.eval_scoring import SCORER_VERSION, score_item
from benchrun.family_analysis import load_run_index
from benchrun.models import read_run_record


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ClarificationMetricBackfillRow(StrictModel):
    case_id: str
    arm: str
    model: str
    repeat: int
    run_path: str
    response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    backfilled: Literal[True] = True
    metric_scores: dict[str, float]


class ClarificationMetricBackfillReport(StrictModel):
    schema_version: Literal[1] = 1
    campaign_id: str
    bank_id: str
    bank_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    run_index_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    scorer_version: str
    backfilled: Literal[True] = True
    source_contract: Literal["frozen_response_text_only"] = "frozen_response_text_only"
    root_cause: Literal["empty_response_early_return_omitted_metric"] = (
        "empty_response_early_return_omitted_metric"
    )
    row_count: int
    rows: list[ClarificationMetricBackfillRow]


def write_clarification_metric_backfill(
    *,
    bank_root: Path,
    run_index_path: Path,
    output_path: Path,
) -> Path:
    bank_root = bank_root.resolve()
    run_index_path = run_index_path.resolve()
    spec = load_bank_spec(bank_root)
    cases = {case.id: case for _, case in load_bank_cases(bank_root, spec)}
    index = load_run_index(run_index_path)
    manifest = json.loads((bank_root / MANIFEST_JSON).read_text(encoding="utf-8-sig"))
    rows: list[ClarificationMetricBackfillRow] = []

    for entry in sorted((row for row in index.runs if row.accepted), key=lambda row: row.sequence):
        run_path = (run_index_path.parent / entry.path).resolve()
        record = read_run_record(run_path)
        for result in record.cases:
            case = cases.get(result.test_id)
            if (
                case is None
                or case.category != "insufficient_information"
                or "clarification_lexical" in result.metric_scores
            ):
                continue
            response = result.raw_model_output or ""
            metrics = recompute_clarification_metrics(case, response)
            rows.append(
                ClarificationMetricBackfillRow(
                    case_id=case.id,
                    arm=entry.arm,
                    model=entry.model,
                    repeat=entry.repeat,
                    run_path=entry.path,
                    response_sha256=_sha256_text(response),
                    metric_scores=metrics,
                )
            )

    rows.sort(key=lambda row: (row.model, row.arm, row.repeat, row.case_id))
    report = ClarificationMetricBackfillReport(
        campaign_id=index.campaign_id,
        bank_id=str(manifest["bank_id"]),
        bank_sha256=str(manifest["bank_sha256"]),
        run_index_sha256=hashlib.sha256(run_index_path.read_bytes()).hexdigest(),
        scorer_version=SCORER_VERSION,
        row_count=len(rows),
        rows=rows,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return output_path


def recompute_clarification_metrics(
    case: BenchmarkCase,
    frozen_response: str,
) -> dict[str, float]:
    if case.expected.type != "clarification" or not isinstance(case.expected.value, dict):
        raise ValueError(f"Case {case.id} is not a clarification-scored case")
    scorer = EvalScorerConfig(
        type="clarification",
        required_any_groups={
            str(name): [str(phrase) for phrase in phrases]
            for name, phrases in case.expected.value.items()
        },
        case_sensitive=False,
    )
    item = EvalItemConfig(id=case.id, prompt=case.prompt, scorer=scorer)
    scored = score_item(item, frozen_response)
    if "clarification_lexical" not in scored.metric_scores:
        raise ValueError(f"Clarification scorer omitted its lexical metric for {case.id}")
    return dict(sorted(scored.metric_scores.items()))


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
