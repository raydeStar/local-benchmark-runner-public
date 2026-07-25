from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.wiki_rename_execution_guard import build_wiki_rename_execution_guard_config


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Wiki rename execution-guard v5 configs.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    config = build_wiki_rename_execution_guard_config(
        repo_path=args.repo_path, base_url=args.base_url,
        model=args.model, quantization=args.quantization)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    fingerprints = {}
    for suite_id, suite in config["suites"].items():
        identity = [{
            "id": item["id"], "bucket": item.get("bucket"),
            "prompt": item["prompt"], "allowed_tools": item.get("allowed_tools", []),
        } for item in suite["items"]]
        fingerprints[suite_id] = hashlib.sha256(
            json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    print(json.dumps({"config": str(args.output), "public_fingerprints": fingerprints}, indent=2))


if __name__ == "__main__":
    main()
