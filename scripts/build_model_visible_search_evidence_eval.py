from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from benchrun.model_visible_search_evidence import (
    build_eval_config,
    build_selection_manifest,
    validate_selection_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the frozen model-visible search evidence config.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="lfm2.5-8b-a1b")
    parser.add_argument("--quantization", default="Q4_K_M")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--context-tokens", type=int, default=8192)
    args = parser.parse_args()

    actual = build_selection_manifest()
    frozen = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    validate_selection_manifest(actual, frozen)
    config = build_eval_config(
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
        max_tokens=args.max_tokens,
        context_tokens=args.context_tokens,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(json.dumps({"config": str(args.output), **actual}, indent=2))


if __name__ == "__main__":
    main()
