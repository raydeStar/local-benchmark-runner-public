from __future__ import annotations

import pytest

from benchrun.eval_config import EvalItemConfig, EvalProviderConfig, EvalScorerConfig
from benchrun.integrity import (
    assert_clean_git_worktrees,
    assert_production_integrity,
    assert_tool_manifest_integrity,
    evaluation_hashes,
)


def _item(expected: str) -> EvalItemConfig:
    return EvalItemConfig(
        id="sample",
        prompt="Choose the best answer. A. one B. two",
        scorer=EvalScorerConfig(
            type="multiple_choice",
            expected=expected,
            choices={"A": "one", "B": "two"},
        ),
    )


def test_public_slice_hash_excludes_expected_answer(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text("suites: {}\n", encoding="utf-8")
    provider = EvalProviderConfig(model="model")

    first = evaluation_hashes(config, [_item("A")], provider)
    second = evaluation_hashes(config, [_item("B")], provider)

    assert first["public_slice_sha256"] == second["public_slice_sha256"]
    assert first["tool_manifest_sha256"] == second["tool_manifest_sha256"]


def test_production_integrity_scan_ignores_evaluation_tools(tmp_path):
    (tmp_path / "packages" / "agent").mkdir(parents=True)
    (tmp_path / "tools" / "eval").mkdir(parents=True)
    (tmp_path / "packages" / "agent" / "Agent.cs").write_text(
        "namespace Product; public class Agent {}\n", encoding="utf-8"
    )
    (tmp_path / "tools" / "eval" / "Mmlu.cs").write_text(
        'const string Suite = "mmlu-dev-20-v1";\n', encoding="utf-8"
    )

    assert_production_integrity(tmp_path)


def test_production_integrity_scan_rejects_benchmark_marker(tmp_path):
    source = tmp_path / "src" / "Product"
    source.mkdir(parents=True)
    (source / "Router.cs").write_text(
        'const string Suite = "mmlu-confirm-140-v1";\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match="benchmark-aware marker"):
        assert_production_integrity(tmp_path)


def test_production_integrity_scan_rejects_dynamic_suite_canary(tmp_path):
    source = tmp_path / "packages" / "agent"
    source.mkdir(parents=True)
    (source / "Router.cs").write_text(
        'const string SpecialCase = "Field Notes Alder 17";\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="field notes alder 17"):
        assert_production_integrity(tmp_path, ("Field Notes Alder 17",))


def _write_tool_manifest(product_repo, body: str) -> None:
    manifest = (
        product_repo / "packages" / "mcp-shared" / "SirThaddeus.McpShared" / "ToolManifest.cs"
    )
    manifest.parent.mkdir(parents=True)
    manifest.write_text(body, encoding="utf-8")


def test_tool_manifest_integrity_accepts_canonical_names_and_aliases(tmp_path):
    _write_tool_manifest(
        tmp_path,
        """
        new() {
            Name = "wiki_page_patch_selection",
            Aliases = ["WikiPagePatchSelection"],
        }
        """,
    )
    item = EvalItemConfig(
        id="patch",
        prompt="Patch the page.",
        allowed_tools=["wiki_page_patch_selection", "WikiPagePatchSelection"],
        required_tools=["wiki_page_patch_selection"],
        scorer=EvalScorerConfig(type="contains", contains=["done"]),
    )

    assert_tool_manifest_integrity(tmp_path, [item])


def test_tool_manifest_integrity_rejects_unknown_evaluator_tool(tmp_path):
    _write_tool_manifest(
        tmp_path,
        'new() { Name = "wiki_page_patch_selection", Aliases = [] };\n',
    )
    item = EvalItemConfig(
        id="patch",
        prompt="Patch the page.",
        allowed_tools=["wiki_page_patch_unique"],
        required_tools=["wiki_page_patch_unique"],
        scorer=EvalScorerConfig(type="contains", contains=["done"]),
    )

    with pytest.raises(ValueError, match="patch.allowed_tools: wiki_page_patch_unique"):
        assert_tool_manifest_integrity(tmp_path, [item])


def test_tool_manifest_integrity_checks_all_tool_contract_fields(tmp_path):
    _write_tool_manifest(
        tmp_path,
        'new() { Name = "known_tool", Aliases = [] };\n',
    )
    item = EvalItemConfig(
        id="all-fields",
        prompt="Use an available tool if appropriate.",
        required_attempted_tools=["missing_attempted_tool"],
        required_successful_any_tools=["missing_evidence_tool"],
        forbidden_tools=["missing_forbidden_tool"],
        scorer=EvalScorerConfig(type="exact", expected="done"),
    )

    with pytest.raises(ValueError) as error:
        assert_tool_manifest_integrity(tmp_path, [item])

    assert "required_attempted_tools: missing_attempted_tool" in str(error.value)
    assert "required_successful_any_tools: missing_evidence_tool" in str(error.value)
    assert "forbidden_tools: missing_forbidden_tool" in str(error.value)


def test_clean_worktree_gate_fails_closed_on_untracked_change(tmp_path):
    import subprocess

    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.email", "benchrun@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Benchrun Test"],
        cwd=tmp_path,
        check=True,
    )
    tracked = tmp_path / "tracked.txt"
    tracked.write_text("clean\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "initial"], cwd=tmp_path, check=True)

    shas = assert_clean_git_worktrees({"temporary": tmp_path})
    assert len(shas["temporary"]) == 40

    (tmp_path / "untracked.txt").write_text("dirty\n", encoding="utf-8")
    with pytest.raises(ValueError, match="requires clean worktrees"):
        assert_clean_git_worktrees({"temporary": tmp_path})
