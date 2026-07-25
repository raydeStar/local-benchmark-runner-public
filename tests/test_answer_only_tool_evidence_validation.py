from pathlib import Path

from benchrun.eval_config import load_eval_config


def test_validation_slice_is_disjoint_balanced_and_local() -> None:
    root = Path(__file__).parents[1]
    development = load_eval_config(root / "configs" / "answer-only-tool-evidence-projection-v1.yml")
    validation = load_eval_config(
        root / "configs" / "answer-only-tool-evidence-validation-baseline-v1.yml"
    )

    dev_suite = development.suites["answer-only-tool-evidence-oracle-dev-12-v1"]
    suite = validation.suites["answer-only-tool-evidence-validation-16-v1"]
    assert len(suite.items) == 16
    assert sum(item.bucket.startswith("positive_") for item in suite.items) == 8
    assert sum(item.bucket.startswith("negative_") for item in suite.items) == 8
    assert suite.network_policy == "local_only"
    assert {item.id for item in dev_suite.items}.isdisjoint(item.id for item in suite.items)
    assert {item.prompt for item in dev_suite.items}.isdisjoint(item.prompt for item in suite.items)
    assert all(item.activation is None for item in suite.items)


def test_candidate_validation_differs_only_by_worktree_and_frozen_activation_map() -> None:
    root = Path(__file__).parents[1]
    baseline = load_eval_config(
        root / "configs" / "answer-only-tool-evidence-validation-baseline-v1.yml"
    )
    candidate = load_eval_config(
        root / "configs" / "answer-only-tool-evidence-validation-candidate-v1.yml"
    )
    baseline_suite = baseline.suites["answer-only-tool-evidence-validation-16-v1"]
    candidate_suite = candidate.suites["answer-only-tool-evidence-validation-16-v1"]

    assert baseline.harness.repo_path != candidate.harness.repo_path
    assert len(baseline_suite.items) == len(candidate_suite.items)
    for baseline_item, candidate_item in zip(
        baseline_suite.items, candidate_suite.items, strict=True
    ):
        assert baseline_item == candidate_item.model_copy(update={"activation": None})
        assert candidate_item.activation is not None
        assert candidate_item.activation.event == "answer_only_tool_evidence_projection"
        if candidate_item.bucket.startswith("positive_"):
            assert candidate_item.activation.expected is None
        else:
            assert candidate_item.activation.expected is False
