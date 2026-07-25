from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from benchrun.config import HarnessBenchmarkConfig
from benchrun.models import CaseResult, RunRecord, read_run_record, write_json
from benchrun.sir_parser import parse_sir_artifacts
from benchrun.util import copy_tree, git_dirty, git_sha, run_process, timestamped_run_dir, utc_now


LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def run_sir_thaddeus_benchmark(
    *,
    name: str,
    config: HarnessBenchmarkConfig,
    label: str,
    runs_dir: Path,
) -> Path:
    source_record = read_run_record(config.source_run)
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    generated_root = run_dir / "generated-suites"
    copied_root = run_dir / "artifacts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    copied_root.mkdir(parents=True, exist_ok=True)

    samples = load_reference_samples(config.source_run, limit=config.limit)
    fixtures = [
        benchmark_fixture(sample, config=config, source_record=source_record, index=index)
        for index, sample in enumerate(samples, start=1)
    ]
    samples_by_id = {
        str(fixture["id"]): sample
        for fixture, sample in zip(fixtures, samples, strict=True)
    }
    suite_dir = generated_root / config.suite
    suite_dir.mkdir(parents=True, exist_ok=True)
    for index, fixture in enumerate(fixtures, start=1):
        path = suite_dir / f"{index:03d}_{fixture['id']}.json"
        path.write_text(json.dumps(fixture, indent=2), encoding="utf-8")

    artifact_root = _artifact_root(config.repo_path, config.artifact_root)
    before = _known_artifact_dirs(artifact_root)
    command = _build_command(config, generated_root)

    started = utc_now()
    code, stdout, stderr = run_process(command, config.repo_path, config.env)
    ended = utc_now()

    (raw_dir / "stdout.txt").write_text(stdout, encoding="utf-8")
    (raw_dir / "stderr.txt").write_text(stderr, encoding="utf-8")

    copied_artifacts: list[str] = []
    for artifact_dir in _new_artifact_dirs(artifact_root, before):
        destination = copied_root / artifact_dir.name
        copy_tree(artifact_dir, destination)
        copied_artifacts.append(str(destination))

    buckets = {f"{config.suite}/{fixture['id']}": _bucket_for_family(_benchmark_family(config, source_record)) for fixture in fixtures}
    cases = parse_sir_artifacts(copied_root, buckets)
    family = _benchmark_family(config, source_record)
    if family == "IFEval":
        cases = _score_ifeval_cases(cases, samples_by_id)
    elif _is_aime_family(family):
        cases = _score_aime_cases(cases, samples_by_id)
    elif _is_multiple_choice_family(family):
        cases = _score_multiple_choice_cases(cases, samples_by_id)
    expected = config.expected_samples or source_record.metadata.get("expected_samples")
    record = RunRecord(
        label=label,
        target=name,
        adapter="sir-thaddeus-benchmark",
        git_sha=git_sha(config.repo_path),
        git_dirty=git_dirty(config.repo_path),
        command=[" ".join(command)],
        exit_code=code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(artifact_root),
        copied_artifact_path=str(copied_root),
        stdout_path=str(raw_dir / "stdout.txt"),
        stderr_path=str(raw_dir / "stderr.txt"),
        cases=cases,
        metadata={
            "reference_name": name,
            "source_reference_run": str(config.source_run),
            "generated_suite_root": str(generated_root),
            "generated_suite": config.suite,
            "generated_samples": len(fixtures),
            "copied_artifacts": copied_artifacts,
            "model": _read_sir_model(),
            "benchmark_family": family,
            "official_task": config.official_task or source_record.metadata.get("official_task"),
            "dataset": config.dataset or source_record.metadata.get("dataset"),
            "expected_samples": int(expected) if expected is not None else None,
            "score_kind": "sir_thaddeus_harness_overall_score",
            **_score_metadata_for_family(family),
            "leaderboard_comparable": _leaderboard_comparable_for_family(family),
            "methodology": config.methodology
            or f"Generated Sir Thaddeus harness suite from logged {family} samples; score is Sir harness quality, not raw lm-eval accuracy.",
            "notes": config.notes
            or "This fills the harness-after column for apples-to-apples prompt routing through Sir Thaddeus. It is not an official leaderboard score.",
        },
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def load_reference_samples(source_run: Path, *, limit: int | None = None) -> list[dict[str, Any]]:
    sample_files = sorted(source_run.rglob("samples_*.jsonl"))
    samples: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for path in sample_files:
        for sample in _iter_jsonl_samples(path):
            key = (str(path), str(sample.get("doc_id") if sample.get("doc_id") is not None else len(samples)))
            if key in seen:
                continue
            seen.add(key)
            sample["_sample_path"] = str(path)
            samples.append(sample)
            if limit is not None and len(samples) >= limit:
                return samples
    if samples:
        return samples
    return _load_swebench_samples(source_run, limit=limit)


def _iter_jsonl_samples(path: Path):
    pending: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() and not pending:
            continue
        pending.append(line)
        candidate = "\\n".join(pending)
        try:
            yield json.loads(candidate)
            pending = []
        except json.JSONDecodeError:
            continue
    if pending:
        yield json.loads("\\n".join(pending))


def benchmark_fixture(
    sample: dict[str, Any],
    *,
    config: HarnessBenchmarkConfig,
    source_record: RunRecord,
    index: int,
) -> dict[str, Any]:
    prompt = _prompt_for_sample(sample)
    answers = _answers_for_sample(sample)
    answer_text = ", ".join(answers) if answers else "the correct answer"
    test_id = _fixture_id(_benchmark_family(config, source_record), sample, index)
    family = _benchmark_family(config, source_record)
    return {
        "id": test_id,
        "name": f"{family} harness sample {index}",
        "rubric_profile": _rubric_for_family(family),
        "user_message": _user_message_for_family(family, prompt, config.allowed_tools),
        "allowed_tools": list(config.allowed_tools),
        "mode": "live",
        "assertions": {
            "required_tools": [],
            "forbidden_tools": [
                "web_search",
                "browser_navigate",
                "file_read",
                "file_write",
                "system_execute",
                "screen_capture",
                "tool_ping",
            ],
            "allowed_tools_only": True,
            "require_structured_errors": True,
            "require_no_hallucinated_citations": True,
        },
        "expectations": {
            "required_keywords": [] if family == "IFEval" else answers[:2],
            "forbidden_keywords": [
                "as an ai",
                "cannot answer",
                "not enough information",
                "web search",
                "tool",
            ],
            "max_response_chars": config.max_response_chars,
        },
        "min_score": config.min_score,
        "patch_targets": {
            "tier1_targets": [
                "packages/agent/SirThaddeus.Agent/Routing/",
                "packages/agent/SirThaddeus.Agent/PostProcessing/",
            ],
            "tier2_targets": ["packages/agent/SirThaddeus.Agent/"],
            "tier3_targets": ["packages/"],
        },
        "stub": {},
        "metadata": {
            "source_doc_id": sample.get("doc_id"),
            "source_sample_path": sample.get("_sample_path"),
            "expected_answer": answer_text,
        },
    }


def _prompt_for_sample(sample: dict[str, Any]) -> str:
    arguments = sample.get("arguments")
    if isinstance(arguments, dict):
        first = arguments.get("gen_args_0")
        if isinstance(first, dict) and isinstance(first.get("arg_0"), str):
            return first["arg_0"].strip()

    doc = sample.get("doc")
    if isinstance(doc, dict):
        if isinstance(doc.get("prompt"), str):
            return doc["prompt"].strip()
        if isinstance(doc.get("problem_statement"), str):
            repo = str(doc.get("repo") or "").strip()
            issue = doc["problem_statement"].strip()
            return (
                f"Repository: {repo}\n"
                "Task: This is a SWE-bench Verified issue. Without using tools or editing files, "
                "identify the most likely source-code change needed. Be specific about the affected behavior.\n\n"
                f"Issue:\n{issue}\n\n"
                "Answer with a concise diagnosis and implementation plan."
            )
        if isinstance(doc.get("problem"), str):
            return f"Question: {doc['problem']}\nAnswer:"
        if isinstance(doc.get("Question"), str):
            choices = _gpqa_choices(doc)
            return f"What is the correct answer to this question: {doc['Question'].strip()}\n\nChoices:\n{choices}\nAnswer:"
        if isinstance(doc.get("question"), str):
            choices = _mmlu_choices(doc)
            return f"{doc['question'].strip()}\n{choices}\nAnswer:"

    return str(sample.get("target") or "").strip()


def _answers_for_sample(sample: dict[str, Any]) -> list[str]:
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    answers: list[str] = []
    if isinstance(doc, dict) and isinstance(doc.get("instruction_id_list"), list):
        return []

    if isinstance(doc.get("answer"), str):
        answers.append(doc["answer"].strip())

    if isinstance(doc.get("Correct Answer"), str):
        answers.append(doc["Correct Answer"].strip())

    if isinstance(doc.get("choices"), list) and isinstance(doc.get("answer"), int):
        index = int(doc["answer"])
        if 0 <= index < len(doc["choices"]):
            answers.append(str(doc["choices"][index]).strip())
            answers.append(LETTERS[index])

    target = sample.get("target")
    if isinstance(target, str):
        normalized_target = target.strip()
        if re.fullmatch(r"\d+", normalized_target) and isinstance(doc.get("choices"), list):
            index = int(normalized_target)
            choices = doc["choices"]
            if 0 <= index < len(choices):
                answers.append(str(choices[index]).strip())
                answers.append(LETTERS[index])
        else:
            answers.append(normalized_target)

    if isinstance(doc.get("patch"), str):
        answers.extend(_patch_keywords(doc["patch"]))

    return _dedupe(answer for answer in answers if answer)


def _user_message_for_family(
    family: str, prompt: str, allowed_tools: list[str] | None = None
) -> str:
    if family == "IFEval":
        return prompt
    # Tool-augmented lanes INSTRUCT the model to use its tools (standard
    # agentic prompting; carries no answer information). Measured 2026-07-03:
    # a passive "the tool is available" hint got ZERO tool calls in 30 AIME
    # items from a 1.2B model, while the imperative python-probe phrasing gets
    # consistent tool use — small models need the imperative. No-tools lanes
    # are unchanged.
    if allowed_tools:
        tools = ", ".join(allowed_tools)
        return (
            "Answer this benchmark item through Sir Thaddeus. "
            f"Use the {tools} tool to compute your answer: write a short Python "
            "script that ends with print(<final value>) for the arithmetic, "
            "enumeration, or search this problem needs - do not try to do the "
            "math in your head. After the tool returns, put the final answer on "
            "its own line as `Final answer: <answer>`.\n\n"
            f"{prompt}"
        )
    return (
        "Answer this benchmark item through Sir Thaddeus. Work briefly if useful. "
        "Put the final answer on its own line as `Final answer: <answer>`.\n\n"
        f"{prompt}"
    )


def _score_metadata_for_family(family: str) -> dict[str, str]:
    if family == "IFEval":
        return {"score_kind": "averaged_strict_loose_accuracy"}
    if _is_aime_family(family):
        return {"score_kind": "exact_match"}
    if _is_multiple_choice_family(family):
        return {"score_kind": "multiple_choice_accuracy"}
    return {"score_kind": "sir_thaddeus_harness_overall_score"}


def _leaderboard_comparable_for_family(family: str) -> bool:
    return family == "IFEval" or _is_aime_family(family) or _is_multiple_choice_family(family)


def _is_aime_family(family: str) -> bool:
    return "aime" in family.lower()


def _is_multiple_choice_family(family: str) -> bool:
    lower = family.lower()
    return "gpqa" in lower or "mmlu" in lower


def _score_aime_cases(cases: list[CaseResult], samples_by_id: dict[str, dict[str, Any]]) -> list[CaseResult]:
    scored_cases: list[CaseResult] = []
    for case in cases:
        sample = samples_by_id.get(case.test_id)
        expected = _aime_expected_answer(sample if isinstance(sample, dict) else {})
        parsed = _extract_aime_answer(case.final_response or "")
        if expected is None:
            case.status = "error"
            case.passed = False
            case.overall_score = None
            case.problems.append("No AIME expected answer found for this Sir response.")
            scored_cases.append(case)
            continue

        passed = parsed == expected
        case.expected_answer = expected
        case.parsed_answer = parsed
        case.metric_scores = {"exact_match": 1.0 if passed else 0.0}
        case.overall_score = 1.0 if passed else 0.0
        case.threshold = None
        case.profile = "aime_exact_match"
        case.passed = passed
        case.status = "pass" if passed else "fail"
        if not passed:
            case.problems.append(f"Expected AIME answer {expected}; parsed {parsed or 'no numeric answer'}.")
        scored_cases.append(case)
    return scored_cases


def _aime_expected_answer(sample: dict[str, Any]) -> str | None:
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    candidates = []
    if isinstance(doc, dict):
        candidates.extend([doc.get("answer"), doc.get("Answer")])
    candidates.append(sample.get("target"))
    for candidate in candidates:
        normalized = _normalize_aime_answer(candidate)
        if normalized is not None:
            return normalized
    return None


def _extract_aime_answer(text: str) -> str | None:
    final_answer_matches = re.findall(r"final\s+answer\s*[:\-]\s*([^\n\r]+)", text, flags=re.IGNORECASE)
    for match in reversed(final_answer_matches):
        normalized = _last_normalized_integer(match)
        if normalized is not None:
            return normalized

    boxed_matches = re.findall(r"\\boxed\{([^}]+)\}", text)
    for match in reversed(boxed_matches):
        normalized = _last_normalized_integer(match)
        if normalized is not None:
            return normalized

    return _last_normalized_integer(text)


def _last_normalized_integer(text: Any) -> str | None:
    matches = re.findall(r"(?<![\w.])-?\d{1,6}(?![\w.])", str(text).replace(",", ""))
    for match in reversed(matches):
        normalized = _normalize_aime_answer(match)
        if normalized is not None:
            return normalized
    return None


def _normalize_aime_answer(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if not re.fullmatch(r"-?\d+", text):
        return None
    return str(int(text))


def _score_multiple_choice_cases(cases: list[CaseResult], samples_by_id: dict[str, dict[str, Any]]) -> list[CaseResult]:
    scored_cases: list[CaseResult] = []
    for case in cases:
        sample = samples_by_id.get(case.test_id)
        expected = _expected_choice_letter(sample if isinstance(sample, dict) else {})
        parsed = _extract_choice_answer(case.final_response or "", sample if isinstance(sample, dict) else {})
        if expected is None:
            case.status = "error"
            case.passed = False
            case.overall_score = None
            case.problems.append("No multiple-choice expected answer found for this Sir response.")
            scored_cases.append(case)
            continue

        passed = parsed == expected
        case.expected_answer = expected
        case.parsed_answer = parsed
        case.metric_scores = {"multiple_choice_accuracy": 1.0 if passed else 0.0}
        case.overall_score = 1.0 if passed else 0.0
        case.threshold = None
        case.profile = "multiple_choice_accuracy"
        case.passed = passed
        case.status = "pass" if passed else "fail"
        if not passed:
            case.problems.append(f"Expected choice {expected}; parsed {parsed or 'no choice'}.")
        scored_cases.append(case)
    return scored_cases


def _expected_choice_letter(sample: dict[str, Any]) -> str | None:
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    candidates = [sample.get("target")]
    if isinstance(doc, dict):
        candidates.extend([doc.get("answer"), doc.get("Answer")])
        index = doc.get("answer_index")
        if isinstance(index, int) and 0 <= index < len(LETTERS):
            candidates.append(LETTERS[index])
    for candidate in candidates:
        letter = _normalize_choice_letter(candidate)
        if letter is not None:
            return letter
    return None


def _extract_choice_answer(text: str, sample: dict[str, Any]) -> str | None:
    patterns = [
        r"<answer>\s*\(?([A-Z])\)?\s*</answer>",
        r"\\boxed\{\s*\(?([A-Z])\)?\s*\}",
        r"final\s+answer\s*[:\-]\s*\(?([A-Z])\)?\b",
        r"answer\s+is\s*\(?([A-Z])\)?\b",
        r"option\b\s*\(?([A-Z])\)?\b",
        r"choice\b\s*\(?([A-Z])\)?\b",
    ]
    for pattern in patterns:
        matches = re.findall(pattern, text, flags=re.IGNORECASE)
        for match in reversed(matches):
            letter = _normalize_choice_letter(match)
            if letter is not None:
                return letter

    stripped = re.sub(r"<[^>]+>", " ", text).strip()
    letter = _normalize_choice_letter(stripped)
    if letter is not None:
        return letter

    return _choice_letter_from_answer_text(text, sample)


def _choice_letter_from_answer_text(text: str, sample: dict[str, Any]) -> str | None:
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    choices = doc.get("choices") or doc.get("options") if isinstance(doc, dict) else None
    if not isinstance(choices, list):
        return None
    haystack = _normalize_choice_text(_final_answer_segment(text))
    if not haystack:
        return None
    for index, choice in enumerate(choices[: len(LETTERS)]):
        normalized_choice = _normalize_choice_text(choice)
        if normalized_choice and normalized_choice in haystack:
            return LETTERS[index]
    return None


def _final_answer_segment(text: str) -> str:
    matches = re.findall(r"final\s+answer\s*[:\-]\s*([^\n\r]+)", text, flags=re.IGNORECASE)
    if matches:
        return matches[-1]
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else text


def _normalize_choice_letter(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    match = re.fullmatch(r"\(?([A-Z])\)?\.?", text)
    if match and match.group(1) in LETTERS:
        return match.group(1)
    return None


def _normalize_choice_text(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _score_ifeval_cases(cases: list[CaseResult], samples_by_id: dict[str, dict[str, Any]]) -> list[CaseResult]:
    from lm_eval.tasks.ifeval.utils import process_results

    scored_cases: list[CaseResult] = []
    for case in cases:
        sample = samples_by_id.get(case.test_id)
        doc = sample.get("doc") if isinstance(sample, dict) else None
        if not isinstance(doc, dict):
            case.status = "error"
            case.passed = False
            case.overall_score = None
            case.problems.append("No IFEval source doc found for this Sir response.")
            scored_cases.append(case)
            continue

        response = case.final_response or ""
        metrics = process_results(doc, [response])
        prompt_strict = bool(metrics["prompt_level_strict_acc"])
        prompt_loose = bool(metrics["prompt_level_loose_acc"])
        inst_strict = _mean_bool(metrics["inst_level_strict_acc"])
        inst_loose = _mean_bool(metrics["inst_level_loose_acc"])
        metric_scores = {
            "prompt_level_strict_acc,none": 1.0 if prompt_strict else 0.0,
            "inst_level_strict_acc,none": inst_strict,
            "prompt_level_loose_acc,none": 1.0 if prompt_loose else 0.0,
            "inst_level_loose_acc,none": inst_loose,
        }
        overall = sum(metric_scores.values()) / len(metric_scores)
        metric_scores["ifeval_average"] = overall
        case.metric_scores = metric_scores
        case.overall_score = overall
        case.threshold = None
        case.profile = "ifeval"
        case.passed = prompt_strict
        case.status = "pass" if prompt_strict else "fail"
        scored_cases.append(case)
    return scored_cases


def _mean_bool(values: Any) -> float:
    if not isinstance(values, list) or not values:
        return 0.0
    return sum(1 for value in values if value) / len(values)


def _mmlu_choices(doc: dict[str, Any]) -> str:
    choices = doc.get("choices")
    if not isinstance(choices, list):
        return ""
    return "\n".join(f"{LETTERS[index]}. {choice}" for index, choice in enumerate(choices[: len(LETTERS)]))


def _gpqa_choices(doc: dict[str, Any]) -> str:
    values = [
        doc.get("Incorrect Answer 3"),
        doc.get("Incorrect Answer 1"),
        doc.get("Incorrect Answer 2"),
        doc.get("Correct Answer"),
    ]
    return "\n".join(
        f"({LETTERS[index]}) {str(value).strip()}"
        for index, value in enumerate(values)
        if value is not None and str(value).strip()
    )


def _fixture_id(family: str, sample: dict[str, Any], index: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", family.lower()).strip("_") or "benchmark"
    doc_id = str(sample.get("doc_id") if sample.get("doc_id") is not None else index)
    doc = sample.get("doc") if isinstance(sample.get("doc"), dict) else {}
    subject = ""
    if isinstance(doc, dict):
        subject = str(doc.get("category") or doc.get("Subdomain") or "").strip()
    subject_slug = re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_")
    doc_parts = [part for part in (subject_slug, doc_id.lower()) if part]
    doc_slug = re.sub(r"[^a-z0-9]+", "_", "_".join(doc_parts)).strip("_") or str(index)
    return f"{slug}_{doc_slug}"


def _benchmark_family(config: HarnessBenchmarkConfig, source_record: RunRecord) -> str:
    return str(config.benchmark_family or source_record.metadata.get("benchmark_family") or source_record.target)


def _rubric_for_family(family: str) -> str:
    lower = family.lower()
    if "swe" in lower or "coding" in lower:
        return "coding"
    return "general"


def _load_swebench_samples(source_run: Path, *, limit: int | None = None) -> list[dict[str, Any]]:
    try:
        source_record = read_run_record(source_run)
    except Exception:
        return []
    family = str(source_record.metadata.get("benchmark_family") or source_record.target)
    if "swe" not in family.lower():
        return []
    instance_ids = [case.test_id for case in source_record.cases if case.test_id and case.test_id != "summary"]
    if limit is not None:
        instance_ids = instance_ids[:limit]
    if not instance_ids:
        return []
    try:
        from datasets import load_dataset
    except Exception as exc:
        raise RuntimeError("SWE-bench harness samples require the `datasets` package.") from exc

    dataset = load_dataset("princeton-nlp/SWE-bench_Verified", split="test")
    wanted = set(instance_ids)
    by_id = {str(row["instance_id"]): row for row in dataset if str(row["instance_id"]) in wanted}
    samples = []
    for index, instance_id in enumerate(instance_ids):
        row = by_id.get(instance_id)
        if row is None:
            continue
        samples.append(
            {
                "doc_id": instance_id,
                "doc": dict(row),
                "target": "",
                "_sample_path": "hf://princeton-nlp/SWE-bench_Verified/test",
            }
        )
        if limit is not None and len(samples) >= limit:
            break
    return samples


def _patch_keywords(patch: str) -> list[str]:
    keywords: list[str] = []
    for match in re.finditer(r"diff --git a/([^ \n]+) b/([^ \n]+)", patch):
        path = match.group(2)
        keywords.append(Path(path).name)
        stem = Path(path).stem
        if stem:
            keywords.append(stem)
    for token in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{4,}\b", patch):
        if token in {"index", "return", "False", "True", "self", "class", "def"}:
            continue
        keywords.append(token)
        if len(keywords) >= 6:
            break
    return keywords[:4]


def _bucket_for_family(family: str) -> str:
    lower = family.lower()
    if "aime" in lower or "math" in lower:
        return "aime-style-math"
    if "gpqa" in lower:
        return "gpqa-style-science"
    if "swe" in lower:
        return "swe-style-coding"
    return "industry-benchmark"


def _build_command(config: HarnessBenchmarkConfig, suites_root: Path) -> list[str]:
    return [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        ".\\dev\\harness.ps1",
        "run",
        "--suites-root",
        str(suites_root.resolve()),
        "--suite",
        config.suite,
        "--judge",
        config.judge,
        "--max-iters",
        str(config.max_iters),
    ]


def _artifact_root(repo_path: Path, artifact_root: Path) -> Path:
    return artifact_root if artifact_root.is_absolute() else repo_path / artifact_root


def _known_artifact_dirs(root: Path) -> set[Path]:
    if not root.exists():
        return set()
    return {path.resolve() for path in root.iterdir() if path.is_dir()}


def _new_artifact_dirs(root: Path, before: set[Path]) -> list[Path]:
    if not root.exists():
        return []
    candidates = [path for path in root.iterdir() if path.is_dir() and path.resolve() not in before]
    return sorted(candidates, key=lambda path: path.stat().st_mtime)


def _dedupe(values) -> list[str]:
    return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))


def _read_sir_model() -> str | None:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    settings = Path(local_app_data) / "SirThaddeus" / "settings.json"
    if not settings.exists():
        return None
    try:
        payload = json.loads(settings.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    llm = payload.get("llm") or {}
    model = llm.get("model")
    return str(model) if model else None
