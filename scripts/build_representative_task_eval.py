from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from benchrun.integrity import canonical_hash
from benchrun.integrity import assert_tool_manifest_integrity
from benchrun.eval_config import EvalConfig
from benchrun.representative_task_suite import SUITE_ID
from benchrun.representative_task_suite import build_representative_task_config
import yaml


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the representative task triage suite.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    config = build_representative_task_config(
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
    )
    validated = EvalConfig.model_validate(config)
    assert_tool_manifest_integrity(
        args.repo_path,
        [item for suite in validated.suites.values() for item in suite.items],
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    suite = config["suites"][SUITE_ID]
    public_identity = [
        {
            "id": item["id"],
            "bucket": item["bucket"],
            "prompt_sha256": hashlib.sha256(item["prompt"].encode("utf-8")).hexdigest(),
            "allowed_tools": item.get("allowed_tools", []),
            "required_tools": item.get("required_tools", []),
            "forbidden_tools": item.get("forbidden_tools", []),
        }
        for item in suite["items"]
    ]
    print(
        json.dumps(
            {
                "config": str(args.output),
                "suite_id": SUITE_ID,
                "item_count": len(public_identity),
                "public_fingerprint": canonical_hash(public_identity),
                "config_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
