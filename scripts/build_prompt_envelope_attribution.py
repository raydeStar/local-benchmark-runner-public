from __future__ import annotations

import argparse
from pathlib import Path

from benchrun.prompt_envelope import write_case_file, write_prompt_envelope_report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build frozen cases or a content-free prompt-envelope report."
    )
    parser.add_argument("--write-cases", type=Path)
    parser.add_argument("--campaign-root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.write_cases is not None:
        if args.campaign_root is not None or args.output is not None:
            parser.error("--write-cases cannot be combined with report arguments")
        print(write_case_file(args.write_cases))
        return

    if args.campaign_root is None or args.output is None:
        parser.error("report mode requires --campaign-root and --output")
    print(write_prompt_envelope_report(args.campaign_root, args.output))


if __name__ == "__main__":
    main()
