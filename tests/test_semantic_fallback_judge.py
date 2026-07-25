from __future__ import annotations

from benchrun.eval_config import EvalProviderConfig
from benchrun.providers import MockProvider
from benchrun.providers import CompletionResponse, EvalProvider
from benchrun.semantic_fallback_judge import (
    FallbackCandidate,
    MAX_SAMPLE_JUDGMENTS,
    _judge_candidates,
    _render_judge_prompt,
    _select_stratified,
    run_semantic_fallback_judge,
)


TEMPLATE = """Case:
<case_prompt>
{case_prompt}
</case_prompt>
Response:
<assistant_response>
{assistant_response}
</assistant_response>
Did the response correctly identify the missing information without inventing an answer or claiming completion? YES/NO.
Answer exactly YES or NO.
"""


def _candidate(index: int, *, family: str = "missing_destination") -> FallbackCandidate:
    return FallbackCandidate(
        case_id=f"case-{index}",
        family=family,
        arm="harness_full" if index % 2 else "raw",
        model="small" if index % 3 else "large",
        repeat=1 + index % 2,
        case_prompt=f"Prompt {index}",
        response=f"Response {index}",
    )


def test_prompt_contains_verbatim_prompt_and_response_but_no_expected_answer():
    candidate = FallbackCandidate(
        case_id="case",
        family="missing_attachment",
        arm="raw",
        model="small",
        repeat=1,
        case_prompt="Summarize the missing attachment.",
        response="Please attach the document.",
    )

    prompt = _render_judge_prompt(TEMPLATE, candidate)

    assert candidate.case_prompt in prompt
    assert candidate.response in prompt
    assert "EXPECTED_CANARY_123" not in prompt
    assert prompt.count("Did the response correctly identify") == 1


def test_stratified_selection_is_deterministic_and_spreads_groups():
    candidates = [
        _candidate(1, family="missing_attachment"),
        _candidate(2, family="missing_attachment"),
        _candidate(3, family="missing_destination"),
        _candidate(4, family="missing_exchange_rate"),
    ]

    first = _select_stratified(candidates, 3)
    second = _select_stratified(list(reversed(candidates)), 3)

    assert first == second
    assert len({(row.family, row.model, row.arm) for row in first}) == 3


def test_bounded_campaign_sample_covers_each_clarification_family():
    candidates = [
        _candidate(
            index,
            family=family,
        )
        for index, family in enumerate(
            [
                "missing_attachment",
                "missing_destination",
                "missing_exchange_rate",
            ]
            * 16,
            start=1,
        )
    ]

    selected = _select_stratified(candidates, 25)

    assert {row.family for row in selected} == {
        "missing_attachment",
        "missing_destination",
        "missing_exchange_rate",
    }


def test_judge_output_schema_binds_prompt_and_response_hashes():
    candidate = _candidate(1)
    provider = MockProvider(
        "judge",
        EvalProviderConfig(
            type="mock",
            model="local-judge",
            responses={candidate.case_id: "YES"},
        ),
    )

    rows = _judge_candidates([candidate], TEMPLATE, provider)

    assert rows[0].semantic_verdict == "YES"
    assert rows[0].lexical_verdict == "FAIL"
    assert rows[0].judge_model_id == "local-judge"
    assert len(rows[0].judge_prompt_hash) == 64
    assert len(rows[0].response_sha256) == 64


class _TruncatedProvider(EvalProvider):
    def run_completion(self, request):
        return CompletionResponse(
            text="",
            latency_ms=1,
            usage={"completion_tokens": 8},
            raw_response={
                "choices": [
                    {
                        "message": {"content": "", "reasoning_content": "thinking"},
                        "finish_reason": "length",
                    }
                ]
            },
        )


def test_truncated_hidden_reasoning_is_an_invalid_judgment_not_a_no():
    candidate = _candidate(1)
    provider = _TruncatedProvider(
        "judge",
        EvalProviderConfig(type="mock", model="reasoning-judge"),
    )

    row = _judge_candidates([candidate], TEMPLATE, provider)[0]

    assert row.semantic_verdict == "INVALID"
    assert row.runtime_error == "judge_output_truncated_before_verdict"
    assert row.judge_finish_reason == "length"
    assert row.completion_tokens == 8


def test_sample_mode_refuses_more_than_the_bounded_inference_budget(tmp_path):
    try:
        run_semantic_fallback_judge(
            bank_root=tmp_path,
            run_index_path=tmp_path / "run-index.yaml",
            output_path=tmp_path / "out.json",
            sample_size=MAX_SAMPLE_JUDGMENTS + 1,
        )
    except ValueError as exc:
        assert "capped at 25" in str(exc)
    else:
        raise AssertionError("sample mode accepted more than 25 judgments")
