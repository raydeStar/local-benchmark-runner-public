from pathlib import Path

from benchrun.qlora_smoke import (
    DEFAULT_SEED,
    audit_synthetic_dataset,
    build_nonce_examples,
    dataset_fingerprint,
    exact_reproduction,
    repeat_examples,
)


def test_nonce_generator_is_deterministic_unique_and_answer_blind() -> None:
    first = build_nonce_examples()
    second = build_nonce_examples(seed=DEFAULT_SEED)

    assert first == second
    assert len(first) == 4
    assert len({example.prompt for example in first}) == 4
    assert len({example.response for example in first}) == 4
    assert all(example.response not in example.prompt for example in first)
    assert dataset_fingerprint(first) == (
        "bb73432e116614115b58e0f72de04f71152925cd4faf5e0184f05b2e101efad2"
    )


def test_repeat_examples_has_frozen_record_count_and_order() -> None:
    examples = build_nonce_examples()
    repeated = repeat_examples(examples)

    assert len(repeated) == 32
    assert repeated[:4] == examples
    assert repeated[-4:] == examples


def test_contamination_audit_detects_exact_nonce_collision(tmp_path: Path) -> None:
    examples = build_nonce_examples()
    repeated = repeat_examples(examples)
    clean = tmp_path / "clean"
    clean.mkdir()

    clean_audit = audit_synthetic_dataset(
        examples,
        repeated_examples=repeated,
        source_roots=[clean],
    )
    assert clean_audit.passed

    collision = tmp_path / "collision.md"
    collision.write_text(examples[0].response, encoding="utf-8")
    failed_audit = audit_synthetic_dataset(
        examples,
        repeated_examples=repeated,
        source_roots=[tmp_path],
    )
    assert not failed_audit.passed
    assert failed_audit.exact_collisions


def test_contamination_audit_prunes_ignored_directories(tmp_path: Path) -> None:
    examples = build_nonce_examples()
    ignored = tmp_path / "node_modules" / "nested"
    ignored.mkdir(parents=True)
    (ignored / "collision.txt").write_text(examples[0].response, encoding="utf-8")

    audit = audit_synthetic_dataset(
        examples,
        repeated_examples=repeat_examples(examples),
        source_roots=[tmp_path],
    )

    assert audit.passed
    assert audit.scanned_files == 0


def test_exact_reproduction_does_not_accept_wrappers() -> None:
    assert exact_reproduction("cx-123", "cx-123")
    assert exact_reproduction("  cx-123\n", "cx-123")
    assert not exact_reproduction("Result: cx-123", "cx-123")
