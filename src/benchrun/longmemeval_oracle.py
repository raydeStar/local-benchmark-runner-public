from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml

from benchrun.eval_config import EvalConfig
from benchrun.integrity import canonical_hash


DATASET_ID = "xiaowu0162/longmemeval-cleaned"
DATASET_REVISION = "98d7416c24c778c2fee6e6f3006e7a073259d48f"
DATASET_FILE = "longmemeval_oracle.json"
UPSTREAM_CODE_REVISION = "9e0b455f4ef0e2ab8f2e582289761153549043fc"
SUITE_ID = "longmemeval-oracle-screen-7-v1"
SELECTION_SEED = "sir-thaddeus-longmemeval-oracle-screen-v1"
MAX_PROMPT_CHARS = 24_000
BUCKETS = (
    "single-session-user",
    "single-session-assistant",
    "single-session-preference",
    "multi-session",
    "knowledge-update",
    "temporal-reasoning",
    "abstention",
)


def load_frozen_oracle_rows(*, local_files_only: bool = True) -> list[dict[str, Any]]:
    try:
        from huggingface_hub import hf_hub_download
    except ImportError as exc:
        raise RuntimeError(
            "LongMemEval suite construction requires leaderboard dependencies."
        ) from exc

    path = hf_hub_download(
        repo_id=DATASET_ID,
        filename=DATASET_FILE,
        repo_type="dataset",
        revision=DATASET_REVISION,
        local_files_only=local_files_only,
    )
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, list) or len(payload) != 500:
        raise ValueError("Pinned LongMemEval oracle source must contain exactly 500 rows.")
    return [dict(row) for row in payload]


