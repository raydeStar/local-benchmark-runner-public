"""Tests for the guard rails that keep unretired sealed banks private.

The point of these tests is that the refusal is *enforced*, not merely
documented. Each one asserts a specific way the mistake could be made.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from benchrun.bank import (
    SealedBankExportRefused,
    assert_bank_contents_publishable,
    copy_bank_for_release,
    load_bank_cases,
    load_bank_spec,
    retire_bank,
    seal_bank,
    validate_bank,
    verify_sealed_bank,
    write_publishable_bank_export,
)
from benchrun.release_guard import (
    bank_is_protected,
    guard_commit,
    load_canary_registry,
    protected_bank_roots,
    scan_files_for_canaries,
    write_canary_registry,
)
from test_bank import _init_git_repo, _write_bank

REPO = Path(__file__).resolve().parents[1]
SEALED_2026S3 = REPO / "eval" / "banks" / "sealed-2026s3"
SEALED_2026S3_SHA256 = "89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd"
RETIREMENT_DATE = __import__("datetime").date(2026, 7, 25)


def _sealed_bank(tmp_path: Path) -> Path:
    """Build and seal a synthetic bank in its own git repos."""

    evaluator = tmp_path / "evaluator"
    harness = tmp_path / "harness"
    evaluator.mkdir()
    harness.mkdir()
    bank = _write_bank(evaluator)
    (harness / "README.md").write_text("harness\n", encoding="utf-8")
    _init_git_repo(evaluator)
    _init_git_repo(harness)
    seal_bank(bank, harness_repo=harness, evaluator_repo=evaluator)
    return bank


# --------------------------------------------------------------------------
# Export refusal
# --------------------------------------------------------------------------


def test_sealed_unretired_bank_refuses_content_publication(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)

    manifest = json.loads((bank / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["sealed"] is True
    assert manifest["retired_on"] is None

    with pytest.raises(SealedBankExportRefused):
        assert_bank_contents_publishable(bank)


def test_exporter_refuses_include_contents_for_sealed_bank(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)

    with pytest.raises(SealedBankExportRefused):
        write_publishable_bank_export(
            bank, tmp_path / "leak.json", include_contents=True
        )
    assert not (tmp_path / "leak.json").exists()


def test_copy_for_release_refuses_sealed_bank(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    destination = tmp_path / "public" / "bank"

    with pytest.raises(SealedBankExportRefused):
        copy_bank_for_release(bank, destination)
    assert not destination.exists()


def test_hash_only_export_still_works_and_omits_local_paths(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)

    output = write_publishable_bank_export(bank, tmp_path / "public.json")
    payload = json.loads(output.read_text(encoding="utf-8"))

    assert payload["bank_sha256"]
    assert payload["case_hashes"]
    assert payload["retired_on"] is None
    assert "cases" not in payload

    # The real test: no prompt, canary or expected-outcome text from any case
    # may appear anywhere in the export.
    spec = load_bank_spec(bank)
    serialised = json.dumps(payload, ensure_ascii=False).casefold()
    for _path, case in load_bank_cases(bank, spec):
        assert case.prompt.casefold() not in serialised
        assert case.canary.casefold() not in serialised
        for fixture_name in case.fixtures:
            fixture_text = (bank / spec.fixture_root / fixture_name).read_text(
                encoding="utf-8"
            )
            assert fixture_text.strip().casefold() not in serialised

    # Provenance is commit SHAs only; the checkout path must not travel.
    assert "path" not in payload["evaluator_repository"]
    assert "commit" in payload["evaluator_repository"]
    assert "Users" not in json.dumps(payload)


# --------------------------------------------------------------------------
# Retirement unlocks publication, without moving the hash
# --------------------------------------------------------------------------


def test_retirement_unlocks_publication_and_preserves_bank_hash(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    before = verify_sealed_bank(bank).bank_sha256

    manifest = retire_bank(
        bank,
        retired_on=RETIREMENT_DATE,
        cause_of_death="Consumed by two campaigns; contents published as a worked example.",
        seasons_served="test-s1",
        campaigns_served=["synthetic-campaign-v1"],
    )

    assert manifest["retired_on"] == "2026-07-25"
    assert manifest["retirement"]["cause_of_death"].startswith("Consumed")

    # The whole credibility play: retiring must not move the hash, and the
    # published bank must stay verifiable forever, because `bank verify` over a
    # released bank is what lets a reader check the predeclared hash.
    after = verify_sealed_bank(bank)
    assert after.bank_sha256 == before
    assert after.valid is True
    assert [issue for issue in after.issues if issue.severity == "error"] == []
    assert validate_bank(bank, for_sealing=True).bank_sha256 == before

    # And publication is now permitted.
    assert_bank_contents_publishable(bank)
    destination = copy_bank_for_release(bank, tmp_path / "public" / "bank")
    assert (destination / "cases").is_dir()
    assert not bank_is_protected(bank)

    # The copy must verify to the same hash: published bank == sealed bank.
    copied = verify_sealed_bank(destination)
    assert copied.bank_sha256 == before
    assert copied.valid is True


def test_retirement_requires_a_cause_and_refuses_twice(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)

    with pytest.raises(ValueError, match="cause_of_death"):
        retire_bank(
            bank,
            retired_on=RETIREMENT_DATE,
            cause_of_death="   ",
            seasons_served="test-s1",
            campaigns_served=[],
        )

    retire_bank(
        bank,
        retired_on=RETIREMENT_DATE,
        cause_of_death="Consumed.",
        seasons_served="test-s1",
        campaigns_served=[],
    )
    with pytest.raises(ValueError, match="already retired"):
        retire_bank(
            bank,
            retired_on=RETIREMENT_DATE,
            cause_of_death="Consumed again.",
            seasons_served="test-s1",
            campaigns_served=[],
        )


def test_retirement_refuses_a_bank_that_fails_verification(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    (bank / "fixtures" / "invoice-a.txt").write_text("tampered\n", encoding="utf-8")

    with pytest.raises(ValueError, match="fails verification"):
        retire_bank(
            bank,
            retired_on=RETIREMENT_DATE,
            cause_of_death="Consumed.",
            seasons_served="test-s1",
            campaigns_served=[],
        )


# --------------------------------------------------------------------------
# author_verified gate on sealing
# --------------------------------------------------------------------------


def test_sealing_refuses_when_cases_are_not_author_verified(tmp_path: Path) -> None:
    evaluator = tmp_path / "evaluator"
    harness = tmp_path / "harness"
    evaluator.mkdir()
    harness.mkdir()
    bank = _write_bank(evaluator, verified=False)
    (harness / "README.md").write_text("harness\n", encoding="utf-8")
    _init_git_repo(evaluator)
    _init_git_repo(harness)

    with pytest.raises(ValueError, match="not sealing-ready"):
        seal_bank(bank, harness_repo=harness, evaluator_repo=evaluator)

    assert not (bank / "MANIFEST.json").exists()
    report = validate_bank(bank, for_sealing=True)
    assert {issue.code for issue in report.issues} == {"author_verification"}


# --------------------------------------------------------------------------
# Commit guard: paths and canary content
# --------------------------------------------------------------------------


def test_commit_guard_blocks_paths_inside_a_sealed_bank(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    relative = (bank / "cases" / "file-a.json").relative_to(repo_root).as_posix()

    violations = guard_commit(repo_root, paths=[relative])
    kinds = {violation.kind for violation in violations}

    assert "sealed-bank-path" in kinds


def test_commit_guard_blocks_a_canary_anywhere_in_the_tree(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    registry, count = write_canary_registry(repo_root, repo_root / ".canary-registry")
    assert count == 4

    # A canary pasted into an innocuous-looking file, far from the bank.
    stray = repo_root / "docs" / "notes.md"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_text("Debug note: TEST-BILL-4471 reproduced the failure.\n", encoding="utf-8")

    violations = guard_commit(repo_root, paths=["docs/notes.md"], registry_path=registry)

    assert [violation.kind for violation in violations] == ["canary"]
    assert "TEST-BILL-4471" in violations[0].detail


def test_canary_registry_does_not_flag_itself(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    registry, _ = write_canary_registry(repo_root, repo_root / ".canary-registry")

    violations = scan_files_for_canaries(
        [registry],
        load_canary_registry(registry),
        repo_root=repo_root,
        registry_path=registry,
    )

    assert violations == []


def test_missing_registry_disables_content_checks_but_not_path_checks(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    relative = (bank / "cases" / "file-a.json").relative_to(repo_root).as_posix()
    assert not (repo_root / ".canary-registry").exists()

    violations = guard_commit(repo_root, paths=[relative])

    assert [violation.kind for violation in violations] == ["sealed-bank-path"]


def test_retired_bank_paths_are_no_longer_blocked(tmp_path: Path) -> None:
    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    retire_bank(
        bank,
        retired_on=RETIREMENT_DATE,
        cause_of_death="Consumed.",
        seasons_served="test-s1",
        campaigns_served=[],
    )
    relative = (bank / "cases" / "file-a.json").relative_to(repo_root).as_posix()

    assert protected_bank_roots(repo_root) == []
    assert guard_commit(repo_root, paths=[relative]) == []


def test_stale_registry_does_not_block_publishing_a_retired_bank(tmp_path: Path) -> None:
    """Retirement must unlock publication even if the registry still lists it.

    Without this exemption the canary check would block the exact commit that
    retirement exists to permit, because a published bank's cases legitimately
    contain their own canaries.
    """

    bank = _sealed_bank(tmp_path)
    repo_root = bank.parent
    registry, count = write_canary_registry(repo_root, repo_root / ".canary-registry")
    assert count == 4  # registry captured the canaries while the bank was sealed

    retire_bank(
        bank,
        retired_on=RETIREMENT_DATE,
        cause_of_death="Consumed.",
        seasons_served="test-s1",
        campaigns_served=[],
    )
    relative = (bank / "cases" / "file-a.json").relative_to(repo_root).as_posix()

    assert guard_commit(repo_root, paths=[relative], registry_path=registry) == []

    # But the same canary pasted outside a bank is still blocked.
    stray = repo_root / "notes.md"
    stray.write_text("TEST-BILL-4471\n", encoding="utf-8")
    violations = guard_commit(repo_root, paths=["notes.md"], registry_path=registry)
    assert [violation.kind for violation in violations] == ["canary"]


def test_unparseable_bank_spec_fails_closed(tmp_path: Path) -> None:
    """A YAML typo must not turn a protected bank into a publishable one."""

    bank = tmp_path / "broken-bank"
    bank.mkdir()
    (bank / "bank.yaml").write_text("id: [this is not: valid\n", encoding="utf-8")

    assert bank_is_protected(bank) is True


def test_unreadable_manifest_fails_closed(tmp_path: Path) -> None:
    bank = tmp_path / "bank"
    bank.mkdir()
    (bank / "bank.yaml").write_text("id: whatever\n", encoding="utf-8")
    (bank / "MANIFEST.json").write_text("{not json", encoding="utf-8")

    assert bank_is_protected(bank) is True


def test_dev_tier_bank_is_not_protected(tmp_path: Path) -> None:
    evaluator = tmp_path / "evaluator"
    evaluator.mkdir()
    bank = _write_bank(evaluator)
    config_path = bank / "bank.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config["trust_tier"] = "dev"
    config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")

    assert bank_is_protected(bank) is False


# --------------------------------------------------------------------------
# Bank hash stability for the real instrument
# --------------------------------------------------------------------------


@pytest.mark.skipif(
    not (SEALED_2026S3 / "MANIFEST.json").is_file(),
    reason="private sealed bank is absent from the public tree",
)
def test_sealed_2026s3_hashes_to_its_predeclared_value() -> None:
    """The published-before-measurement hash must still match the instrument."""

    report = verify_sealed_bank(SEALED_2026S3)

    assert report.bank_sha256 == SEALED_2026S3_SHA256
    assert [issue for issue in report.issues if issue.severity == "error"] == []


PUBLISHED_2026S3 = REPO / "banks" / "retired" / "sealed-2026s3"


@pytest.mark.skipif(
    not (PUBLISHED_2026S3 / "MANIFEST.json").is_file(),
    reason="published bank copy is absent",
)
def test_published_bank_copy_matches_the_predeclared_hash() -> None:
    """The whole credibility play: released bank == bank committed to beforehand."""

    report = verify_sealed_bank(PUBLISHED_2026S3)

    assert report.bank_sha256 == SEALED_2026S3_SHA256
    assert report.valid is True
    # And it must carry no developer paths, since this copy is what ships.
    manifest = (PUBLISHED_2026S3 / "MANIFEST.json").read_text(encoding="utf-8")
    assert "Users" not in manifest


def test_module_invocation_actually_dispatches_a_command() -> None:
    """`python -m benchrun.cli` must run the CLI, not import and exit 0.

    Regression guard for a silent-failure class: without a __main__ block the
    module imports, runs nothing and exits 0, so a CI verification step invoked
    that way reports success without verifying anything.
    """

    import subprocess
    import sys

    completed = subprocess.run(
        [sys.executable, "-m", "benchrun.cli", "--help"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(REPO),
    )

    assert completed.returncode == 0
    assert "quickstart" in completed.stdout

    # And a failing command must report failure rather than a silent zero.
    missing = subprocess.run(
        [sys.executable, "-m", "benchrun.cli", "bank", "verify", "banks/demo"],
        capture_output=True,
        text=True,
        check=False,
        cwd=str(REPO),
    )
    assert missing.returncode != 0
