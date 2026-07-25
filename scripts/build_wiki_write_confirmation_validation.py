from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.eval_config import EvalConfig
from benchrun.integrity import assert_tool_manifest_integrity
from benchrun.wiki_write_confirmation_validation import VALIDATION_POLICIES
from benchrun.wiki_write_confirmation_validation import build_public_validation_manifest
from benchrun.wiki_write_confirmation_validation import (
    build_wiki_write_confirmation_validation_config,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Wiki confirmation validation cohorts.")
    parser.add_argument("--policy", choices=VALIDATION_POLICIES, required=True)
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-manifest-output", type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    config = build_wiki_write_confirmation_validation_config(
        policy=args.policy,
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
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    if args.public_manifest_output:
        args.public_manifest_output.parent.mkdir(parents=True, exist_ok=True)
        args.public_manifest_output.write_text(
            json.dumps(build_public_validation_manifest(), indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        json.dumps(
            {
                "config": str(args.output),
                "config_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                "policy": args.policy,
                "item_count": len(next(iter(validated.suites.values())).items),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
