from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from benchrun.tool_verification_suite import (
    build_eval_config,
    build_selection_manifest,
    load_excluded_prompt_hashes,
    load_frozen_gsm1k,
    select_rows,
    validate_selection_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the fresh answer-hidden tool-verification development slice."
    )
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--suite-id", default="tool-integrated-verification-dev-10-v1")
    parser.add_argument(
        "--selection-seed",
        default="sir-thaddeus-tool-integrated-verification-dev-10-v1",
    )
    parser.add_argument("--suites-root", type=Path, default=Path("experiments/suites"))
    parser.add_argument("--write-manifest", action="store_true")
    parser.add_argument("--allow-download", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--context-tokens", type=int, default=8192)
    args = parser.parse_args()

    dataset = load_frozen_gsm1k(local_files_only=not args.allow_download)
    excluded = load_excluded_prompt_hashes(args.suites_root)
    # Rebuilding the same predeclared manifest must be idempotent. Its own
    # prior selection is not a consumed external suite, so remove those hashes
    # from the exclusion set before ranking again.
    if args.manifest.is_file():
        prior = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        for item in prior.get("items", []):
            if isinstance(item, dict):
                excluded.discard(str(item.get("prompt_sha256") or "").lower())
    selected = select_rows(
        dataset,
        excluded_prompt_hashes=excluded,
        selection_seed=args.selection_seed,
    )
    generated_manifest = build_selection_manifest(
        selected,
        dataset_fingerprint=str(getattr(dataset, "_fingerprint", "")),
        suite_id=args.suite_id,
        selection_seed=args.selection_seed,
    )

    if args.write_manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(
            json.dumps(generated_manifest, indent=2) + "\n", encoding="utf-8"
        )
    else:
        frozen = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        validate_selection_manifest(generated_manifest, frozen)

    config = build_eval_config(
        selected,
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
        max_tokens=args.max_tokens,
        context_tokens=args.context_tokens,
        suite_id=args.suite_id,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "config": str(args.output),
                "manifest": str(args.manifest),
                "suite_fingerprint": generated_manifest["fingerprint_sha256"],
                "item_count": generated_manifest["item_count"],
                "excluded_item_count": len(excluded),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
