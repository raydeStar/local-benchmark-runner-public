from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.redirect_scorecard import SUITE_ID, build_redirect_scorecard_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the frozen harness-redirect scorecard.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--discovery-config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--provider-name", default="lfm12-local")
    parser.add_argument("--provider-system-prompt")
    args = parser.parse_args()

    config = build_redirect_scorecard_config(
        discovery_config_path=args.discovery_config,
        repo_path=args.repo_path,
        provider_name=args.provider_name,
        provider_system_prompt=args.provider_system_prompt,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    items = config["suites"][SUITE_ID]["items"]
    selection = {
        "suite_id": SUITE_ID,
        "version": 1,
        "data_kind": "local-outcome",
        "network_policy": "local_only",
        "selection_policy": (
            "Frozen consumed development scorecard. IDs and task families only; "
            "expected outputs and scorer predicates remain evaluator-owned."
        ),
        "items": [{"id": item["id"], "family": item["bucket"]} for item in items],
    }
    args.selection.parent.mkdir(parents=True, exist_ok=True)
    args.selection.write_text(json.dumps(selection, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "config": str(args.output),
                "config_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                "selection": str(args.selection),
                "selection_sha256": hashlib.sha256(args.selection.read_bytes()).hexdigest(),
                "items": len(items),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
