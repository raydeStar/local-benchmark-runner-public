from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.eval_config import load_eval_config
from benchrun.wiki_action_headroom import (
    CANDIDATE_SUITE_ID,
    DEVELOPMENT_SUITE_ID,
    ORACLE_SUITE_ID,
    build_wiki_rename_headroom_config,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the frozen Wiki rename headroom controls.")
    parser.add_argument("--source-config", type=Path, required=True)
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    source = load_eval_config(args.source_config)
    config = build_wiki_rename_headroom_config(
        source,
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")

    public_identity = [
        {
            "id": item["id"],
            "bucket": item.get("bucket"),
            "prompt": item["prompt"],
            "allowed_tools": item.get("allowed_tools", []),
        }
        for suite in config["suites"].values()
        for item in suite["items"]
    ]
    fingerprint = hashlib.sha256(
        json.dumps(public_identity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    print(json.dumps({
        "config": str(args.output),
        "development_suite": DEVELOPMENT_SUITE_ID,
        "oracle_suite": ORACLE_SUITE_ID,
        "candidate_suite": CANDIDATE_SUITE_ID,
        "public_fingerprint_sha256": fingerprint,
    }, indent=2))


if __name__ == "__main__":
    main()
