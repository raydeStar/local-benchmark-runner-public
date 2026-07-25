from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from benchrun.adapters.sir_benchmark import LETTERS
from benchrun.integrity import canonical_hash


BASELINE_SUITE = "general-capability-dev-50-v1"
CALCULATOR_ORACLE_SUITE = "general-capability-gsm1k-calculator-oracle-10-v1"
DROP_QUESTION_ONLY_SUITE = "general-capability-drop-question-only-10-v1"
SELECTION_SEED = "sir-thaddeus-general-capability-dev-50-v1"
MAX_DROP_PROMPT_CHARS = 24_000

FORBIDDEN_TOOLS = [
    "web_search",
    "browser_navigate",
    "file_read",
    "file_write",
    "system_execute",
    "screen_capture",
    "tool_ping",
]


@dataclass(frozen=True)
class DatasetSpec:
    category: str
    path: str
    revision: str
    split: str
    name: str | None = None


DATASET_SPECS = (
    DatasetSpec(
        "mmlu_pro",
        "TIGER-Lab/MMLU-Pro",
        "b189ec765aa7ed75c8acfea42df31fdae71f97be",
        "test",
    ),
    DatasetSpec(
        "gsm1k",
        "ScaleAI/gsm1k",
        "bc09569d09a614b9b530edc7f076fb214ac10493",
        "test",
    ),
    DatasetSpec(
        "arc_challenge",
        "allenai/ai2_arc",
        "210d026faf9955653af8916fad021475a3f00453",
        "validation",
        "ARC-Challenge",
    ),
    DatasetSpec(
        "drop",
        "EleutherAI/drop",
        "619386fc7ffe6dace3cc6d3483c69b164ebf6bf3",
        "validation",
    ),
    DatasetSpec(
        "ifeval",
        "google/IFEval",
        "966cd89545d6b6acfd7638bc708b98261ca58e84",
        "train",
    ),
)


def load_frozen_datasets(*, local_files_only: bool = True) -> dict[str, Any]:
    try:
        from datasets import DownloadConfig, load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "General-capability suite construction requires the leaderboard dependencies."
        ) from exc

    loaded: dict[str, Any] = {}
    for spec in DATASET_SPECS:
        download_config = DownloadConfig(local_files_only=local_files_only)
        try:
            loaded[spec.category] = load_dataset(
                spec.path,
                spec.name,
                split=spec.split,
                revision=spec.revision,
                download_config=download_config,
            )
        except Exception as exc:
            mode = "local cache" if local_files_only else "configured source"
            raise RuntimeError(
                f"Could not load {spec.path}@{spec.revision} from the {mode}."
            ) from exc
    return loaded


