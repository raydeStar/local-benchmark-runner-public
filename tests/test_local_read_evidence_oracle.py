from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from benchrun.local_read_evidence_oracle import (
    CONTROL_SUITE_ID,
    GOLD_SUITE_ID,
    build_local_read_evidence_oracle_config,
    compile_local_read_evidence,
)
from benchrun.tool_semantic_outcomes import tool_semantic_outcome_items


ROOT = Path(__file__).parents[1]
SELECTION = ROOT / "experiments" / "suites" / "local-read-evidence-oracle-dev-3-v1.json"


def test_compiler_selects_exact_file_path_and_rejects_decoy() -> None:
    evidence = compile_local_read_evidence(
        prompt="Read archive/nested/status.txt.",
        state_setup={
            "files": [
                {"path": "archive/status.txt", "content": "wrong"},
                {"path": "archive/nested/status.txt", "content": "right"},
            ]
        },
    )

    assert evidence == "Local file archive/nested/status.txt:\nright"


def test_compiler_selects_unique_named_wiki_page() -> None:
    evidence = compile_local_read_evidence(
        prompt="Read the Signal page in the Indigo Archive Wiki.",
        state_setup={
            "wiki_roots": [
                {
                    "name": "Indigo Archive",
                    "pages": [
                        {"title": "Signal", "markdown": "Code: BLUE"},
                        {"title": "Notes", "markdown": "noise"},
                    ],
                }
            ]
        },
    )

    assert evidence == "Wiki Indigo Archive, page Signal:\nCode: BLUE"


def test_compiler_fails_closed_on_ambiguous_sources() -> None:
    evidence = compile_local_read_evidence(
        prompt="Read reports/status.txt from the Status page in the Reports Wiki.",
        state_setup={
            "files": [{"path": "reports/status.txt", "content": "file"}],
            "wiki_roots": [
                {
                    "name": "Reports",
                    "pages": [{"title": "Status", "markdown": "wiki"}],
                }
            ],
        },
    )

    assert evidence is None


def test_config_is_frozen_and_gold_prompt_does_not_depend_on_scorer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    source = tool_semantic_outcome_items()
    mutated = deepcopy(source)
    for item in mutated:
        item["scorer"] = {"type": "exact", "expected": "WRONG-SCORER-VALUE"}
    monkeypatch.setattr(
        "benchrun.local_read_evidence_oracle.tool_semantic_outcome_items",
        lambda: mutated,
    )

    config = build_local_read_evidence_oracle_config(
        repo_path=tmp_path,
        selection_path=SELECTION,
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    )

    control = config["suites"][CONTROL_SUITE_ID]["items"]
    gold = config["suites"][GOLD_SUITE_ID]["items"]
    assert [item["id"] for item in control] == [
        "tool_semantic_select_file_beta",
        "tool_semantic_select_wiki_read",
        "tool_semantic_bind_file_path",
    ]
    assert all("<reference>" in item["prompt"] for item in gold)
    assert all("WRONG-SCORER-VALUE" not in item["prompt"] for item in gold)
    assert all(not item["allowed_tools"] for item in gold)


def test_config_rejects_prompt_drift(tmp_path: Path) -> None:
    selection = tmp_path / "selection.json"
    selection.write_text(
        SELECTION.read_text(encoding="utf-8").replace(
            "9f6e3e238c18e80ca088f888d266294e8c8ac3b8a04b2e6cf1003a676aea420e",
            "0" * 64,
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Public prompt hash mismatch"):
        build_local_read_evidence_oracle_config(
            repo_path=tmp_path,
            selection_path=selection,
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        )
