from __future__ import annotations

import json
from pathlib import Path

import pytest

import benchrun.everyday_scorecard as everyday_scorecard
from benchrun.everyday_export_import import import_user_export


def _import(tmp_path: Path, source: Path, source_format: str = "auto") -> tuple[list[dict], dict]:
    candidates = tmp_path / "runs" / "candidates.jsonl"
    summary = tmp_path / "runs" / "summary.json"
    result = import_user_export(
        source=source,
        candidates_out=candidates,
        summary_out=summary,
        source_format=source_format,
        owner_confirmed_export=True,
    )
    rows = [json.loads(line) for line in candidates.read_text(encoding="utf-8").splitlines()]
    assert result == json.loads(summary.read_text(encoding="utf-8"))
    return rows, result


def test_chatgpt_import_uses_only_user_messages_on_active_branch(tmp_path: Path) -> None:
    source = tmp_path / "personal-name-conversations.json"
    payload = [
        {
            "current_node": "assistant-2",
            "mapping": {
                "root": {
                    "parent": None,
                    "message": {
                        "author": {"role": "system"},
                        "content": {"parts": ["system secret"]},
                    },
                },
                "user-1": {
                    "parent": "root",
                    "message": {
                        "id": "user-1",
                        "author": {"role": "user"},
                        "create_time": 100,
                        "content": {"parts": ["First user request"]},
                    },
                },
                "assistant-1": {
                    "parent": "user-1",
                    "message": {
                        "author": {"role": "assistant"},
                        "create_time": 101,
                        "content": {"parts": ["assistant answer"]},
                    },
                },
                "user-2": {
                    "parent": "assistant-1",
                    "message": {
                        "id": "user-2",
                        "author": {"role": "user"},
                        "create_time": 102,
                        "content": {"parts": ["Second user request"]},
                    },
                },
                "assistant-2": {
                    "parent": "user-2",
                    "message": {
                        "author": {"role": "assistant"},
                        "create_time": 103,
                        "content": {"parts": ["another answer"]},
                    },
                },
                "branch-user": {
                    "parent": "assistant-1",
                    "message": {
                        "author": {"role": "user"},
                        "create_time": 104,
                        "content": {"parts": ["inactive branch"]},
                    },
                },
            },
        }
    ]
    source.write_text(json.dumps(payload), encoding="utf-8")

    rows, summary = _import(tmp_path, source)

    assert [row["text"] for row in rows] == ["First user request", "Second user request"]
    serialized = json.dumps(summary)
    assert "assistant answer" not in serialized
    assert "inactive branch" not in serialized
    assert source.name not in serialized
    assert summary["message_text_included"] is False
    assert summary["owner_review_complete"] is False


def test_claude_import_keeps_human_messages_only(tmp_path: Path) -> None:
    source = tmp_path / "claude.json"
    source.write_text(
        json.dumps(
            [
                {
                    "chat_messages": [
                        {
                            "uuid": "1",
                            "sender": "human",
                            "created_at": "2026-01-01T00:00:00Z",
                            "text": "Human one",
                        },
                        {"uuid": "2", "sender": "assistant", "text": "Claude response"},
                        {"uuid": "3", "sender": "human", "content": [{"text": "Human two"}]},
                    ]
                }
            ]
        ),
        encoding="utf-8",
    )

    rows, _ = _import(tmp_path, source)

    assert [row["text"] for row in rows] == ["Human one", "Human two"]


@pytest.mark.parametrize(
    ("suffix", "contents", "source_format", "expected"),
    [
        (
            ".json",
            '[{"role":"user","content":"JSON user"},{"role":"assistant","content":"no"}]',
            "auto",
            "JSON user",
        ),
        (
            ".jsonl",
            '{"role":"user","text":"JSONL user"}\n{"role":"assistant","text":"no"}\n',
            "auto",
            "JSONL user",
        ),
        (".csv", "role,content\nuser,CSV user\nassistant,no\n", "auto", "CSV user"),
        (
            ".html",
            '<div data-message-author-role="user"><p>HTML user</p></div><div data-message-author-role="assistant">no</div>',
            "auto",
            "HTML user",
        ),
        (".txt", "User: Text user\nAssistant: no", "auto", "Text user"),
    ],
)
def test_supported_generic_formats(
    tmp_path: Path, suffix: str, contents: str, source_format: str, expected: str
) -> None:
    source = tmp_path / f"export{suffix}"
    source.write_text(contents, encoding="utf-8")

    rows, _ = _import(tmp_path, source, source_format)

    assert [row["text"] for row in rows] == [expected]


def test_import_requires_explicit_owner_confirmation(tmp_path: Path) -> None:
    source = tmp_path / "export.txt"
    source.write_text("User: hello", encoding="utf-8")

    with pytest.raises(ValueError, match="explicit"):
        import_user_export(
            source=source,
            candidates_out=tmp_path / "runs" / "candidates.jsonl",
            summary_out=tmp_path / "runs" / "summary.json",
            source_format="auto",
            owner_confirmed_export=False,
        )


def test_raw_candidates_cannot_be_written_to_tracked_evaluator_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "export.txt"
    source.write_text("User: hello", encoding="utf-8")
    monkeypatch.setattr(everyday_scorecard, "EVALUATOR_ROOT", tmp_path)

    with pytest.raises(ValueError, match="must stay under runs"):
        import_user_export(
            source=source,
            candidates_out=tmp_path / "tracked" / "candidates.jsonl",
            summary_out=tmp_path / "summary.json",
            source_format="auto",
            owner_confirmed_export=True,
        )


def test_plain_text_requires_role_markers(tmp_path: Path) -> None:
    source = tmp_path / "export.txt"
    source.write_text("An ambiguous transcript without attribution.", encoding="utf-8")

    with pytest.raises(ValueError, match="role markers"):
        _import(tmp_path, source)


def test_flags_sensitive_and_out_of_scope_candidates(tmp_path: Path) -> None:
    source = tmp_path / "export.txt"
    source.write_text(
        "User: Please fix this Python repository benchmark. My API key is sk-example1234567890.",
        encoding="utf-8",
    )

    rows, summary = _import(tmp_path, source)

    assert rows[0]["scope_hints"] == [
        "possible_coding_out_of_scope",
        "possible_benchmark_administration",
    ]
    assert rows[0]["sensitive_hints"]
    assert summary["sensitive_hint_counts"]


def test_unparseable_timestamp_cannot_leak_into_summary(tmp_path: Path) -> None:
    source = tmp_path / "export.json"
    source.write_text(
        json.dumps([{"role": "user", "content": "Private request", "created_at": "private-name"}]),
        encoding="utf-8",
    )

    rows, summary = _import(tmp_path, source)

    assert rows[0]["created_at"] is None
    assert "private-name" not in json.dumps(summary)
