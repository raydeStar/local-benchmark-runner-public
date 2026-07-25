from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.eval_config import EvalConfig
from benchrun.integrity import assert_tool_manifest_integrity
from benchrun.scoped_text_file_create import build_public_selection_manifest
from benchrun.scoped_text_file_create import build_scoped_text_file_create_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the scoped text-file creation gate.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-manifest-output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    parser.add_argument(
        "--arm",
        choices=("unchanged", "candidate"),
        required=True,
        help="Build the no-capability unchanged control or capability-exposed candidate.",
    )
    args = parser.parse_args()

    config = build_scoped_text_file_create_config(
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
        expose_capability=args.arm == "candidate",
    )
    validated = EvalConfig.model_validate(config)
    assert_tool_manifest_integrity(
        args.repo_path,
        [item for suite in validated.suites.values() for item in suite.items],
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    public = build_public_selection_manifest()
    args.public_manifest_output.parent.mkdir(parents=True, exist_ok=True)
    args.public_manifest_output.write_text(
        json.dumps(public, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "config": str(args.output),
                "config_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                "arm": args.arm,
                "item_count": public["item_count"],
                "role_counts": public["role_counts"],
                "selection_fingerprint": public["fingerprint_sha256"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