def select_public_rows(
    datasets: dict[str, Iterable[dict[str, Any]]],
    *,
    excluded_mmlu_ids: set[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    excluded_mmlu_ids = excluded_mmlu_ids or set()
    mmlu_rows = [
        dict(row)
        for row in datasets["mmlu_pro"]
        if str(row.get("question_id")) not in excluded_mmlu_ids
    ]
    selected_mmlu = _select_mmlu_categories(mmlu_rows, 10)
    selected_gsm = stable_select(
        (dict(row) for row in datasets["gsm1k"]),
        count=10,
        identity=lambda row: prompt_sha256(str(row.get("question") or "")),
        salt="gsm1k",
    )
    selected_arc = stable_select(
        (dict(row) for row in datasets["arc_challenge"]),
        count=10,
        identity=lambda row: str(row.get("id") or ""),
        salt="arc-challenge",
    )
    selected_drop = stable_select(
        (
            dict(row)
            for row in datasets["drop"]
            if len(render_drop_prompt(dict(row))) <= MAX_DROP_PROMPT_CHARS
        ),
        count=10,
        identity=lambda row: str(row.get("query_id") or ""),
        salt="drop",
    )
    selected_ifeval = stable_select(
        (dict(row) for row in datasets["ifeval"]),
        count=10,
        identity=lambda row: str(row.get("key") or ""),
        salt="ifeval",
    )
    return {
        "mmlu_pro": selected_mmlu,
        "gsm1k": selected_gsm,
        "arc_challenge": selected_arc,
        "drop": selected_drop,
        "ifeval": selected_ifeval,
    }


def stable_select(
    rows: Iterable[dict[str, Any]],
    *,
    count: int,
    identity: Callable[[dict[str, Any]], str],
    salt: str,
) -> list[dict[str, Any]]:
    ranked: list[tuple[str, str, dict[str, Any]]] = []
    seen: set[str] = set()
    for row in rows:
        row_id = identity(row).strip()
        if not row_id or row_id in seen:
            continue
        seen.add(row_id)
        rank = prompt_sha256(f"{SELECTION_SEED}\0{salt}\0{row_id}")
        ranked.append((rank, row_id, row))
    if len(ranked) < count:
        raise ValueError(f"{salt} contains {len(ranked)} selectable rows; {count} required")
    ranked.sort(key=lambda value: (value[0], value[1]))
    return [row for _, _, row in ranked[:count]]


def _select_mmlu_categories(rows: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        category = str(row.get("category") or "").strip()
        if category:
            grouped.setdefault(category, []).append(row)
    if len(grouped) < count:
        raise ValueError(f"MMLU-Pro exposes {len(grouped)} categories; {count} required")

    ranked_categories = sorted(
        grouped,
        key=lambda category: prompt_sha256(f"{SELECTION_SEED}\0mmlu-category\0{category}"),
    )[:count]
    return [
        stable_select(
            grouped[category],
            count=1,
            identity=lambda row: str(row.get("question_id") or ""),
            salt=f"mmlu-pro:{category}",
        )[0]
        for category in ranked_categories
    ]


def build_eval_config(
    selected: dict[str, list[dict[str, Any]]],
    *,
    repo_path: Path,
    base_url: str,
    model: str,
    quantization: str,
    max_tokens: int,
    context_tokens: int,
) -> dict[str, Any]:
    baseline_items = [
        *(_mmlu_item(row) for row in selected["mmlu_pro"]),
        *(_gsm1k_item(row) for row in selected["gsm1k"]),
        *(_arc_item(row) for row in selected["arc_challenge"]),
        *(_drop_item(row) for row in selected["drop"]),
        *(_ifeval_item(row) for row in selected["ifeval"]),
    ]
    calculator_items = [_gsm1k_item(row, calculator_oracle=True) for row in selected["gsm1k"]]
    drop_question_only_items = [_drop_item(row, question_only=True) for row in selected["drop"]]
    return {
        "providers": {
            "lfm-8b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 120,
                "temperature": 0,
                "max_tokens": max_tokens,
                "max_context_tokens": context_tokens,
                "system_prompt": (
                    "Answer the user's task accurately. Follow the requested response format exactly."
                ),
            }
        },
        "harness": {
            "repo_path": str(repo_path.resolve()),
            "artifact_root": "artifacts/harness",
            "target": "v2",
            "env": {"ST_ROUTING_LATENCY_TRACE": "1"},
            "judge": "none",
            "max_iters": 1,
        },
        "suites": {
            BASELINE_SUITE: {
                "title": "Frozen five-category general-capability development battery",
                "data_kind": "industry-benchmark",
                "items": baseline_items,
            },
            CALCULATOR_ORACLE_SUITE: {
                "title": "GSM1k forced-calculator diagnostic oracle",
                "data_kind": "industry-benchmark",
                "items": calculator_items,
            },
            DROP_QUESTION_ONLY_SUITE: {
                "title": "DROP question-only evidence ablation",
                "data_kind": "industry-benchmark",
                "items": drop_question_only_items,
            },
        },
    }


def build_selection_manifest(
    selected: dict[str, list[dict[str, Any]]],
    *,
    dataset_fingerprints: dict[str, str],
) -> dict[str, Any]:
    public_items: list[dict[str, Any]] = []
    for category, rows in selected.items():
        for row in rows:
            item = _public_item(category, row)
            public_items.append(item)
    public_items.sort(key=lambda item: (item["category"], item["id"]))
    public_payload = {
        "seed": SELECTION_SEED,
        "sources": [
            {
                "category": spec.category,
                "path": spec.path,
                "revision": spec.revision,
                "split": spec.split,
                "name": spec.name,
                "dataset_fingerprint": dataset_fingerprints.get(spec.category),
            }
            for spec in DATASET_SPECS
        ],
        "items": public_items,
    }
    return {
        "schema_version": 1,
        "suite_id": BASELINE_SUITE,
        "contains_expected_answers": False,
        "selection_algorithm": "sha256-rank-v1",
        "selection_seed": SELECTION_SEED,
        "max_drop_prompt_chars": MAX_DROP_PROMPT_CHARS,
        "item_count": len(public_items),
        "category_counts": {
            category: len(rows) for category, rows in sorted(selected.items())
        },
        "fingerprint_sha256": canonical_hash(public_payload),
        **public_payload,
    }


def validate_selection_manifest(actual: dict[str, Any], frozen: dict[str, Any]) -> None:
    keys = (
        "suite_id",
        "contains_expected_answers",
        "selection_algorithm",
        "selection_seed",
        "max_drop_prompt_chars",
        "item_count",
        "category_counts",
        "fingerprint_sha256",
        "sources",
        "items",
    )
    mismatched = [key for key in keys if actual.get(key) != frozen.get(key)]
    if mismatched:
        raise ValueError("Frozen selection drifted: " + ", ".join(mismatched))


def load_excluded_mmlu_ids(suites_root: Path) -> set[str]:
    excluded: set[str] = set()
    for path in sorted(suites_root.glob("mmlu-*.json")):
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        for item in payload.get("items", []):
            if not isinstance(item, dict):
                continue
            value = item.get("question_id") or item.get("id")
            if value is not None:
                excluded.add(str(value))
    return excluded


def prompt_sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def render_mmlu_prompt(row: dict[str, Any]) -> str:
    options = row.get("options") if isinstance(row.get("options"), list) else []
    rendered = "\n".join(
        f"{LETTERS[index]}. {option}" for index, option in enumerate(options[: len(LETTERS)])
    )
    return (
        "Choose the best answer to this MMLU-Pro question. Work briefly if useful, "
        "then put the final choice on its own line as `Final answer: <letter>`.\n\n"
        f"Question: {row.get('question', '')}\nOptions:\n{rendered}"
    )


def render_gsm1k_prompt(row: dict[str, Any], *, calculator_oracle: bool = False) -> str:
    prefix = (
        "Use the calculator tool. Translate the word problem into the required arithmetic, "
        "call the calculator, and use its result. "
        if calculator_oracle
        else "Solve this practical mathematics problem accurately. Work briefly if useful. "
    )
    return (
        f"{prefix}Put the final numeric result on its own line as `Final answer: <number>`.\n\n"
        f"{row.get('question', '')}"
    )


def render_arc_prompt(row: dict[str, Any]) -> str:
    choices = row.get("choices") if isinstance(row.get("choices"), dict) else {}
    labels = choices.get("label") if isinstance(choices.get("label"), list) else []
    texts = choices.get("text") if isinstance(choices.get("text"), list) else []
    rendered = "\n".join(
        f"{label}. {text}" for label, text in zip(labels, texts, strict=False)
    )
    return (
        "Choose the best answer to this ARC-Challenge science question. Work briefly if useful, "
        "then put the final choice on its own line as `Final answer: <letter>`.\n\n"
        f"Question: {row.get('question', '')}\nOptions:\n{rendered}"
    )


def render_drop_prompt(row: dict[str, Any], *, question_only: bool = False) -> str:
    prefix = (
        "Answer the question without its source passage. "
        if question_only
        else "Read the supplied source passage and answer the question from that evidence. "
    )
    passage = "" if question_only else f"\n\nPassage:\n{row.get('passage', '')}"
    return (
        f"{prefix}Put only the short answer on its own line as `Final answer: <answer>`."
        f"{passage}\n\nQuestion: {row.get('question', '')}"
    )


def _mmlu_item(row: dict[str, Any]) -> dict[str, Any]:
    options = row.get("options") if isinstance(row.get("options"), list) else []
    choices = {LETTERS[index]: str(value) for index, value in enumerate(options)}
    expected = _mmlu_answer(row)
    return _base_item(
        item_id=f"mmlu_pro_{row.get('question_id')}",
        bucket="mmlu_pro",
        prompt=render_mmlu_prompt(row),
        expected_answer=expected,
        scorer={
            "type": "multiple_choice",
            "expected": expected,
            "choices": choices,
            "case_sensitive": False,
        },
    )


def _gsm1k_item(row: dict[str, Any], *, calculator_oracle: bool = False) -> dict[str, Any]:
    question = str(row.get("question") or "")
    suffix = "_calculator_oracle" if calculator_oracle else ""
    item = _base_item(
        item_id=f"gsm1k_{prompt_sha256(question)[:16]}{suffix}",
        bucket="gsm1k",
        prompt=render_gsm1k_prompt(row, calculator_oracle=calculator_oracle),
        expected_answer=str(row.get("answer") or ""),
        scorer={"type": "numeric", "expected": row.get("answer"), "tolerance": 0},
    )
    if calculator_oracle:
        item["allowed_tools"] = ["calculator"]
        item["required_tools"] = ["calculator"]
    return item


def _arc_item(row: dict[str, Any]) -> dict[str, Any]:
    choices = row.get("choices") if isinstance(row.get("choices"), dict) else {}
    labels = [str(value) for value in choices.get("label", [])]
    texts = [str(value) for value in choices.get("text", [])]
    rendered_choices = dict(zip(labels, texts, strict=False))
    expected = _arc_answer(row, labels)
    return _base_item(
        item_id=f"arc_challenge_{row.get('id')}",
        bucket="arc_challenge",
        prompt=render_arc_prompt(row),
        expected_answer=expected,
        scorer={
            "type": "multiple_choice",
            "expected": expected,
            "choices": rendered_choices,
            "case_sensitive": False,
        },
    )


def _drop_item(row: dict[str, Any], *, question_only: bool = False) -> dict[str, Any]:
    answers = drop_answers(row)
    suffix = "_question_only" if question_only else ""
    return _base_item(
        item_id=f"drop_{row.get('query_id')}{suffix}",
        bucket="drop",
        prompt=render_drop_prompt(row, question_only=question_only),
        expected_answer=" / ".join("; ".join(answer) for answer in answers),
        scorer={"type": "drop", "expected": [list(answer) for answer in answers]},
    )


def _ifeval_item(row: dict[str, Any]) -> dict[str, Any]:
    return _base_item(
        item_id=f"ifeval_{row.get('key')}",
        bucket="ifeval",
        prompt=str(row.get("prompt") or ""),
        expected_answer="satisfies official IFEval constraints",
        scorer={"type": "ifeval", "expected": dict(row)},
    )


def _base_item(
    *,
    item_id: str,
    bucket: str,
    prompt: str,
    expected_answer: str,
    scorer: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": bucket,
        "bucket": bucket,
        "title": f"{bucket} frozen development item",
        "prompt": prompt,
        "expected_answer": expected_answer,
        "allowed_tools": [],
        "required_tools": [],
        "forbidden_tools": list(FORBIDDEN_TOOLS),
        "data_kind": "industry-benchmark",
        "scorer": scorer,
    }


def _public_item(category: str, row: dict[str, Any]) -> dict[str, Any]:
    if category == "mmlu_pro":
        item_id = f"mmlu_pro_{row.get('question_id')}"
        prompt = render_mmlu_prompt(row)
    elif category == "gsm1k":
        question = str(row.get("question") or "")
        item_id = f"gsm1k_{prompt_sha256(question)[:16]}"
        prompt = render_gsm1k_prompt(row)
    elif category == "arc_challenge":
        item_id = f"arc_challenge_{row.get('id')}"
        prompt = render_arc_prompt(row)
    elif category == "drop":
        item_id = f"drop_{row.get('query_id')}"
        prompt = render_drop_prompt(row)
    elif category == "ifeval":
        item_id = f"ifeval_{row.get('key')}"
        prompt = str(row.get("prompt") or "")
    else:
        raise ValueError(f"Unknown category {category!r}")
    result = {"id": item_id, "category": category, "prompt_sha256": prompt_sha256(prompt)}
    if category == "gsm1k":
        result["calculator_oracle_prompt_sha256"] = prompt_sha256(
            render_gsm1k_prompt(row, calculator_oracle=True)
        )
    if category == "drop":
        result["question_only_prompt_sha256"] = prompt_sha256(
            render_drop_prompt(row, question_only=True)
        )
    return result


def _mmlu_answer(row: dict[str, Any]) -> str:
    answer = str(row.get("answer") or "").strip().upper()
    if answer in LETTERS:
        return answer
    index = row.get("answer_index")
    if isinstance(index, int) and 0 <= index < len(LETTERS):
        return LETTERS[index]
    raise ValueError(f"MMLU-Pro row {row.get('question_id')} has no valid answer")


def _arc_answer(row: dict[str, Any], labels: list[str]) -> str:
    answer = str(row.get("answerKey") or "").strip()
    if answer in labels:
        return answer
    if answer.isdigit():
        index = int(answer) - 1
        if 0 <= index < len(labels):
            return labels[index]
    raise ValueError(f"ARC row {row.get('id')} has no valid answer")


def drop_answers(row: dict[str, Any]) -> list[tuple[str, ...]]:
    validated = row.get("validated_answers")
    candidates = [row.get("answer")]
    if isinstance(validated, dict):
        numbers = validated.get("number") or []
        dates = validated.get("date") or []
        spans = validated.get("spans") or []
        for index in range(min(len(numbers), len(dates), len(spans))):
            candidates.append(
                {"number": numbers[index], "date": dates[index], "spans": spans[index]}
            )
    answers: list[tuple[str, ...]] = []
    for candidate in candidates:
        parsed = _parse_drop_answer(candidate)
        if parsed and parsed not in answers:
            answers.append(parsed)
    if not answers:
        raise ValueError(f"DROP row {row.get('query_id')} has no valid answer")
    return answers


def _parse_drop_answer(value: Any) -> tuple[str, ...]:
    if not isinstance(value, dict):
        return ()
    number = str(value.get("number") or "")
    if number:
        return (number,)
    spans = value.get("spans")
    if isinstance(spans, list) and spans:
        return tuple(str(span) for span in spans)
    date = value.get("date") if isinstance(value.get("date"), dict) else {}
    rendered = " ".join(
        str(date.get(part) or "") for part in ("day", "month", "year")
    ).strip()
    return (rendered,) if rendered else ()
