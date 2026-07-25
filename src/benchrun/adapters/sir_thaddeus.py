from __future__ import annotations

from pathlib import Path
import json
import os

from benchrun.config import TargetConfig
from benchrun.models import RunRecord, write_json
from benchrun.sir_parser import parse_sir_artifacts
from benchrun.util import copy_tree, git_dirty, git_sha, run_process, timestamped_run_dir, utc_now


def run_sir_thaddeus_target(
    *,
    target_name: str,
    config: TargetConfig,
    label: str,
    runs_dir: Path,
) -> Path:
    repo_path = config.repo_path
    run_dir = timestamped_run_dir(runs_dir, label)
    raw_dir = run_dir / "raw"
    copied_root = run_dir / "artifacts"
    raw_dir.mkdir(parents=True, exist_ok=True)
    copied_root.mkdir(parents=True, exist_ok=True)

    started = utc_now()
    commands = _build_commands(config)
    command_labels: list[str] = []
    exit_code = 0
    copied_artifacts: list[str] = []

    artifact_root = _artifact_root(repo_path, config.artifact_root)

    for index, command in enumerate(commands, start=1):
        before = _known_artifact_dirs(artifact_root)
        code, stdout, stderr = run_process(command, repo_path, config.env)
        exit_code = code if code != 0 and exit_code == 0 else exit_code
        command_labels.append(_display_command(command))
        (raw_dir / f"command-{index:02d}.stdout.txt").write_text(stdout, encoding="utf-8")
        (raw_dir / f"command-{index:02d}.stderr.txt").write_text(stderr, encoding="utf-8")

        for artifact_dir in _new_artifact_dirs(artifact_root, before):
            destination = copied_root / artifact_dir.name
            copy_tree(artifact_dir, destination)
            copied_artifacts.append(str(destination))

    ended = utc_now()
    cases = parse_sir_artifacts(copied_root, config.buckets)
    active_model = _read_sir_model()
    record = RunRecord(
        label=label,
        target=target_name,
        adapter=config.adapter,
        git_sha=git_sha(repo_path),
        git_dirty=git_dirty(repo_path),
        command=command_labels,
        exit_code=exit_code,
        started_at=started,
        ended_at=ended,
        artifact_path=str(artifact_root),
        copied_artifact_path=str(copied_root),
        stdout_path=str(raw_dir),
        stderr_path=str(raw_dir),
        cases=cases,
        metadata={"copied_artifacts": copied_artifacts, "model": active_model},
    )
    write_json(run_dir / "run.json", record)
    return run_dir


def _build_commands(config: TargetConfig) -> list[list[str]]:
    selections = _selections(config)
    commands: list[list[str]] = []
    for _ in range(max(config.repeats, 1)):
        commands.extend(_command_for_selection(config, suite, test) for suite, test in selections)
    return commands


def _selections(config: TargetConfig) -> list[tuple[str | None, str | None]]:
    if config.cases:
        for case in config.cases:
            if case.bucket:
                config.buckets[f"{case.suite}/{case.test}"] = case.bucket
        return [(case.suite, case.test) for case in config.cases]

    if config.all:
        return [(None, None)]

    suites = config.suites or [None]
    tests = config.tests or [None]
    return [(suite, test) for suite in suites for test in tests]


def _command_for_selection(
    config: TargetConfig,
    suite: str | None,
    test: str | None,
) -> list[str]:
    script = ".\\dev\\harness.ps1"
    prefix = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script]
    args: list[str] = []

    if config.stage:
        args.append("stage")
        if config.all:
            args.append("--all")
    else:
        if config.all:
            args.append("--all")
        args.extend(["--judge", config.judge, "--max-iters", str(config.max_iters)])

    if suite:
        args.extend(["--suite", suite])
    if test:
        args.extend(["--test", test])

    return prefix + args


def _artifact_root(repo_path: Path, artifact_root: Path) -> Path:
    return artifact_root if artifact_root.is_absolute() else repo_path / artifact_root


def _known_artifact_dirs(root: Path) -> set[Path]:
    if not root.exists():
        return set()
    return {path.resolve() for path in root.iterdir() if path.is_dir()}


def _new_artifact_dirs(root: Path, before: set[Path]) -> list[Path]:
    if not root.exists():
        return []
    candidates = [path for path in root.iterdir() if path.is_dir() and path.resolve() not in before]
    return sorted(candidates, key=lambda path: path.stat().st_mtime)


def _display_command(command: list[str]) -> str:
    return " ".join(command)


def _read_sir_model() -> str | None:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None
    settings = Path(local_app_data) / "SirThaddeus" / "settings.json"
    if not settings.exists():
        return None
    try:
        payload = json.loads(settings.read_text(encoding="utf-8-sig"))
    except Exception:
        return None
    llm = payload.get("llm") or {}
    model = llm.get("model")
    return str(model) if model else None
