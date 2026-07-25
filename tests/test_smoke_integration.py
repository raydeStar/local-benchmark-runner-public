from __future__ import annotations

import os
import urllib.request
from pathlib import Path

import pytest

from benchrun.config import TargetConfig
from benchrun.adapters.sir_thaddeus import run_sir_thaddeus_target
from benchrun.models import read_run_record


def _lm_studio_available() -> bool:
    try:
        with urllib.request.urlopen("http://localhost:1234/v1/models", timeout=2) as response:
            return 200 <= response.status < 300
    except Exception:
        return False


@pytest.mark.integration
def test_real_sir_smoke_case_when_enabled(tmp_path):
    if os.environ.get("BENCHRUN_ENABLE_SIR_SMOKE") != "1":
        pytest.skip("Set BENCHRUN_ENABLE_SIR_SMOKE=1 to run the real Sir Thaddeus smoke case.")
    if not _lm_studio_available():
        pytest.skip("LM Studio/OpenAI-compatible local endpoint is not available.")

    repo = Path("C:/Users/example/Source/Repos/sir-thaddeus")
    if not repo.exists():
        pytest.skip("Sir Thaddeus repo is not available at the default path.")

    config = TargetConfig(
        adapter="sir-thaddeus",
        repo_path=repo,
        suites=["smoke"],
        tests=["smoke_casual_no_tools"],
        env={"ST_HARNESS_SKIP_PREWARM": "1"},
    )
    run_dir = run_sir_thaddeus_target(
        target_name="sir-thaddeus",
        config=config,
        label="smoke",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dir)
    assert record.exit_code == 0
    assert any(case.key == "smoke/smoke_casual_no_tools" for case in record.cases)
