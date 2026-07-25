"""Build the public release candidate as a fresh, single-commit repository.

    python scripts/build_release_candidate.py --out ../local-benchmark-runner-public

Why a fresh repository rather than a scrub of this history: this branch's history
contains the sealed bank as it was authored, and rewriting history is error-prone
in a way that fails silently. A fresh tree with one squashed commit cannot leak
what it never contained. The private repository keeps its full history and stays
private.

The candidate is built from tracked files only, minus the PRIVATE-class paths
below, and absolute developer paths are rewritten on the way out. Nothing is
pushed and no remote is configured; the script ends by running the strict
release-check so the result is verified rather than assumed.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

# PRIVATE-class paths. Excluded from the candidate. See docs/RELEASE_INVENTORY.md.
EXCLUDE_PATTERNS = [
    # The private original of the sealed bank. Its published copy lives at
    # banks/retired/sealed-2026s3 and is what the candidate ships.
    re.compile(r"^eval/banks/sealed-[^/]+/"),
    # Run directories: raw model responses and per-case scoring. One tracked file
    # here quotes sealed case prompts verbatim.
    re.compile(r"^runs/"),
    re.compile(r"^eval/runs/"),
    re.compile(r"^eval/reports/"),
    # Bank generators embed prompts and expected outcomes verbatim.
    re.compile(r"^scripts/build_sealed_.*_draft\.py$"),
    # The private canary registry, and any local env file.
    re.compile(r"^\.canary-registry$"),
    re.compile(r"^\.env$"),
]

# Absolute developer paths get rewritten rather than the file dropped: most of
# these are configs and verdicts whose content is otherwise publishable.
#
# Applied to BYTES, not decoded text, so line endings are never translated. A
# CRLF-to-LF conversion inside a bank would change every case file's SHA-256 and
# break the published-hash guarantee - which is exactly what happened the first
# time this script ran, and what release-check caught.
# Only the username component is replaced, and the path shape is preserved. That
# matters: several tests assert that a Windows user-profile path is *detected* as
# private material, so collapsing the whole path to a token would change what
# they test. Replacing just the account name removes the real disclosure and
# leaves the shape intact.
PLACEHOLDER_USER = b"example"
PATH_REWRITES = [
    (re.compile(rb"([A-Za-z]:\\\\Users\\\\)[A-Za-z0-9_.\-]+"), rb"\1" + PLACEHOLDER_USER),
    (re.compile(rb"([A-Za-z]:\\Users\\)[A-Za-z0-9_.\-]+"), rb"\1" + PLACEHOLDER_USER),
    (re.compile(rb"([A-Za-z]:/Users/)[A-Za-z0-9_.\-]+"), rb"\1" + PLACEHOLDER_USER),
]

# Machine-bound tests. Each needs something the public repository does not and
# should not have, so they are left in the private tree rather than shipped
# broken or quietly weakened. Reasons are recorded here because "we dropped some
# tests" is not an acceptable thing to discover later.
EXCLUDED_TESTS = {
    "tests/test_redirect_benchmark_manifest.py":
        "hard-codes an absolute path into the private sir-thaddeus product repo "
        "and verifies frozen hashes of blobs inside it",
    "tests/test_clarification_metric_backfill.py":
        "reads campaign run artifacts under runs/, which are PRIVATE-class and "
        "excluded from the release",
    "tests/test_family_autopsy_worksheet.py":
        "reads the frozen campaign run index and per-case run directories under "
        "runs/, excluded from the release",
    "tests/test_local_file_resolution_headroom.py":
        "freezes the SHA-256 of an experiment config whose developer path is "
        "redacted for publication, so the frozen hash cannot match",
    "tests/test_redirect_tool_failure_evidence_oracle.py":
        "freezes the SHA-256 of a redacted experiment config",
    "tests/test_typed_compute_interface_record.py":
        "freezes the SHA-256 of a redacted experiment config",
    "tests/test_everyday_outcome_discovery.py":
        "freezes the SHA-256 of a redacted experiment config",
}

# Anything inside a bank is hash-committed and must be copied byte for byte. No
# rewriting, no newline normalisation, no exceptions. If a bank file contained a
# developer path we would have to fix it at the source and reseal, not patch it
# on the way out.
BANK_PATH = re.compile(r"^(banks/|eval/banks/)")


def _clear_readonly(func, path, _exc) -> None:
    """Retry a delete after clearing the read-only bit.

    Git writes its object files read-only, and on Windows that blocks unlink.
    """

    import os
    import stat

    os.chmod(path, stat.S_IWRITE)
    func(path)


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=str(root), capture_output=True, text=True, check=True
    ).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def is_excluded(path: str) -> bool:
    if path in EXCLUDED_TESTS:
        return True
    return any(pattern.search(path) for pattern in EXCLUDE_PATTERNS)


def rewrite_bytes(data: bytes) -> tuple[bytes, int]:
    count = 0
    for pattern, replacement in PATH_REWRITES:
        data, hits = pattern.subn(replacement, data)
        count += hits
    return data, count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--force", action="store_true", help="Delete an existing output directory."
    )
    parser.add_argument(
        "--no-git", action="store_true", help="Copy files without creating a repository."
    )
    args = parser.parse_args()

    root = args.root.resolve()
    out = args.out.resolve()
    if out.exists():
        if not args.force:
            print(f"error: {out} already exists (use --force)", file=sys.stderr)
            return 1
        shutil.rmtree(out, onexc=_clear_readonly)
    out.mkdir(parents=True)

    files = tracked_files(root)

    # The candidate cannot check employer/customer names or canaries itself: both
    # lists are private and git-ignored, so the check reports INACTIVE there. It
    # therefore has to happen HERE, against the source tree, before anything is
    # copied. Without this the strict release-check on the candidate passes while
    # the one class of leak it cannot see goes out the door.
    guard = subprocess.run(
        [sys.executable, str(root / "scripts" / "release_check.py"),
         "--root", str(root), "--profile", "private"],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    )
    inactive = [
        line.strip()
        for line in guard.stdout.splitlines()
        if "INACTIVE" in line or "NOT FOUND" in line
    ]
    if guard.returncode != 0:
        print("source-tree release-check FAILED; refusing to build a candidate:", file=sys.stderr)
        print(guard.stdout[-3000:], file=sys.stderr)
        return guard.returncode
    print("source-tree pre-flight: release-check --profile private passed")
    for line in inactive:
        print(f"  WARNING: {line}")
    if inactive:
        print(
            "  ^ a private list is missing, so that check verified nothing. Generate\n"
            "    it (`benchrun release write-canary-registry`, `.release-check-names`)\n"
            "    and rebuild before publishing."
        )

    copied: list[str] = []
    excluded: list[str] = []
    rewritten: dict[str, int] = {}

    bank_files_verbatim = 0
    for relative in files:
        if is_excluded(relative):
            excluded.append(relative)
            continue
        source = root / relative
        if not source.is_file():
            continue
        destination = out / relative
        destination.parent.mkdir(parents=True, exist_ok=True)

        data = source.read_bytes()
        if BANK_PATH.match(relative):
            # Byte-for-byte. A bank's hash is its whole value.
            destination.write_bytes(data)
            bank_files_verbatim += 1
            copied.append(relative)
            continue

        new_data, hits = rewrite_bytes(data)
        if hits:
            rewritten[relative] = hits
        destination.write_bytes(new_data)
        copied.append(relative)

    # Anything not rewritten must be byte-identical to its source. This catches
    # accidental transformation, which is the failure mode that silently breaks
    # hashes.
    drifted = []
    for relative in copied:
        if relative in rewritten:
            continue
        if (root / relative).read_bytes() != (out / relative).read_bytes():
            drifted.append(relative)
    if drifted:
        print(
            f"error: {len(drifted)} file(s) changed without a path rewrite, "
            f"first={drifted[0]}",
            file=sys.stderr,
        )
        return 1

    print(f"candidate: {out}")
    print(f"  copied   : {len(copied)}")
    print(f"  excluded : {len(excluded)}")
    for path in excluded[:6]:
        print(f"             - {path}")
    if len(excluded) > 6:
        print(f"             ... and {len(excluded) - 6} more")
    print(f"  path-rewritten files: {len(rewritten)} ({sum(rewritten.values())} occurrences)")
    print(f"  bank files copied byte-for-byte: {bank_files_verbatim}")
    print("  byte-identity check: passed for every file not path-rewritten")
    print(f"  machine-bound tests withheld: {len(EXCLUDED_TESTS)}")
    for path, reason in sorted(EXCLUDED_TESTS.items()):
        print(f"             - {path}\n               {reason}")

    if not args.no_git:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(out), check=True)
        subprocess.run(["git", "add", "-A"], cwd=str(out), check=True)
        # No remote is configured on purpose. Publishing is a human action.
        subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=",
                "commit",
                "-q",
                "-m",
                "Initial public release\n\n"
                "Evaluation machinery for sealed-bank benchmarking: runner, case schema\n"
                "and validators, scorers, sealing and hashing tooling, family-level\n"
                "analysis with bootstrap confidence intervals, a runnable demo bank, and\n"
                "the retired sealed-2026s3 bank published in full as a worked example.\n\n"
                "Squashed initial commit. Unconsumed measurement instruments and all run\n"
                "artifacts remain in a separate private repository; MANIFEST.md carries\n"
                "their hashes so a bank released later can be checked against the hash\n"
                "published before it was measured.",
            ],
            cwd=str(out),
            check=True,
        )
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(out), capture_output=True, text=True, check=True
        ).stdout.strip()
        print(f"  git      : fresh repository, 1 commit ({head[:12]}), no remote configured")

    print("\nrunning strict release-check on the candidate...\n")
    check = subprocess.run(
        [sys.executable, str(out / "scripts" / "release_check.py"),
         "--root", str(out), "--profile", "candidate",
         "--json-out", str(out / "release-check.json")],
        cwd=str(out),
        check=False,
    )
    if check.returncode != 0:
        print("\nrelease-check FAILED on the candidate", file=sys.stderr)
        return check.returncode
    print("\ncandidate is release-check clean. Nothing has been pushed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
