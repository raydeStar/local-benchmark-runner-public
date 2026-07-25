from __future__ import annotations

import argparse
from pathlib import Path

from benchrun.redirect_baseline import write_redirect_baseline_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the answer-blind redirect baseline report.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    paths = write_redirect_baseline_report(
        manifest_path=args.manifest,
        run_paths=args.run,
        output_path=args.output,
    )
    for kind, path in paths.items():
        print(f"{kind}: {path}")


if __name__ == "__main__":
    main()
