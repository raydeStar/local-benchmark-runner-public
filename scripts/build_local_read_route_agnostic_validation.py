from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from benchrun.local_read_route_agnostic_validation import (
    build_route_agnostic_validation_config,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--model", default="liquid/lfm2.5-1.2b")
    parser.add_argument("--quantization", default="Q4_K_M")
    args = parser.parse_args()

    config = build_route_agnostic_validation_config(
        repo_path=args.repo,
        base_url=args.base_url,
        model=args.model,
        quantization=args.quantization,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
