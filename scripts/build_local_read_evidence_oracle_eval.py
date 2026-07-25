from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.local_read_evidence_oracle import (
    CONTROL_SUITE_ID,
    GOLD_SUITE_ID,
    build_local_read_evidence_oracle_config,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the frozen evaluator-only local-read evidence oracle."
    )
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    config = build_local_read_evidence_oracle_config(
        repo_path=args.repo_path,
        selection_path=args.selection,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    selection_hash = hashlib.sha256(args.selection.read_bytes()).hexdigest()
    print(
        json.dumps(
            {
                "config": str(args.output),
                "control_suite": CONTROL_SUITE_ID,
                "gold_suite": GOLD_SUITE_ID,
                "selection_sha256": selection_hash,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
