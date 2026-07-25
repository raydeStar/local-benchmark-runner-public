from __future__ import annotations

import base64
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from benchrun.eval_config import EvalConfig
from benchrun.eval_config import EvalFileSetup
from benchrun.native_document_outcome_discovery import SUITE_ID
from benchrun.native_document_outcome_discovery import build_native_document_config
from benchrun.native_document_outcome_discovery import build_public_selection_manifest
from benchrun.native_document_outcome_discovery import native_document_source_tasks


def test_native_document_config_is_balanced_and_answer_blind(tmp_path: Path):
    config = build_native_document_config(
        repo_path=tmp_path,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )
    validated = EvalConfig.model_validate(config)
    items = validated.suites[SUITE_ID].items

    assert len(items) == 12
    assert Counter(item.bucket for item in items) == {
        "native-document-field-extraction": 4,
        "native-document-row-selection": 4,
        "native-document-table-aggregation": 4,
    }
    assert all(item.required_tools == ["file_read"] for item in items)
    assert all(len(item.state_setup.files) == 1 for item in items)
    assert all(item.state_setup.files[0].content == "" for item in items)
    assert all(item.state_setup.files[0].content_base64 for item in items)

    public = build_public_selection_manifest()
    assert public["item_count"] == 12
    assert public["format_counts"] == {"docx": 4, "pdf": 4, "xlsx": 4}
    assert public["contains_expected_answers"] is False
    assert public["contains_fixture_content"] is False
    serialized = json.dumps(public)
    assert "content_base64" not in serialized
    assert "Elara Voss" not in serialized
    assert "NIMBUS-73" not in serialized


def test_native_document_fixtures_have_valid_deterministic_containers():
    first = native_document_source_tasks()
    second = native_document_source_tasks()

    assert first == second
    assert Counter(task["format"] for task in first) == {"pdf": 4, "docx": 4, "xlsx": 4}
    for task in first:
        fixture = task["state_setup"]["files"][0]
        payload = base64.b64decode(fixture["content_base64"], validate=True)
        assert len(payload) < 10 * 1024 * 1024
        if task["format"] == "pdf":
            assert payload.startswith(b"%PDF-1.4")
            assert payload.rstrip().endswith(b"%%EOF")
            continue

        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            names = set(archive.namelist())
            assert "[Content_Types].xml" in names
            assert "_rels/.rels" in names
            if task["format"] == "docx":
                assert "word/document.xml" in names
            else:
                assert "xl/workbook.xml" in names
                assert "xl/worksheets/sheet1.xml" in names
                assert "xl/sharedStrings.xml" in names


def test_eval_file_setup_rejects_ambiguous_encodings():
    with pytest.raises(ValidationError, match="both content and content_base64"):
        EvalFileSetup(path="documents/sample.pdf", content="text", content_base64="AA==")

    with pytest.raises(ValidationError, match="must be valid Base64"):
        EvalFileSetup(path="documents/sample.pdf", content_base64="not base64")
