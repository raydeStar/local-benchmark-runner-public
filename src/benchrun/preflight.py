from __future__ import annotations

import json
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from benchrun.config import BenchConfig
from benchrun.util import merged_environment


CheckStatus = Literal["ok", "warn", "blocked"]


class PreflightCheck(BaseModel):
    name: str
    status: CheckStatus
    detail: str
    next_action: str | None = None


class PreflightReport(BaseModel):
    checks: list[PreflightCheck] = Field(default_factory=list)

    @property
    def blocked(self) -> bool:
        return any(check.status == "blocked" for check in self.checks)

    @property
    def warnings(self) -> bool:
        return any(check.status == "warn" for check in self.checks)


def write_preflight_report(report: PreflightReport, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return out


def run_leaderboard_preflight(
    config: BenchConfig,
    *,
    cwd: Path,
    check_remote: bool = True,
) -> PreflightReport:
    swe_full = _find_reference_by_family(config, "SWE-bench Verified", official=False, full=True)
    swe_pilot = _find_reference_by_family(config, "SWE-bench Verified", official=False, full=False)
    checks = [
        _check_required_reference_configs(config),
        _check_lm_studio(config),
        _check_mini_swe_agent(cwd),
        _check_docker(),
        _check_wsl_swebench(),
        _check_swebench_predictions(
            cwd,
            "pilot",
            _swebench_predictions_path(swe_pilot) or Path("reports/swebench/gemma4-verified-pilot/preds.json"),
        ),
        _check_swebench_predictions(
            cwd,
            "full",
            _swebench_predictions_path(swe_full) or Path("reports/swebench/gemma4-verified-full/preds.json"),
        ),
    ]
    checks.extend(_check_gpqa_access(cwd) if check_remote else [_remote_skipped_check()])
    return PreflightReport(checks=checks)


def _check_required_reference_configs(config: BenchConfig) -> PreflightCheck:
    missing = []
    if _find_reference_by_family(config, "MMLU-Pro", full=True) is None:
        missing.append("full MMLU-Pro reference")
    if _find_reference_by_family(config, "AIME 2025", full=True) is None:
        missing.append("full AIME 2025 reference")
    if _find_reference_by_family(config, "GPQA Diamond", full=True) is None:
        missing.append("full GPQA Diamond reference")
    if _find_reference_by_family(config, "SWE-bench Verified", official=False, full=True) is None:
        missing.append("full SWE-bench Verified prediction reference")
    if _find_reference_by_family(config, "SWE-bench Verified", official=True, full=True) is None:
        missing.append("full SWE-bench Verified official-eval reference")
    if _find_reference_by_family(config, "IFEval", full=True) is None:
        missing.append("full IFEval reference")
    if missing:
        return PreflightCheck(
            name="commons leaderboard config",
            status="blocked",
            detail=f"Missing reference_benchmarks entries: {', '.join(missing)}.",
            next_action="Restore or add full real benchmark entries in the leaderboard config.",
        )
    return PreflightCheck(
        name="commons leaderboard config",
        status="ok",
        detail="MMLU-Pro, GPQA, AIME, SWE-bench Verified, and IFEval lanes are configured.",
    )


def _check_lm_studio(config: BenchConfig) -> PreflightCheck:
    endpoint = next(
        (
            reference.model_endpoint
            for reference in config.reference_benchmarks.values()
            if reference.model_endpoint and reference.model_endpoint.startswith(("http://", "https://"))
        ),
        "http://localhost:1234/v1",
    )
    models_url = endpoint.rstrip("/") + "/models"
    try:
        with urllib.request.urlopen(models_url, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, TimeoutError, urllib.error.URLError, json.JSONDecodeError) as exc:
        return PreflightCheck(
            name="LM Studio endpoint",
            status="blocked",
            detail=f"Could not read {models_url}: {exc}.",
            next_action="Start LM Studio's local server and load the configured model.",
        )
    model_ids = [
        str(model.get("id"))
        for model in payload.get("data", [])
        if isinstance(model, dict) and model.get("id")
    ]
    if not model_ids:
        return PreflightCheck(
            name="LM Studio endpoint",
            status="warn",
            detail=f"{models_url} responded, but no model ids were returned.",
            next_action="Confirm LM Studio has a model loaded before running AIME, GPQA, or SWE-bench.",
        )
    return PreflightCheck(
        name="LM Studio endpoint",
        status="ok",
        detail=f"Reachable; models: {', '.join(model_ids[:3])}.",
    )


def _check_mini_swe_agent(cwd: Path) -> PreflightCheck:
    executable = cwd / ".venv" / "Scripts" / "mini-extra.exe"
    if not executable.exists():
        executable = cwd / ".venv" / "Scripts" / "mini-extra"
    if not executable.exists():
        return PreflightCheck(
            name="mini-SWE-agent",
            status="blocked",
            detail="mini-extra was not found in .venv/Scripts.",
            next_action='Install leaderboard extras with `.\\.venv\\Scripts\\python -m pip install -e ".[leaderboard]"`.',
        )
    result = _run([str(executable), "--help"], cwd=cwd, timeout=30)
    if result.returncode != 0:
        return PreflightCheck(
            name="mini-SWE-agent",
            status="blocked",
            detail=_tail(result.stderr or result.stdout),
            next_action="Repair the mini-swe-agent install before generating SWE-bench predictions.",
        )
    return PreflightCheck(
        name="mini-SWE-agent",
        status="ok",
        detail="mini-extra is installed and callable.",
    )


def _check_docker() -> PreflightCheck:
    docker = shutil.which("docker")
    if not docker:
        return PreflightCheck(
            name="Docker",
            status="blocked",
            detail="docker was not found on PATH.",
            next_action="Start or install Docker Desktop before running SWE-bench evaluation.",
        )
    result = _run([docker, "version", "--format", "{{.Server.Version}}"], timeout=30)
    if result.returncode != 0:
        return PreflightCheck(
            name="Docker",
            status="blocked",
            detail=_tail(result.stderr or result.stdout),
            next_action="Start Docker Desktop and confirm the daemon is reachable.",
        )
    return PreflightCheck(
        name="Docker",
        status="ok",
        detail=f"Docker daemon reachable: {result.stdout.strip()}.",
    )


def _check_wsl_swebench() -> PreflightCheck:
    wsl = shutil.which("wsl")
    if not wsl:
        return PreflightCheck(
            name="WSL SWE-bench harness",
            status="blocked",
            detail="wsl was not found on PATH.",
            next_action="Install or enable WSL before running official SWE-bench locally.",
        )
    result = _run(
        [
            wsl,
            "-d",
            "Ubuntu-22.04",
            "--",
            "bash",
            "-lc",
            "python3 -m swebench.harness.run_evaluation --help >/dev/null && echo ok",
        ],
        timeout=60,
    )
    if result.returncode != 0:
        return PreflightCheck(
            name="WSL SWE-bench harness",
            status="blocked",
            detail=_tail(result.stderr or result.stdout),
            next_action="Install `swebench` inside Ubuntu-22.04 or adjust the configured WSL distro.",
        )
    docker_result = _run(
        [
            wsl,
            "-d",
            "Ubuntu-22.04",
            "--",
            "bash",
            "-lc",
            "python3 - <<'PY'\nimport docker\nclient = docker.from_env()\nprint(client.version().get('Version', 'ok'))\nPY",
        ],
        timeout=60,
    )
    if docker_result.returncode != 0:
        return PreflightCheck(
            name="WSL SWE-bench harness",
            status="blocked",
            detail="swebench is installed, but WSL cannot reach the Docker daemon: "
            + _tail(docker_result.stderr or docker_result.stdout),
            next_action="Enable Docker Desktop WSL integration for Ubuntu-22.04, then rerun official SWE-bench evaluation.",
        )
    return PreflightCheck(
        name="WSL SWE-bench harness",
        status="ok",
        detail=f"swebench.harness.run_evaluation and Docker are callable in Ubuntu-22.04 ({docker_result.stdout.strip()}).",
    )


def _check_swebench_predictions(cwd: Path, label: str, relative_path: Path) -> PreflightCheck:
    path = cwd / relative_path
    if not path.exists():
        status: CheckStatus = "warn" if label == "full" else "blocked"
        action = f"Run `benchrun reference swebench-verified --{label}` first."
        if label == "full":
            action = (
                "Run `benchrun reference swebench-verified --full` or start with "
                "`benchrun reference swebench-verified-next` "
                "(`benchrun reference swebench-verified-chunk --slice 0:10`)."
            )
        return PreflightCheck(
            name=f"SWE-bench {label} predictions",
            status=status,
            detail=f"{relative_path} does not exist.",
            next_action=action,
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        return PreflightCheck(
            name=f"SWE-bench {label} predictions",
            status="blocked",
            detail=f"{relative_path} is not valid JSON: {exc}.",
            next_action=f"Regenerate with `benchrun reference swebench-verified --{label}`.",
        )
    count = len(payload) if isinstance(payload, dict) else 0
    expected = 500 if label == "full" else 1
    status = "ok" if count >= expected else "warn"
    next_action = None
    if status != "ok":
        next_action = f"Run `benchrun reference swebench-verified --{label}` to complete predictions."
        if label == "full" and count > 0:
            next_slice = _next_swebench_slice(count, expected)
            next_action = (
                f"Continue with `benchrun reference swebench-verified-next` or "
                f"`benchrun reference swebench-verified-chunk --slice {next_slice}` "
                "or run `benchrun reference swebench-verified --full`."
            )
    return PreflightCheck(
        name=f"SWE-bench {label} predictions",
        status=status,
        detail=f"{relative_path} contains {count} of {expected} expected prediction(s).",
        next_action=next_action,
    )


def _find_reference_by_family(
    config: BenchConfig,
    family: str,
    *,
    official: bool | None = None,
    full: bool | None = None,
):
    matches = []
    for name, reference in config.reference_benchmarks.items():
        if reference.benchmark_family != family:
            continue
        task = reference.official_task or ""
        is_official = "swebench.harness.run_evaluation" in task
        if official is not None and is_official != official:
            continue
        if full is not None:
            lowered = name.lower()
            is_full = "full" in lowered and "pilot" not in lowered
            if is_full != full:
                continue
        matches.append(reference)
    return matches[0] if matches else None


def _swebench_predictions_path(reference) -> Path | None:
    if reference is None or reference.output_path is None:
        return None
    return reference.output_path / "preds.json"


def _next_swebench_slice(count: int, expected: int, *, chunk_size: int = 10) -> str:
    start = max(count, 0)
    end = min(start + chunk_size, expected)
    return f"{start}:{end}"


def _check_gpqa_access(cwd: Path) -> list[PreflightCheck]:
    hf_result = _run([str(cwd / ".venv" / "Scripts" / "hf.exe"), "auth", "whoami"], cwd=cwd, timeout=30)
    if hf_result.returncode != 0:
        hf_result = _run([str(cwd / ".venv" / "Scripts" / "hf"), "auth", "whoami"], cwd=cwd, timeout=30)
    checks = []
    if hf_result.returncode != 0:
        checks.append(
            PreflightCheck(
                name="Hugging Face auth",
                status="blocked",
                detail=_tail(hf_result.stderr or hf_result.stdout),
                next_action="Run `.\\.venv\\Scripts\\hf auth login`.",
            )
        )
    else:
        checks.append(
            PreflightCheck(
                name="Hugging Face auth",
                status="ok",
                detail=hf_result.stdout.strip() or "Authenticated.",
            )
        )

    script = (
        "from datasets import load_dataset\n"
        "load_dataset('Idavidrein/gpqa', 'gpqa_diamond', split='train[:1]')\n"
        "print('ok')\n"
    )
    python = cwd / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        python = cwd / ".venv" / "Scripts" / "python"
    gpqa_result = _run([str(python), "-c", script], cwd=cwd, timeout=120)
    if gpqa_result.returncode != 0:
        checks.append(
            PreflightCheck(
                name="GPQA Diamond access",
                status="blocked",
                detail=_tail(gpqa_result.stderr or gpqa_result.stdout),
                next_action="Request access at https://huggingface.co/datasets/Idavidrein/gpqa, then rerun GPQA.",
            )
        )
    else:
        checks.append(
            PreflightCheck(
                name="GPQA Diamond access",
                status="ok",
                detail="The gated GPQA Diamond dataset is readable.",
            )
        )
    return checks


def _remote_skipped_check() -> PreflightCheck:
    return PreflightCheck(
        name="remote dataset access",
        status="warn",
        detail="Remote GPQA access checks were skipped.",
        next_action="Rerun without `--no-check-remote` before starting GPQA.",
    )


def _run(
    command: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 30,
) -> subprocess.CompletedProcess[str]:
    env = merged_environment(cwd)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        return subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def _tail(value: str, *, lines: int = 3) -> str:
    parts = [line.strip() for line in value.splitlines() if line.strip()]
    return "\n".join(parts[-lines:]) or "Command failed without output."
