from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import benchrun.structured_output_headroom as subject


def test_validate_schema_reports_structure_without_expected_values() -> None:
    schema = {
        "type": "object",
        "properties": {
            "count": {"type": "integer", "minimum": 1},
            "kind": {"type": "string", "enum": ["a", "b"]},
        },
        "required": ["count", "kind"],
        "additionalProperties": False,
    }

    assert subject.validate_schema({"count": 2, "kind": "a"}, schema) == []
    assert subject.validate_schema({"count": 0, "extra": True}, schema) == [
        "$: missing required property kind",
        "$: unexpected property extra",
        "$.count: value is below minimum 1",
    ]


def test_prompt_uses_natural_contract_instead_of_literal_schema() -> None:
    case = {
        "input": "Count is 2 and kind is a.",
        "schema": {
            "type": "object",
            "properties": {
                "count": {"type": "integer", "minimum": 1},
                "kind": {"type": "string", "enum": ["a", "b"]},
            },
            "required": ["count", "kind"],
            "additionalProperties": False,
        },
    }

    prompt = subject._prompt(case)

    assert '"count": integer, minimum 1; required' in prompt
    assert '"kind": string, one of "a", "b"; required' in prompt
    assert '"properties"' not in prompt


def test_diagnostic_separates_validity_semantics_and_repairs(
    tmp_path: Path,
    monkeypatch: Any,
) -> None:
    suite = {
        "schema_version": 1,
        "id": "test-suite",
        "cases": [
            {
                "id": "record",
                "input": "Count is 2 and kind is a.",
                "schema": {
                    "type": "object",
                    "properties": {
                        "count": {"type": "integer"},
                        "kind": {"type": "string", "enum": ["a", "b"]},
                    },
                    "required": ["count", "kind"],
                    "additionalProperties": False,
                },
                "expected": {"count": 2, "kind": "a"},
            }
        ],
    }
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(json.dumps(suite), encoding="utf-8")
    responses = iter(
        [
            _response("not json"),
            _response('{"count":2,"kind":"a"}'),
            _response('{"count":3,"kind":"a"}'),
        ]
    )

    def fake_post(url: str, payload: dict[str, Any], timeout: int) -> dict[str, Any]:
        assert url == "http://local/chat"
        assert timeout == 3
        if "response_format" in payload:
            assert payload["response_format"]["type"] == "json_schema"
        return next(responses)

    monkeypatch.setattr(subject, "_post_json", fake_post)
    out = tmp_path / "result.json"
    result = subject.run_structured_output_headroom(
        suite_path=suite_path,
        endpoint="http://local/chat",
        model="frozen-model",
        quantization="Q4",
        out=out,
        timeout_seconds=3,
    )

    assert result["summary"]["unconstrained"]["schema_valid"] == 0
    assert result["summary"]["unconstrained_plus_repair"]["valid_and_correct"] == 1
    assert result["summary"]["unconstrained_plus_repair"]["calls"] == 2
    assert result["summary"]["constrained"]["schema_valid"] == 1
    assert result["summary"]["constrained"]["semantic_correct"] == 0
    assert result["summary"]["constrained_plus_validation"]["semantic_correct"] == 0
    assert out.exists()
    assert out.with_suffix(".md").exists()


def _response(content: str) -> dict[str, Any]:
    return {
        "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
