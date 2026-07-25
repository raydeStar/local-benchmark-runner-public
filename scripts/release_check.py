"""Pre-publication gate. Exits nonzero on any finding.

Run via `make release-check` or directly:

    python scripts/release_check.py --root .

Checks, in order of how badly each one would hurt if it failed silently:

    banks              every bank verifies against its sealed manifest
    export-refusal     the exporter really does refuse an unretired sealed bank
    tracked-private    no tracked file matches a PRIVATE-class path pattern
    canary             no tracked file contains a registered canary string
    secrets            no credentials in tracked files (gitleaks if available)
    local-paths        no absolute developer paths or machine names
    named-systems      no employer or customer system names

This is designed to pass in the public repository, where there are no protected
banks and no canary registry: the sealed-bank checks become no-ops and say so,
rather than silently reporting success over an empty set.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchrun.bank import (  # noqa: E402
    MANIFEST_JSON,
    SealedBankExportRefused,
    assert_bank_contents_publishable,
    validate_bank,
    verify_sealed_bank,
)
from benchrun.release_guard import (  # noqa: E402
    CANARY_REGISTRY_FILENAME,
    discover_banks,
    load_canary_registry,
    protected_bank_roots,
    scan_files_for_canaries,
)

PRIVATE_PATH_PATTERNS = [
    re.compile(r"^eval/banks/sealed-[^/]+/(cases|fixtures)/"),
    re.compile(r"^eval/banks/[^/]+/(AUTHOR_REVIEW\.md|QUESTION_INDEX\.md)$"),
    re.compile(r"^runs/"),
    re.compile(r"^scripts/build_sealed_.*_draft\.py$"),
    re.compile(r"^\.env$"),
    re.compile(r"^\.canary-registry$"),
]

SECRET_PATTERNS = {
    "openai_key": re.compile(r"sk-[A-Za-z0-9]{32,}"),
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9\-_]{20,}"),
    "openrouter_key": re.compile(r"sk-or-v1-[a-f0-9]{40,}"),
    "hf_token": re.compile(r"\bhf_[A-Za-z0-9]{30,}"),
    "github_pat": re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,}"),
    "aws_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "slack_token": re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"),
    "google_key": re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"),
    "private_key": re.compile(r"-----BEGIN (RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
    "conn_string": re.compile(r"(?i)(Server|Data Source)\s*=[^;\n]{3,};[^\n]*(Password|Pwd)\s*="),
}

# The rule this expresses is "no developer identity in a path", not "no absolute
# path". Several configs legitimately document a Windows path shape pointing at a
# sibling product repository; what must not ship is the real account name. These
# placeholders are therefore permitted, and anything else under Users/ is not.
PLACEHOLDER_USERS = {"example", "user", "username", "youruser", "your-user", "home", "runner"}
LOCAL_PATH_PATTERN = re.compile(
    r"[A-Za-z]:[\\/]{1,2}Users[\\/]{1,2}(?!(?:" + "|".join(PLACEHOLDER_USERS) + r")\b)[A-Za-z0-9_.\-]+"
)
# Employer and customer system names are NOT hard-coded here. This script is
# published, and a list of the names you are trying to keep out of a public
# repository is itself a disclosure. The names live in a local, git-ignored file
# -- same arrangement as the canary registry: ship the scanner, not the strings.
#
#   .release-check-names   one name or regex fragment per line, # for comments
#
# With no file present the check reports as inactive rather than silently
# passing, so an empty result is never mistaken for a clean one.
NAMED_SYSTEMS_FILENAME = ".release-check-names"

# Fake tokens that exist to test the scanners. Keep this list short and explicit.
ALLOWLIST = {
    "tests/test_everyday_scorecard.py",
    "scripts/release_check.py",
    "tests/test_release_guard.py",
}

TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".cfg", ".ini",
    ".csv", ".tsv", ".html", ".js", ".ts", ".sh", ".ps1", ".example", "",
}


# Checks whose findings are expected in the private tree, where the sealed bank
# is legitimately tracked, but must be zero in the release candidate.
CANDIDATE_ONLY_CHECKS = {"tracked-private", "canary"}
# Checks that should be scrubbed before release but do not indicate a leak of
# measurement content, so they are advisory in the private tree.
ADVISORY_IN_PRIVATE = {"local-paths", "named-systems"}


class Findings:
    def __init__(self, profile: str = "candidate") -> None:
        self.profile = profile
        self.rows: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []
        self.notes: list[str] = []

    def fail(self, check: str, detail: str) -> None:
        """Record a finding, demoting it to a warning where the profile allows."""

        if self.profile == "private" and check in (CANDIDATE_ONLY_CHECKS | ADVISORY_IN_PRIVATE):
            self.warnings.append((check, detail))
            return
        self.rows.append((check, detail))

    def note(self, message: str) -> None:
        self.notes.append(message)

    @property
    def ok(self) -> bool:
        return not self.rows


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=str(root), capture_output=True, text=True, check=True
    ).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def read_text(path: Path) -> str | None:
    if path.suffix.lower() not in TEXT_SUFFIXES:
        try:
            if b"\x00" in path.read_bytes()[:2048]:
                return None
        except OSError:
            return None
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def check_banks(root: Path, findings: Findings) -> None:
    banks = discover_banks(root)
    if not banks:
        findings.note("banks: no banks found in this tree")
        return
    for bank_root in banks:
        rel = bank_root.relative_to(root).as_posix()
        if (bank_root / MANIFEST_JSON).is_file():
            try:
                report = verify_sealed_bank(bank_root)
            except ValueError as exc:
                findings.fail("banks", f"{rel}: {exc}")
                continue
            errors = [i for i in report.issues if i.severity == "error"]
            if errors:
                findings.fail(
                    "banks",
                    f"{rel}: {len(errors)} verification error(s): {errors[0].message}",
                )
            else:
                findings.note(f"banks: {rel} verified, sha256={report.bank_sha256}")
        else:
            report = validate_bank(bank_root)
            errors = [i for i in report.issues if i.severity == "error"]
            if errors:
                findings.fail("banks", f"{rel}: {len(errors)} validation error(s): {errors[0].message}")
            else:
                findings.note(f"banks: {rel} validated (unsealed), sha256={report.bank_sha256}")


def check_export_refusal(root: Path, findings: Findings) -> None:
    """Functional self-test: the guard must actually raise, not just exist."""

    protected = protected_bank_roots(root)
    if not protected:
        findings.note("export-refusal: no protected banks in this tree (expected in the public repo)")
        return
    for bank_root in protected:
        rel = bank_root.relative_to(root).as_posix()
        try:
            assert_bank_contents_publishable(bank_root)
        except SealedBankExportRefused:
            findings.note(f"export-refusal: correctly refused {rel}")
        else:
            findings.fail(
                "export-refusal",
                f"{rel} is sealed and unretired but the exporter allowed its contents",
            )


def check_tracked_private(root: Path, files: list[str], findings: Findings) -> None:
    hits = [f for f in files if any(p.search(f) for p in PRIVATE_PATH_PATTERNS)]
    for path in hits:
        findings.fail("tracked-private", f"{path} matches a PRIVATE-class pattern but is tracked")
    if not hits:
        findings.note(f"tracked-private: clean across {len(files)} tracked files")


def check_canaries(root: Path, files: list[str], findings: Findings) -> None:
    registry = root / CANARY_REGISTRY_FILENAME
    canaries = load_canary_registry(registry)
    if not canaries:
        findings.note(
            f"canary: no registry at {CANARY_REGISTRY_FILENAME}; content checking inactive "
            "(expected in the public repo, NOT expected in the private tree)"
        )
        return
    violations = scan_files_for_canaries(
        [root / f for f in files], canaries, repo_root=root, registry_path=registry
    )
    for violation in violations:
        findings.fail("canary", violation.render())
    if not violations:
        findings.note(f"canary: clean, {len(canaries)} registered strings checked")


def check_secrets(root: Path, files: list[str], findings: Findings) -> None:
    if shutil.which("gitleaks"):
        result = subprocess.run(
            ["gitleaks", "detect", "--no-git=false", "--redact", "--exit-code", "1"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            findings.fail("secrets", f"gitleaks reported findings:\n{result.stdout[-2000:]}")
        else:
            findings.note("secrets: gitleaks clean over tree and history")
        return

    findings.note("secrets: gitleaks not installed; using built-in regex scan of tracked files")
    for rel in files:
        if rel in ALLOWLIST:
            continue
        text = read_text(root / rel)
        if text is None:
            continue
        for name, pattern in SECRET_PATTERNS.items():
            match = pattern.search(text)
            if match:
                findings.fail("secrets", f"{rel}: possible {name} ({match.group(0)[:16]}...)")
                break


def check_local_paths(root: Path, files: list[str], findings: Findings) -> None:
    for rel in files:
        if rel in ALLOWLIST:
            continue
        text = read_text(root / rel)
        if text is None:
            continue
        match = LOCAL_PATH_PATTERN.search(text)
        if match:
            findings.fail("local-paths", f"{rel}: absolute developer path {match.group(0)!r}")


def load_named_systems(root: Path) -> re.Pattern[str] | None:
    """Compile the private employer/customer name list, if one is present."""

    path = root / NAMED_SYSTEMS_FILENAME
    if not path.is_file():
        return None
    names = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if not names:
        return None
    return re.compile(r"(?i)\b(" + "|".join(re.escape(name) for name in names) + r")\b")


def check_named_systems(root: Path, files: list[str], findings: Findings) -> None:
    pattern = load_named_systems(root)
    if pattern is None:
        findings.note(
            f"named-systems: no {NAMED_SYSTEMS_FILENAME} present, so this check is "
            "INACTIVE. Expected in the public repo; in the private tree, add the "
            "file to enable it."
        )
        return
    hits = 0
    for rel in files:
        if rel in ALLOWLIST:
            continue
        text = read_text(root / rel)
        if text is None:
            continue
        match = pattern.search(text)
        if match:
            hits += 1
            findings.fail("named-systems", f"{rel}: employer/customer system name {match.group(0)!r}")
    if not hits:
        findings.note("named-systems: clean against the private name list")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", type=Path)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument(
        "--profile",
        choices=("candidate", "private"),
        default="candidate",
        help=(
            "candidate (default): strict, everything must be clean - use in CI and "
            "on the release candidate. private: the sealed bank is expected to be "
            "tracked, so sealed-path and canary hits are reported as warnings."
        ),
    )
    args = parser.parse_args()
    root = args.root.resolve()

    findings = Findings(profile=args.profile)
    files = tracked_files(root)

    check_banks(root, findings)
    check_export_refusal(root, findings)
    check_tracked_private(root, files, findings)
    check_canaries(root, files, findings)
    check_secrets(root, files, findings)
    check_local_paths(root, files, findings)
    check_named_systems(root, files, findings)

    print(
        f"release-check [{args.profile}] over {len(files)} tracked files in {root}\n"
    )
    for note in findings.notes:
        print(f"  ok    {note}")

    if findings.warnings:
        counts: dict[str, int] = {}
        for check, _detail in findings.warnings:
            counts[check] = counts.get(check, 0) + 1
        print()
        for check, count in sorted(counts.items()):
            print(f"  warn  [{check}] {count} finding(s), expected in the private tree")
        print("        (these must be zero in the release candidate; run --profile candidate)")

    if findings.rows:
        print()
        for check, detail in findings.rows:
            print(f"  FAIL  [{check}] {detail}")

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(
                {
                    "ok": findings.ok,
                    "profile": args.profile,
                    "tracked_files": len(files),
                    "notes": findings.notes,
                    "warnings": [{"check": c, "detail": d} for c, d in findings.warnings],
                    "findings": [{"check": c, "detail": d} for c, d in findings.rows],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    print()
    if findings.ok:
        suffix = f" ({len(findings.warnings)} warning(s))" if findings.warnings else ""
        print(f"release-check PASSED{suffix}")
        return 0
    print(f"release-check FAILED with {len(findings.rows)} finding(s)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
