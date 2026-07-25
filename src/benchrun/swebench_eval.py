from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a small local SWE-bench patch sanity check.")
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--instance-id", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--test", action="append", default=[])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    predictions = json.loads(args.predictions.read_text(encoding="utf-8-sig"))
    prediction = predictions[args.instance_id]
    patch = prediction.get("model_patch") or ""
    args.out.parent.mkdir(parents=True, exist_ok=True)
    patch_path = args.out.parent / f"{args.instance_id}.patch"
    patch_path.write_text(patch, encoding="utf-8")

    container = f"benchrun-{args.instance_id.replace('_', '-').replace('/', '-')}-{int(time.time())}"
    result = {
        "results": {
            args.instance_id: {
                "resolved": 0.0,
                "apply_ok": 0.0,
                "tests_ok": 0.0,
                "sample_len": 1.0,
            }
        },
        "details": {},
    }
    details = result["details"].setdefault(args.instance_id, {})

    try:
        _run(["docker", "run", "-d", "--name", container, "-w", "/testbed", "--rm", args.image, "sleep", "30m"])
        _run(["docker", "cp", str(patch_path), f"{container}:/tmp/generated.patch"])
        apply_result = _run(
            ["docker", "exec", container, "bash", "-lc", "git apply /tmp/generated.patch"],
            check=False,
        )
        details["apply_stdout"] = apply_result.stdout
        details["apply_stderr"] = apply_result.stderr
        details["apply_returncode"] = apply_result.returncode
        if apply_result.returncode != 0:
            args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
            return 0

        result["results"][args.instance_id]["apply_ok"] = 1.0
        tests = " ".join(_shell_quote(test) for test in args.test)
        test_command = f"pytest -q {tests}" if tests else "pytest -q"
        test_result = _run(
            ["docker", "exec", container, "bash", "-lc", test_command],
            check=False,
        )
        details["test_command"] = test_command
        details["test_stdout"] = test_result.stdout
        details["test_stderr"] = test_result.stderr
        details["test_returncode"] = test_result.returncode
        if test_result.returncode == 0:
            result["results"][args.instance_id]["tests_ok"] = 1.0
            result["results"][args.instance_id]["resolved"] = 1.0
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return 0
    finally:
        _run(["docker", "rm", "-f", container], check=False)


def _run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


if __name__ == "__main__":
    raise SystemExit(main())
