from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.eval_config import EvalConfig
from benchrun.integrity import assert_tool_manifest_integrity
from benchrun.wiki_root_non_action_pruning_v2 import build_config as build_development_config
from benchrun.wiki_root_non_action_pruning_v2 import (
    build_public_selection_manifest as build_development_manifest,
)
from benchrun.wiki_root_non_action_pruning_validation_v2 import (
    build_config as build_validation_config,
)
from benchrun.wiki_root_non_action_pruning_validation_v2 import (
    build_public_selection_manifest as build_validation_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Wiki root non-action pruning v2.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-manifest-output", type=Path)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument(
        "--suite",
        choices=("development", "validation"),
        default="development",
    )
    args = parser.parse_args()

    config_builder = (
        build_validation_config if args.suite == "validation" else build_development_config
    )
    manifest_builder = (
        build_validation_manifest if args.suite == "validation" else build_development_manifest
    )
    config = config_builder(
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
        candidate=args.candidate,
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
    public_manifest = manifest_builder()
    if args.public_manifest_output:
        args.public_manifest_output.parent.mkdir(parents=True, exist_ok=True)
        args.public_manifest_output.write_text(
            json.dumps(public_manifest, indent=2) + "\n", encoding="utf-8"
        )
    print(
        json.dumps(
            {
                "config": str(args.output),
                "config_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                "item_count": public_manifest["item_count"],
                "selection_fingerprint": public_manifest["fingerprint_sha256"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
