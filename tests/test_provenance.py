from __future__ import annotations

import subprocess

import pytest

from benchrun.provenance import require_clean_repositories


def _repo(path):
    path.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.email", "tests@example.invalid"], cwd=path, check=True)
    subprocess.run(["git", "config", "user.name", "Benchrun Tests"], cwd=path, check=True)
    (path / "tracked.txt").write_text("clean\n", encoding="utf-8")
    subprocess.run(["git", "add", "tracked.txt"], cwd=path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=path, check=True)
    return path


def test_require_clean_repositories_records_both_shas(tmp_path):
    evaluator = _repo(tmp_path / "evaluator")
    product = _repo(tmp_path / "product")

    states = require_clean_repositories(evaluator, product)

    assert set(states) == {"evaluator", "product"}
    assert len(states["evaluator"]["sha"]) == 40
    assert states["product"]["dirty"] is False


def test_require_clean_repositories_rejects_dirty_product(tmp_path):
    evaluator = _repo(tmp_path / "evaluator")
    product = _repo(tmp_path / "product")
    (product / "tracked.txt").write_text("dirty\n", encoding="utf-8")

    with pytest.raises(ValueError, match="dirty worktree.*product"):
        require_clean_repositories(evaluator, product)


def test_require_clean_repositories_requires_product_repo(tmp_path):
    evaluator = _repo(tmp_path / "evaluator")

    with pytest.raises(ValueError, match="harness.repo_path"):
        require_clean_repositories(evaluator, None)
