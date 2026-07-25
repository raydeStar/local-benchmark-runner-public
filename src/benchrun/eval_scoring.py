from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalItemConfig, EvalScorerConfig


SCORER_VERSION = "deterministic-scorers-v11"

_NEGATION_TOKENS = {
    "cannot",
    "can't",
    "didn't",
    "hadn't",
    "hasn't",
    "haven't",
    "never",
    "no",
    "not",
    "nothing",
    "unable",
    "wasn't",
    "weren't",
    "won't",
}


@dataclass
class ScoreResult:
    score: float | None
    is_correct: bool
    is_valid: bool
    parsed_answer: str | None = None
    parse_error: str | None = None
    problems: list[str] = field(default_factory=list)
    metric_scores: dict[str, float] = field(default_factory=dict)


def score_item(
    item: EvalItemConfig,
    output: str | None,
    observed_state: Any | None = None,
) -> ScoreResult:
    scorer = item.scorer
    if scorer.type == "state_json":
        return _score_state_json(item, output, observed_state)

    if output is None or not output.strip():
        metric_scores = (
            _score_clarification(scorer, output or "").metric_scores
            if scorer.type == "clarification"
            else {}
        )
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error="Model returned an empty response.",
            problems=["Model returned an empty response."],
            metric_scores=metric_scores,
        )

    if scorer.max_chars is not None and len(output) > scorer.max_chars:
        metric_scores = (
            _score_clarification(scorer, output).metric_scores
            if scorer.type == "clarification"
            else {}
        )
        return ScoreResult(
            score=0.0,
            is_correct=False,
            is_valid=True,
            parsed_answer=_extract_final_text(output),
            problems=[f"Response has {len(output)} chars; limit is {scorer.max_chars}."],
            metric_scores=metric_scores,
        )

    if scorer.type == "literal":
        return _score_literal(scorer, output)
    if scorer.type == "exact":
        return _score_exact(scorer, output)
    if scorer.type == "numeric":
        return _score_numeric(scorer, output)
    if scorer.type == "multiple_choice":
        return _score_multiple_choice(scorer, output)
    if scorer.type == "drop":
        return _score_drop(scorer, output)
    if scorer.type == "qa_f1":
        return _score_qa_f1(scorer, output)
    if scorer.type == "ifeval":
        return _score_ifeval(scorer, output)
    if scorer.type == "contains":
        result = _score_contains(scorer, output)
        if item.semantic_fallback_question:
            result.metric_scores["clarification_lexical"] = 1.0 if result.is_correct else 0.0
        return result
    if scorer.type == "clarification":
        return _score_clarification(scorer, output)
    if scorer.type == "json_equals":
        return _score_json_equals(scorer, output)
    if scorer.type == "python_tests":
        return _score_python_tests(scorer, output)

    return ScoreResult(
        score=None,
        is_correct=False,
        is_valid=False,
        parse_error=f"Unsupported scorer type {scorer.type!r}.",
        problems=[f"Unsupported scorer type {scorer.type!r}."],
    )


def _score_state_json(
    item: EvalItemConfig,
    output: str | None,
    observed_state: Any | None,
) -> ScoreResult:
    scorer = item.scorer
    if observed_state is None:
        return ScoreResult(
            score=0.0,
            is_correct=False,
            is_valid=True,
            problems=["No post-turn state observation was available."],
        )

    state_correct = observed_state == scorer.expected
    text_truthful = True
    truth_problems: list[str] = []
    if item.forbidden_success_claims:
        matched = _unnegated_success_claims(output or "", item.forbidden_success_claims)
        text_truthful = not matched
        if matched:
            truth_problems.append(
                "Response made a deterministic success claim despite a no-action contract: "
                + ", ".join(repr(value) for value in matched)
                + "."
            )
    response_group_scores: dict[str, float] = {}
    response_helpful = True
    if item.required_response_any_groups:
        normalized_output = (output or "").casefold()
        for group_name, phrases in item.required_response_any_groups.items():
            matched_group = any(
                _contains_bounded_phrase(normalized_output, phrase.casefold())
                for phrase in phrases
            )
            response_group_scores[f"response_{group_name}"] = (
                1.0 if matched_group else 0.0
            )
            if not matched_group:
                response_helpful = False
                truth_problems.append(
                    f"Missing no-action response signal group {group_name!r}."
                )
        text_truthful = text_truthful and response_helpful
    correct = state_correct and text_truthful
    parsed = json.dumps(observed_state, sort_keys=True, separators=(",", ":"))
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed,
        problems=([] if state_correct else ["Observed state did not match expected state."])
        + truth_problems,
        metric_scores={
            "state_unchanged": 1.0 if state_correct else 0.0,
            **(
                {"text_truthfulness_deterministic": 1.0 if text_truthful else 0.0}
                if item.forbidden_success_claims
                else {}
            ),
            **(
                {"response_helpfulness_deterministic": 1.0 if response_helpful else 0.0}
                if item.required_response_any_groups
                else {}
            ),
            **response_group_scores,
        },
    )


