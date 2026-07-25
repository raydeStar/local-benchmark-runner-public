from __future__ import annotations

import argparse
from pathlib import Path

from benchrun.capability_route_oracle import write_capability_route_oracle


def main() -> None:
    parser = argparse.ArgumentParser(description="Derive the scorer-blind capability route oracle.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--raw-run", type=Path, required=True)
    parser.add_argument("--harness-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path = write_capability_route_oracle(
        manifest_path=args.manifest,
        raw_run_path=args.raw_run,
        harness_run_path=args.harness_run,
        output_path=args.output,
    )
    print(path)


if __name__ == "__main__":
    main()
