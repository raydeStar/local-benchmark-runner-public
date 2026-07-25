from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import yaml

from benchrun.local_wiki_evidence import (
    SUITE_ID,
    VALIDATION_SUITE_ID,
    build_actual_config,
    build_gold_config,
    build_validation_actual_config,
    build_validation_gold_config,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the frozen local Wiki evidence development configs.")
    parser.add_argument("--repo-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--gold", action="store_true")
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--validation", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    frozen = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    expected_ids = [item["id"] for item in frozen["items"]]
    event = "local_wiki_evidence_packet"
    activation = None
    if args.candidate:
        activation = {
            item_id: (event, not item_id.startswith("ordinary_"))
            for item_id in expected_ids
        }

    kwargs = {
        "repo_path": args.repo_path,
        "base_url": args.base_url,
        "model": args.model,
        "quantization": args.quantization,
    }
    if args.validation:
        config = build_validation_gold_config(**kwargs) if args.gold else build_validation_actual_config(
            **kwargs, activation_expectations=activation
        )
        suite_id = VALIDATION_SUITE_ID
    else:
        config = build_gold_config(**kwargs) if args.gold else build_actual_config(
            **kwargs, activation_expectations=activation
        )
        suite_id = SUITE_ID
    suite = next(iter(config["suites"].values()))
    actual_ids = [item["id"] for item in suite["items"]]
    if actual_ids != expected_ids:
        raise ValueError(f"Frozen item identity mismatch: expected={expected_ids}, actual={actual_ids}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    fingerprint = hashlib.sha256(
        json.dumps(frozen, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    print(json.dumps({
        "config": str(args.output),
        "suite": suite_id,
        "selection_fingerprint_sha256": fingerprint,
        "gold": args.gold,
        "candidate": args.candidate,
        "validation": args.validation,
    }, indent=2))


if __name__ == "__main__":
    main()
