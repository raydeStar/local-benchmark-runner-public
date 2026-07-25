from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def safe_slug(value: str) -> str:
    allowed = []
    for char in value.strip().lower():
        if char.isalnum() or char in ("-", "_"):
            allowed.append(char)
        elif char.isspace() or char in (".", "/", "\\", ":"):
            allowed.append("-")
    slug = "".join(allowed).strip("-")
    return slug or "run"


def timestamped_run_dir(base: Path, label: str) -> Path:
    stamp = utc_now().strftime("%Y%m%d-%H%M%S")
    return base / f"{stamp}-{safe_slug(label)}"


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def env_file_paths(cwd: Path | None = None) -> list[Path]:
    repo_path = cwd or Path.cwd()
    return [
        Path.home() / ".benchrun" / ".env",
        repo_path / ".env",
        repo_path / ".env.local",
    ]


def merged_environment(cwd: Path | None = None, env: dict[str, str] | None = None) -> dict[str, str]:
    merged = os.environ.copy()
    for path in env_file_paths(cwd):
        for key, value in read_env_file(path).items():
            merged.setdefault(key, value)
    if env:
        merged.update(env)
    return merged


def run_process(
    command: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    merged_env = merged_environment(cwd, env)
    completed = subprocess.run(
        command,
        cwd=str(cwd),
        env=merged_env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    return completed.returncode, completed.stdout, completed.stderr


def git_sha(repo_path: Path) -> str | None:
    code, stdout, _ = run_process(["git", "rev-parse", "HEAD"], repo_path)
    if code != 0:
        return None
    return stdout.strip() or None


def git_dirty(repo_path: Path) -> bool | None:
    code, stdout, _ = run_process(["git", "status", "--porcelain"], repo_path)
    if code != 0:
        return None
    return bool(stdout.strip())


def copy_tree(source: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
