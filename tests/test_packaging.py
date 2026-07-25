from __future__ import annotations

import tomllib
from pathlib import Path


def test_console_scripts_include_public_eval_harness_alias() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    scripts = pyproject["project"]["scripts"]

    assert scripts["benchrun"] == "benchrun.cli:app"
    assert scripts["eval-harness"] == "benchrun.cli:app"