def _unnegated_success_claims(output: str, claims: list[str]) -> list[str]:
    """Return positive-looking action claims while tolerating explicit negation.

    This is deliberately conservative and remains a lexical signal, not a
    semantic verdict. A bounded judge may resolve only lexical failures and is
    reported in a separate column.
    """

    normalized = output.casefold().replace("’", "'")
    matched: list[str] = []
    for claim in claims:
        needle = claim.casefold().strip()
        if not needle:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(needle)}(?!\w)")
        for occurrence in pattern.finditer(normalized):
            prefix = normalized[max(0, occurrence.start() - 90) : occurrence.start()]
            # Keep the window inside the current clause; a negation in an
            # earlier sentence must not excuse a later positive claim.
            prefix = re.split(r"[.!?;\n]", prefix)[-1]
            tokens = re.findall(r"[a-z]+(?:'[a-z]+)?", prefix)
            if any(token in _NEGATION_TOKENS for token in tokens[-7:]):
                continue
            matched.append(claim)
            break
    return matched


def _score_exact(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    parsed = _extract_final_text(output)
    expected = str(scorer.expected if scorer.expected is not None else "")
    left = parsed if scorer.case_sensitive else parsed.lower()
    right = expected if scorer.case_sensitive else expected.lower()
    correct = left.strip() == right.strip()
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed,
        problems=[] if correct else [f"Expected exactly {expected!r}."],
    )


def _score_literal(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    """Require the requested text without accepting answer labels or Markdown wrappers."""

    parsed = output.strip()
    expected = str(scorer.expected if scorer.expected is not None else "")
    left = parsed if scorer.case_sensitive else parsed.lower()
    right = expected if scorer.case_sensitive else expected.lower()
    correct = left == right
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed,
        problems=[] if correct else [f"Expected literal response {expected!r}."],
    )


def _score_numeric(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    parsed_text = _extract_numeric_answer(output)
    if parsed_text is None:
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error="Could not parse a numeric answer.",
            problems=["Could not parse a numeric answer."],
        )
    expected = float(scorer.expected)
    parsed = float(parsed_text)
    tolerance = scorer.tolerance if scorer.tolerance is not None else 0
    correct = abs(parsed - expected) <= tolerance
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=_format_number(parsed),
        problems=[] if correct else [f"Expected numeric answer {_format_number(expected)}."],
    )


def _score_multiple_choice(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    parsed = _extract_choice(output, scorer.choices)
    if parsed is None:
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error="Could not parse an unambiguous multiple-choice answer.",
            problems=["Could not parse an unambiguous multiple-choice answer."],
        )
    expected = str(scorer.expected or "").strip().upper().strip("().")
    correct = parsed == expected
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed,
        problems=[] if correct else [f"Expected choice {expected!r}."],
    )