def select_oracle_screen(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    candidates: dict[str, list[dict[str, Any]]] = {bucket: [] for bucket in BUCKETS}
    for source in rows:
        row = dict(source)
        _validate_source_row(row)
        bucket = _bucket(row)
        if bucket not in candidates:
            continue
        prompt = render_oracle_prompt(row)
        if len(prompt) > MAX_PROMPT_CHARS:
            continue
        candidates[bucket].append(row)

    selected: list[dict[str, Any]] = []
    for bucket in BUCKETS:
        ranked = sorted(
            candidates[bucket],
            key=lambda row: _rank(bucket, str(row["question_id"])),
        )
        if not ranked:
            raise ValueError(f"No context-fitting LongMemEval row was available for {bucket}.")
        selected.append(ranked[0])
    return selected


def build_oracle_screen_config(
    rows: Iterable[Mapping[str, Any]],
    *,
    repo_path: Path,
    base_url: str = "http://127.0.0.1:1234/v1",
    model: str = "liquid/lfm2.5-1.2b",
    quantization: str = "Q4_K_M",
) -> dict[str, Any]:
    selected = select_oracle_screen(rows)
    items = []
    for row in selected:
        answer = str(row["answer"]).strip()
        bucket = _bucket(row)
        items.append(
            {
                "id": f"longmemeval_{bucket.replace('-', '_')}_{_opaque_id(row)[:12]}",
                "bucket": bucket,
                "prompt": render_oracle_prompt(row),
                "allowed_tools": [],
                "forbidden_tools": [],
                "integrity_canaries": [answer] if len(answer) >= 8 else [],
                "data_kind": "public-benchmark-oracle-prerequisite",
                "scorer": {
                    "type": "qa_f1",
                    "expected": answer,
                    "min_score": 0.8,
                    "max_chars": 500,
                    "case_sensitive": False,
                },
            }
        )

    payload = {
        "providers": {
            "lfm-1.2b-local": {
                "type": "local",
                "base_url": base_url,
                "model": model,
                "quantization": quantization,
                "timeout_seconds": 180,
                "temperature": 0,
                "max_tokens": 128,
                "system_prompt": "Answer directly and concisely.",
                "max_context_tokens": 8192,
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
            SUITE_ID: {
                "title": "LongMemEval oracle-history prerequisite screen",
                "data_kind": "public-benchmark-oracle-prerequisite",
                "network_policy": "local_only",
                "items": items,
            }
        },
    }
    EvalConfig.model_validate(payload)
    return payload


def build_public_selection(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    selected = select_oracle_screen(rows)
    items = [
        {
            "case_ref": _opaque_id(row),
            "bucket": _bucket(row),
            "prompt_chars": len(render_oracle_prompt(row)),
            "session_count": len(row["haystack_sessions"]),
        }
        for row in selected
    ]
    payload = {
        "schema_version": 1,
        "suite_id": SUITE_ID,
        "source": DATASET_ID,
        "source_revision": DATASET_REVISION,
        "source_file": DATASET_FILE,
        "upstream_code_revision": UPSTREAM_CODE_REVISION,
        "license": "MIT",
        "selection_seed": SELECTION_SEED,
        "selection_algorithm": "one-per-seven-buckets-sha256-rank-v1",
        "max_prompt_chars": MAX_PROMPT_CHARS,
        "item_count": len(items),
        "contains_questions": False,
        "contains_answers": False,
        "contains_history": False,
        "answer_turn_labels_removed": True,
        "leaderboard_comparable": False,
        "items": items,
    }
    payload["fingerprint_sha256"] = canonical_hash(payload)
    return payload


def write_oracle_screen(
    rows: Iterable[Mapping[str, Any]],
    *,
    repo_path: Path,
    config_out: Path,
    selection_out: Path,
) -> None:
    rows = list(rows)
    config = build_oracle_screen_config(rows, repo_path=repo_path)
    selection = build_public_selection(rows)
    config_out.parent.mkdir(parents=True, exist_ok=True)
    selection_out.parent.mkdir(parents=True, exist_ok=True)
    config_out.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    selection_out.write_text(json.dumps(selection, indent=2) + "\n", encoding="utf-8")


def render_oracle_prompt(row: Mapping[str, Any]) -> str:
    sessions = sorted(
        zip(row["haystack_dates"], row["haystack_sessions"], strict=True),
        key=lambda pair: str(pair[0]),
    )
    rendered_sessions = []
    for index, (date, session) in enumerate(sessions, start=1):
        safe_session = [_strip_answer_labels(turn) for turn in session]
        rendered_sessions.append(
            f"### Session {index}:\nSession Date: {date}\n"
            f"Session Content:\n{json.dumps(safe_session, ensure_ascii=False)}"
        )
    history = "\n\n".join(rendered_sessions)
    return (
        "I will give you several history chats between you and a user. "
        "Answer the question using only the relevant chat history. If the history "
        "does not support an answer, say so. Give only the concise answer, without "
        "explanation.\n\n"
        f"History Chats:\n\n{history}\n\n"
        f"Current Date: {row['question_date']}\n"
        f"Question: {row['question']}\n"
        "Answer:"
    )


def _strip_answer_labels(turn: Mapping[str, Any]) -> dict[str, Any]:
    return {
        key: deepcopy(value)
        for key, value in turn.items()
        if key not in {"has_answer", "answer"}
    }


def _bucket(row: Mapping[str, Any]) -> str:
    question_id = str(row.get("question_id") or "")
    return "abstention" if question_id.endswith("_abs") else str(row["question_type"])


def _opaque_id(row: Mapping[str, Any]) -> str:
    return hashlib.sha256(str(row["question_id"]).encode("utf-8")).hexdigest()


def _rank(bucket: str, question_id: str) -> str:
    value = f"{SELECTION_SEED}\0{bucket}\0{question_id}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _validate_source_row(row: Mapping[str, Any]) -> None:
    required = {
        "answer",
        "haystack_dates",
        "haystack_sessions",
        "question",
        "question_date",
        "question_id",
        "question_type",
    }
    missing = sorted(required - row.keys())
    if missing:
        raise ValueError("LongMemEval row is missing: " + ", ".join(missing))
    if len(row["haystack_dates"]) != len(row["haystack_sessions"]):
        raise ValueError("LongMemEval session dates and sessions must align.")
