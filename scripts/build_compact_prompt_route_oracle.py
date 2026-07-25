from __future__ import annotations

import argparse
from pathlib import Path

from benchrun.capability_route_oracle import write_capability_route_composite


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Derive the answer-blind compact-prompt capability route oracle."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--compact-run", type=Path, required=True)
    parser.add_argument("--harness-run", type=Path, required=True)
    parser.add_argument("--raw-control-run", type=Path, required=True)
    parser.add_argument("--compact-config-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path = write_capability_route_composite(
        manifest_path=args.manifest,
        direct_run_path=args.compact_run,
        harness_run_path=args.harness_run,
        direct_route="compact_direct",
        direct_config_sha256=args.compact_config_sha256,
        output_path=args.output,
        raw_control_run_path=args.raw_control_run,
    )
    print(path)


if __name__ == "__main__":
    main()