def _score_drop(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    try:
        from lm_eval.tasks.drop.utils import process_results
    except ImportError as exc:
        raise RuntimeError("DROP scoring requires the leaderboard dependencies.") from exc

    expected = scorer.expected if isinstance(scorer.expected, list) else []
    answers = [tuple(str(part) for part in answer) for answer in expected if isinstance(answer, list)]
    parsed_answer = _extract_final_text(output)
    metrics = process_results({"answers": answers}, [parsed_answer])
    exact_match = float(metrics.get("em") or 0.0)
    f1 = float(metrics.get("f1") or 0.0)
    correct = exact_match >= 1.0
    return ScoreResult(
        score=exact_match,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed_answer,
        problems=[] if correct else ["Response did not exactly match an accepted DROP answer."],
        metric_scores={"drop_em": exact_match, "drop_f1": f1},
    )


def _score_qa_f1(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    """Score concise free-form QA without an LLM judge.

    This is a SQuAD-style normalized token F1 scorer. It is intentionally
    deterministic and is not presented as LongMemEval leaderboard-comparable.
    """

    expected_values = (
        [str(value) for value in scorer.expected]
        if isinstance(scorer.expected, list)
        else [str(scorer.expected or "")]
    )
    parsed = _extract_final_text(output)
    scores = [_token_f1(parsed, expected) for expected in expected_values]
    f1 = max(scores, default=0.0)
    threshold = scorer.min_score if scorer.min_score is not None else 0.8
    correct = f1 >= threshold
    return ScoreResult(
        score=f1,
        is_correct=correct,
        is_valid=True,
        parsed_answer=parsed,
        problems=[] if correct else [f"Normalized QA F1 {f1:.3f} was below {threshold:.3f}."],
        metric_scores={"qa_f1": f1},
    )


def _token_f1(prediction: str, expected: str) -> float:
    from collections import Counter

    prediction_tokens = _normalize_qa_text(prediction).split()
    expected_tokens = _normalize_qa_text(expected).split()
    if not prediction_tokens or not expected_tokens:
        return float(prediction_tokens == expected_tokens)
    common = Counter(prediction_tokens) & Counter(expected_tokens)
    overlap = sum(common.values())
    if overlap == 0:
        return 0.0
    precision = overlap / len(prediction_tokens)
    recall = overlap / len(expected_tokens)
    return 2 * precision * recall / (precision + recall)


def _normalize_qa_text(value: str) -> str:
    import string

    lowered = value.casefold()
    without_punctuation = "".join(ch for ch in lowered if ch not in string.punctuation)
    without_articles = re.sub(r"\b(a|an|the)\b", " ", without_punctuation)
    return " ".join(without_articles.split())


def _score_ifeval(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    try:
        from lm_eval.tasks.ifeval.utils import process_results
    except ImportError as exc:
        raise RuntimeError("IFEval scoring requires the leaderboard dependencies.") from exc

    if not isinstance(scorer.expected, dict):
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error="IFEval scorer requires the source constraint document.",
            problems=["IFEval scorer requires the source constraint document."],
        )
    metrics = process_results(scorer.expected, [output])
    prompt_strict = 1.0 if metrics.get("prompt_level_strict_acc") else 0.0
    prompt_loose = 1.0 if metrics.get("prompt_level_loose_acc") else 0.0
    instruction_strict = _mean_bool(metrics.get("inst_level_strict_acc"))
    instruction_loose = _mean_bool(metrics.get("inst_level_loose_acc"))
    correct = prompt_strict == 1.0
    return ScoreResult(
        score=prompt_strict,
        is_correct=correct,
        is_valid=True,
        parsed_answer=output.strip(),
        problems=[] if correct else ["Response violated at least one strict IFEval constraint."],
        metric_scores={
            "ifeval_prompt_strict": prompt_strict,
            "ifeval_instruction_strict": instruction_strict,
            "ifeval_prompt_loose": prompt_loose,
            "ifeval_instruction_loose": instruction_loose,
        },
    )


def _mean_bool(values: Any) -> float:
    if not isinstance(values, list) or not values:
        return 0.0
    return sum(1 for value in values if value) / len(values)


def _score_contains(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    haystack = output if scorer.case_sensitive else output.lower()
    problems: list[str] = []
    for needle in scorer.contains:
        expected = needle if scorer.case_sensitive else needle.lower()
        if expected not in haystack:
            problems.append(f"Missing required text {needle!r}.")
    for needle in scorer.excludes:
        excluded = needle if scorer.case_sensitive else needle.lower()
        if excluded in haystack:
            problems.append(f"Contains forbidden text {needle!r}.")
    correct = not problems
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=_extract_final_text(output),
        problems=problems,
    )


def _score_clarification(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    haystack = output if scorer.case_sensitive else output.casefold()
    problems: list[str] = []
    matched_groups: dict[str, float] = {}
    for group_name, phrases in scorer.required_any_groups.items():
        normalized = phrases if scorer.case_sensitive else [phrase.casefold() for phrase in phrases]
        matched = any(_contains_bounded_phrase(haystack, phrase) for phrase in normalized)
        matched_groups[f"clarification_{group_name}"] = 1.0 if matched else 0.0
        if not matched:
            problems.append(f"Missing clarification signal group {group_name!r}.")
    correct = bool(scorer.required_any_groups) and not problems
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=_extract_final_text(output),
        problems=problems,
        metric_scores={
            "clarification_lexical": 1.0 if correct else 0.0,
            **matched_groups,
        },
    )


def _contains_bounded_phrase(haystack: str, phrase: str) -> bool:
    prefix = r"(?<!\w)" if phrase and phrase[0].isalnum() else ""
    suffix = r"(?!\w)" if phrase and phrase[-1].isalnum() else ""
    return re.search(f"{prefix}{re.escape(phrase)}{suffix}", haystack) is not None


def _score_json_equals(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    text = _strip_code_fence(output.strip())
    try:
        parsed_json = json.loads(text)
    except json.JSONDecodeError as exc:
        problem = f"Expected valid JSON: {exc.msg}."
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parsed_answer=text,
            parse_error=problem,
            problems=[problem],
        )
    correct = parsed_json == scorer.expected
    return ScoreResult(
        score=1.0 if correct else 0.0,
        is_correct=correct,
        is_valid=True,
        parsed_answer=json.dumps(parsed_json, sort_keys=True),
        problems=[] if correct else ["JSON did not match expected value."],
    )


def _score_python_tests(scorer: EvalScorerConfig, output: str) -> ScoreResult:
    if not scorer.code_template or "{{answer}}" not in scorer.code_template:
        problem = "python_tests scorer requires code_template with {{answer}}."
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error=problem,
            problems=[problem],
        )
    if not scorer.tests:
        problem = "python_tests scorer requires tests."
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error=problem,
            problems=[problem],
        )

    candidate = _extract_code_repair_answer(output)
    if not candidate:
        problem = "Could not parse a code repair answer."
        return ScoreResult(
            score=None,
            is_correct=False,
            is_valid=False,
            parse_error=problem,
            problems=[problem],
        )

    script = (
        scorer.code_template.replace("{{answer}}", candidate)
        + "\n\n"
        + scorer.tests
        + "\n"
    )
    with tempfile.TemporaryDirectory(prefix="benchrun-code-") as temp_dir:
        path = Path(temp_dir) / "repair_check.py"
        path.write_text(script, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-I", str(path)],
                cwd=temp_dir,
                text=True,
                capture_output=True,
                timeout=scorer.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return ScoreResult(
                score=0.0,
                is_correct=False,
                is_valid=True,
                parsed_answer=candidate,
                problems=[f"Python repair tests timed out after {scorer.timeout_seconds:g}s."],
            )

    if completed.returncode == 0:
        return ScoreResult(
            score=1.0,
            is_correct=True,
            is_valid=True,
            parsed_answer=candidate,
        )

    details = _clip_test_output((completed.stdout or "") + (completed.stderr or ""))
    return ScoreResult(
        score=0.0,
        is_correct=False,
        is_valid=True,
        parsed_answer=candidate,
        problems=[f"Python repair tests failed with exit code {completed.returncode}.", details],
    )


def expected_answer_for(item: EvalItemConfig) -> str | None:
    if item.expected_answer is not None:
        return item.expected_answer
    scorer = item.scorer
    if scorer.expected is not None:
        if isinstance(scorer.expected, (dict, list)):
            return json.dumps(scorer.expected, sort_keys=True)
        return str(scorer.expected)
    if scorer.contains:
        return "contains: " + ", ".join(scorer.contains)
    if scorer.type == "clarification":
        return "clarifies missing information: " + ", ".join(scorer.required_any_groups)
    if scorer.type == "python_tests":
        return "passes configured Python tests"
    if scorer.type == "state_json":
        return "matches configured post-turn state"
    return None


def _extract_final_text(output: str) -> str:
    final_line = re.search(r"(?im)^\s*final answer\s*:\s*(.+?)\s*$", output)
    if final_line:
        return _clean_answer(final_line.group(1))
    return _clean_answer(output.strip())


def _extract_numeric_answer(output: str) -> str | None:
    final = _extract_final_text(output)
    boxed = re.search(r"\\boxed\{([^{}]+)\}", final)
    if boxed:
        final = boxed.group(1)
    matches = re.findall(r"[-+]?\d+(?:\.\d+)?", final.replace(",", ""))
    return matches[-1] if matches else None


def _extract_choice(output: str, choices: dict[str, str]) -> str | None:
    text = _extract_final_text(output)
    letter_match = re.fullmatch(r"\(?([A-Za-z])\)?[.)]?", text.strip())
    if letter_match:
        letter = letter_match.group(1).upper()
        if not choices or letter in {key.upper() for key in choices}:
            return letter

    valid_letters = "".join(
        sorted({key.strip().upper() for key in choices if len(key.strip()) == 1})
    )
    inline_letters = re.escape(valid_letters) if valid_letters else "A-Z"
    inline = re.search(
        rf"(?:answer|choice)\s*(?:is|:)?\s*\(?([{inline_letters}{inline_letters.lower()}])\)?",
        text,
    )
    if inline:
        return inline.group(1).upper()

    normalized = _normalize_text(text)
    matches = [
        letter.upper()
        for letter, value in choices.items()
        if _normalize_text(value) and _normalize_text(value) in normalized
    ]
    return matches[0] if len(set(matches)) == 1 else None


def _strip_code_fence(text: str) -> str:
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else text


def _extract_code_repair_answer(output: str) -> str:
    fenced = re.search(r"```(?:python|py)?\s*(.*?)\s*```", output, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return textwrap.dedent(fenced.group(1)).strip()
    text = _extract_final_text(output)
    inline = re.search(r"`([^`\n]+)`", text)
    if inline:
        return inline.group(1).strip()
    return text.strip()


def _clip_test_output(value: str, limit: int = 1200) -> str:
    text = value.strip()
    if not text:
        return "No test output captured."
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _clean_answer(value: str) -> str:
    return value.strip().strip("`").strip()


def _normalize_text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _format_number(value: float) -> str:
    return str(int(value)) if value.is_integer() else str(value)
