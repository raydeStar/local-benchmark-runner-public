from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.tool_call_syntax import (
    extract_strict_tool_envelope,
    load_tool_call_suite,
    validate_call_semantics,
    validate_call_shape,
)


TOOL = {
    "type": "function",
    "function": {
        "name": "weather_lookup",
        "parameters": {
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
            "additionalProperties": False,
        },
    },
}


@pytest.mark.parametrize(
    "content",
    [
        '<tool_call>{"name":"weather_lookup","arguments":{"city":"Kyoto"}}</tool_call>',
        '[TOOL_REQUEST]{"name":"weather_lookup","arguments":{"city":"Kyoto"}}'
        "[END_TOOL_REQUEST]",
        '```json\n{"name":"weather_lookup","arguments":{"city":"Kyoto"}}\n```',
        '{"name":"weather_lookup","arguments":"{\\"city\\":\\"Kyoto\\"}"}',
        (
            '{"function":{"name":"weather_lookup",'
            '"arguments":{"city":"Kyoto"}}}'
        ),
    ],
)
def test_extracts_supported_standalone_envelopes(content: str) -> None:
    assert extract_strict_tool_envelope(content) == {
        "name": "weather_lookup",
        "arguments": {"city": "Kyoto"},
    }


@pytest.mark.parametrize(
    "content",
    [
        'I will call it now: {"name":"weather_lookup","arguments":{"city":"Kyoto"}}',
        '<tool_call>{"name":"weather_lookup","arguments":{city:"Kyoto"}}</tool_call>',
        '{"name":"weather_lookup","arguments":{"city":"Kyoto"},"guess":true}',
        '[{"name":"weather_lookup","arguments":{"city":"Kyoto"}}]',
        "weather_lookup(Kyoto)",
        "",
    ],
)
def test_rejects_prose_malformed_and_ambiguous_content(content: str) -> None:
    assert extract_strict_tool_envelope(content) is None


def test_validates_required_argument_shape_without_value_scoring() -> None:
    valid, errors = validate_call_shape(
        {"name": "weather_lookup", "arguments": {"city": "Any Place"}}, TOOL
    )
    assert valid
    assert errors == []

    valid, errors = validate_call_shape(
        {"name": "weather_lookup", "arguments": {"city": 42, "extra": True}}, TOOL
    )
    assert not valid
    assert "wrong type for argument: city" in errors
    assert "unexpected argument: extra" in errors


def test_load_suite_rejects_duplicate_ids(tmp_path: Path) -> None:
    suite = {
        "cases": [
            {"id": "same", "prompt": "one", "tool": TOOL},
            {"id": "same", "prompt": "two", "tool": TOOL},
        ]
    }
    path = tmp_path / "suite.json"
    path.write_text(json.dumps(suite), encoding="utf-8")

    with pytest.raises(ValueError, match="unique"):
        load_tool_call_suite(path)


def test_semantic_scoring_can_require_exact_public_arguments() -> None:
    case = {
        "expected_arguments": {"name": "Garden Notes"},
        "exact_arguments": True,
    }

    exact, errors = validate_call_semantics(
        {"name": "wiki_root_create", "arguments": {"name": "Garden Notes"}},
        case,
    )
    assert exact
    assert errors == []

    exact, errors = validate_call_semantics(
        {
            "name": "wiki_root_create",
            "arguments": {"name": "Garden Notes", "path": "/home/user/garden"},
        },
        case,
    )
    assert not exact
    assert errors == ["unexpected semantic argument: path"]

