from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from benchrun.eval_config import EvalItemConfig, load_eval_config
from benchrun.eval_scoring import score_item
from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.outcome_contracts import apply_outcome_contract
from benchrun.util import timestamped_run_dir, utc_now


_DIRECTIVE = re.compile(
    r"\b(?:reply|respond|return|answer)\s+"
    r"(?:with\s+exactly|exactly(?:\s+with)?)\s*:\s*",
    re.IGNORECASE,
)
_NEGATED_PREFIX = re.compile(r"(?:\bdo\s+not|\bdon't|\bnever|\bavoid)\s*$", re.IGNORECASE)
_OTHER_OUTPUT_REQUEST = re.compile(
    r"\b(?:explain|summarize|describe|list|show\s+(?:your\s+)?work|give\s+(?:a\s+)?reason)\b",
    re.IGNORECASE,
)
_ADDITIONAL_DELIVERABLE = re.compile(
    r"\b(?:then|and\s+also|followed\s+by)\b"
    r"|[.!?]\s+(?:also\s+)?(?:explain|summarize|describe|list|include)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LiteralResponseDecision:
    output: str
    applied: bool
    reason: str
    literal: str | None


def project_literal_response_contract(
    prompt: str,
    draft: str | None,
) -> LiteralResponseDecision:
    """Return one unambiguous response literal already supplied by the user.

    This evaluator-only oracle reads the public prompt and existing draft. It
    never infers an absent answer. Ambiguity and compound output requests fail
    closed to the original draft.
    """

    original = draft or ""
    matches = list(_DIRECTIVE.finditer(prompt))
    if not matches:
        return LiteralResponseDecision(original, False, "no_literal_directive", None)
    if len(matches) != 1:
        return LiteralResponseDecision(original, False, "multiple_literal_directives", None)

    match = matches[0]
    prefix = prompt[: match.start()]
    if _NEGATED_PREFIX.search(prefix):
        return LiteralResponseDecision(original, False, "negated_directive", None)
    if _inside_double_quote(prompt, match.start()):
        return LiteralResponseDecision(original, False, "quoted_directive", None)
    if _OTHER_OUTPUT_REQUEST.search(prefix):
        return LiteralResponseDecision(original, False, "compound_output_request", None)

    literal = prompt[match.end() :].strip()
    if not literal:
        return LiteralResponseDecision(original, False, "empty_literal", None)
    if "\n" in literal or "\r" in literal or len(literal) > 160:
        return LiteralResponseDecision(original, False, "non_terminal_literal", None)
    if literal.startswith(('"', "'", "`", "“")) or literal.endswith(('"', "'", "`", "”")):
        return LiteralResponseDecision(original, False, "quoted_literal_ambiguous", None)
    if _ADDITIONAL_DELIVERABLE.search(literal):
        return LiteralResponseDecision(original, False, "additional_deliverable", None)
    if not any(character.isalnum() for character in literal):
        return LiteralResponseDecision(original, False, "non_content_literal", None)
    if original.strip() == literal:
        return LiteralResponseDecision(original, False, "already_exact", literal)
    return LiteralResponseDecision(literal, True, "projected", literal)


def write_literal_response_projection(
    *,
    source_run: Path,
    config_path: Path,
    suite_name: str,
    label: str,
    runs_dir: Path,
) -> Path:
    """Derive an answer-blind literal-response oracle from an unchanged run."""

    source = read_run_record(source_run)
    if source.metadata.get("mode") != "harness_full":
        raise ValueError("Literal-response projection requires an unchanged harness_full run.")

    config = load_eval_config(config_path)
    if suite_name not in config.suites:
        raise ValueError(f"No suites.{suite_name} entry found in {config_path}.")
    items = {item.id: item for item in config.suites[suite_name].items}
    if {case.test_id for case in source.cases} != set(items):
        raise ValueError("Projection source item set does not match the frozen suite.")

    started = utc_now()
    projected_cases = [_project_case(case, items[case.test_id]) for case in source.cases]
    ended = utc_now()
    run_dir = timestamped_run_dir(runs_dir, label)
    record = RunRecord(
        label=label,
        target=suite_name,
        adapter="eval-literal-response-contract-oracle",
        command=[f"offline literal-response projection from {source_run}"],
        exit_code=source.exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=source.artifact_path,
        copied_artifact_path=source.copied_artifact_path,
        stdout_path=source.stdout_path,
        stderr_path=source.stderr_path,
        cases=projected_cases,
        metadata={
            **source.metadata,
            "mode": "evaluator_literal_response_oracle",
            "derived_from": str(
                (source_run / "run.json" if source_run.is_dir() else source_run).resolve()
            ),
            "source_label": source.label,
            "answer_blind": True,
            "generated_answers": False,
            "incremental_model_calls": 0,
            "incremental_tool_calls": 0,
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _project_case(source: CaseResult, item: EvalItemConfig) -> CaseResult:
    started = perf_counter()
    decision = project_literal_response_contract(
        item.prompt,
        source.raw_model_output or source.final_response,
    )
    elapsed_ms = (perf_counter() - started) * 1000
    score = score_item(item, decision.output, source.observed_state)
    score = apply_outcome_contract(score, item, source.tool_calls)
    runtime_error = source.runtime_error
    status = (
        "error"
        if runtime_error
        else ("pass" if score.is_correct else ("invalid" if not score.is_valid else "fail"))
    )
    trace = dict(source.harness_trace or {})
    trace["literal_response_oracle"] = {
        "applied": decision.applied,
        "reason": decision.reason,
        "literal": decision.literal,
        "incremental_model_calls": 0,
        "incremental_tool_calls": 0,
    }
    timings = dict(source.timings_ms)
    timings["literalResponseOracle"] = elapsed_ms
    return source.model_copy(
        deep=True,
        update={
            "status": status,
            "passed": score.is_correct and runtime_error is None,
            "raw_model_output": decision.output,
            "final_response": decision.output,
            "parsed_answer": score.parsed_answer,
            "is_valid": score.is_valid and runtime_error is None,
            "parse_error": score.parse_error,
            "overall_score": None if runtime_error else score.score,
            "profile": "evaluator_literal_response_oracle",
            "metric_scores": {
                **score.metric_scores,
                "literal_response_oracle_applied": 1.0 if decision.applied else 0.0,
            },
            "harness_trace": trace,
            "timings_ms": timings,
            "problems": [runtime_error] if runtime_error else score.problems,
        },
    )


def _inside_double_quote(text: str, index: int) -> bool:
    prefix = text[:index]
    if prefix.count('"') % 2 == 1:
        return True
    return prefix.count("“") > prefix.count("”")
