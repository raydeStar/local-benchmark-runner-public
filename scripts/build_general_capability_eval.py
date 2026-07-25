from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from benchrun.general_capability import (
    build_eval_config,
    build_selection_manifest,
    load_excluded_mmlu_ids,
    load_frozen_datasets,
    select_public_rows,
    validate_selection_manifest,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the frozen five-category Sir Thaddeus development battery."
    )
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--write-manifest", action="store_true")
    parser.add_argument("--allow-download", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="lfm2.5-8b-a1b")
    parser.add_argument("--quantization", default="Q4_K_M")
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--context-tokens", type=int, default=8192)
    args = parser.parse_args()

    datasets = load_frozen_datasets(local_files_only=not args.allow_download)
    excluded = load_excluded_mmlu_ids(Path("experiments/suites"))
    selected = select_public_rows(datasets, excluded_mmlu_ids=excluded)
    fingerprints = {
        category: str(getattr(dataset, "_fingerprint", ""))
        for category, dataset in datasets.items()
    }
    manifest = build_selection_manifest(selected, dataset_fingerprints=fingerprints)

    if args.write_manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    else:
        if not args.manifest.is_file():
            raise FileNotFoundError(
                f"Frozen selection manifest is missing: {args.manifest}. "
                "Use --write-manifest only while predeclaring a new suite."
            )
        frozen = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        validate_selection_manifest(manifest, frozen)

    config = build_eval_config(
        selected,
        repo_path=args.repo_path,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
        max_tokens=args.max_tokens,
        context_tokens=args.context_tokens,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    print(json.dumps({
        "config": str(args.output),
        "manifest": str(args.manifest),
        "suite_fingerprint": manifest["fingerprint_sha256"],
        "category_counts": manifest["category_counts"],
    }, indent=2))


if __name__ == "__main__":
    main()
