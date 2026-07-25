from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from benchrun.util import git_dirty, git_sha


@dataclass(frozen=True)
class RepositoryState:
    path: str
    sha: str
    dirty: bool


def repository_state(path: Path, *, label: str) -> RepositoryState:
    resolved = path.resolve()
    sha = git_sha(resolved)
    dirty = git_dirty(resolved)
    if sha is None or dirty is None:
        raise ValueError(f"{label} is not a readable Git worktree: {resolved}")
    return RepositoryState(path=str(resolved), sha=sha, dirty=dirty)


def require_clean_repositories(
    evaluator_repo: Path,
    product_repo: Path | None,
) -> dict[str, dict[str, object]]:
    if product_repo is None:
        raise ValueError(
            "Industry benchmark runs require harness.repo_path so evaluator and product "
            "provenance can be frozen together."
        )

    states = {
        "evaluator": repository_state(evaluator_repo, label="Evaluator repository"),
        "product": repository_state(product_repo, label="Product repository"),
    }
    dirty = [name for name, state in states.items() if state.dirty]
    if dirty:
        details = ", ".join(f"{name} ({states[name].path})" for name in dirty)
        raise ValueError(f"Refusing benchmark execution with dirty worktree(s): {details}")
    return {name: asdict(state) for name, state in states.items()}
