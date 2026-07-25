from __future__ import annotations

from pathlib import Path

from benchrun.longmemeval_oracle import (
    BUCKETS,
    MAX_PROMPT_CHARS,
    build_oracle_screen_config,
    build_public_selection,
    render_oracle_prompt,
    select_oracle_screen,
)


def _row(bucket: str, index: int = 0, *, answer_label: bool = True) -> dict:
    question_id = f"{bucket}-{index}"
    question_type = bucket
    if bucket == "abstention":
        question_id += "_abs"
        question_type = "single-session-user"
    turn = {"role": "user", "content": f"fact {bucket} {index}"}
    if answer_label:
        turn["has_answer"] = True
    return {
        "question_id": question_id,
        "question_type": question_type,
        "question": f"What is the fact for {bucket}?",
        "answer": f"fact {bucket} {index}",
        "question_date": "2026/01/02 (Fri) 12:00",
        "haystack_dates": ["2026/01/01 (Thu) 12:00"],
        "haystack_sessions": [[turn, {"role": "assistant", "content": "Noted."}]],
    }


def _rows() -> list[dict]:
    return [_row(bucket, index) for bucket in BUCKETS for index in range(3)]


def test_selects_one_context_fitting_row_per_bucket_deterministically():
    selected = select_oracle_screen(_rows())
    repeated = select_oracle_screen(reversed(_rows()))

    assert len(selected) == 7
    assert [row["question_id"] for row in selected] == [
        row["question_id"] for row in repeated
    ]
    assert all(len(render_oracle_prompt(row)) <= MAX_PROMPT_CHARS for row in selected)


def test_prompt_removes_answer_location_labels():
    prompt = render_oracle_prompt(_row("single-session-user"))

    assert "fact single-session-user" in prompt
    assert "has_answer" not in prompt
    assert '"answer"' not in prompt


def test_config_uses_raw_compatible_no_tool_items_and_deterministic_f1(tmp_path: Path):
    config = build_oracle_screen_config(_rows(), repo_path=tmp_path)
    suite = config["suites"]["longmemeval-oracle-screen-7-v1"]

    assert len(suite["items"]) == 7
    assert all(item["allowed_tools"] == [] for item in suite["items"])
    assert all(item["scorer"]["type"] == "qa_f1" for item in suite["items"])
    assert all(item["scorer"]["min_score"] == 0.8 for item in suite["items"])
    assert config["providers"]["lfm-1.2b-local"]["max_tokens"] == 128


def test_public_selection_is_answer_blind_and_records_source_contract():
    selection = build_public_selection(_rows())

    assert selection["item_count"] == 7
    assert selection["contains_questions"] is False
    assert selection["contains_answers"] is False
    assert selection["contains_history"] is False
    assert selection["answer_turn_labels_removed"] is True
    assert selection["leaderboard_comparable"] is False
    allowed_fields = {"case_ref", "bucket", "prompt_chars", "session_count"}
    assert all(set(item) == allowed_fields for item in selection["items"])
