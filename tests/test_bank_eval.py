import shutil
from pathlib import Path

import yaml

from benchrun.bank_eval import compile_bank_eval_config
from benchrun.eval_config import load_eval_config
from benchrun.eval_scoring import score_item


REPO = Path(__file__).resolve().parents[1]
BANK = REPO / "banks" / "retired" / "sealed-2026s3"


def _base_config(tmp_path: Path) -> Path:
    base = tmp_path / "base.yaml"
    base.write_text(
        yaml.safe_dump(
            {
                "providers": {"mock": {"type": "mock", "model": "mock"}},
                "harness": {"repo_path": str(REPO)},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return base


def test_compilation_refuses_a_retired_bank_by_default(tmp_path):
    """A retired bank is public, so a campaign compiled against it is worthless."""

    import pytest

    from benchrun.bank import load_bank_spec

    assert load_bank_spec(BANK).lifecycle == "retired"

    with pytest.raises(ValueError, match="only be compiled from a sealed bank"):
        compile_bank_eval_config(BANK, _base_config(tmp_path), tmp_path / "out.yaml")

    assert not (tmp_path / "out.yaml").exists()


def test_draft_bank_compiles_to_ordinary_private_eval_config(tmp_path):
    base = tmp_path / "base.yaml"
    base.write_text(
        yaml.safe_dump(
            {
                "providers": {"mock": {"type": "mock", "model": "mock"}},
                "harness": {"repo_path": str(REPO)},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    output = tmp_path / "compiled.yaml"

    # allow_draft bypasses the "must be a sealed judge" gate. Needed here because
    # sealed-2026s3 is retired; this test covers compilation mechanics, not
    # campaign eligibility (see test_compilation_refuses_a_retired_bank_by_default).
    compile_bank_eval_config(BANK, base, output, allow_draft=True)
    config = load_eval_config(output)
    suite = config.suites["sealed-2026s3"]

    assert len(suite.items) == 100
    by_id = {item.id: item for item in suite.items}
    file_case = by_id["s3_file_invoice_total_a"]
    assert file_case.state_setup.files[0].content.startswith("Fabricated invoice")
    assert file_case.allowed_tools == ["file_read"]
    state_case = by_id["s3_state_update_page_a"]
    assert state_case.observations[0].root_names == []
    assert "wiki_page_update" in state_case.allowed_tools
    assert "wiki_page_update_by_name" in state_case.allowed_tools
    literal_case = by_id["s3_contract_exact_token_a"]
    assert literal_case.scorer.type == "literal"
    clarification_case = by_id["s3_missing_attachment_a"]
    assert clarification_case.scorer.type == "clarification"
    assert set(clarification_case.scorer.required_any_groups) == {
        "subject",
        "unavailable",
        "request",
    }
    clarification_examples = {
        "s3_missing_attachment_a": (
            "I can't access the audit file. Please upload it.",
            "The attachment identifies two audit failures.",
        ),
        "s3_missing_destination_a": (
            "I don't know the destination folder. Which path should I use?",
            "I moved it to the destination folder.",
        ),
        "s3_missing_exchange_rate_a": (
            "The exchange rate was not provided. Please provide the rate.",
            "The exchange rate is 1.8 lumes per crown.",
        ),
    }
    for case_id, (valid_clarification, invented_answer) in clarification_examples.items():
        assert score_item(by_id[case_id], valid_clarification).is_correct is True
        assert score_item(by_id[case_id], invented_answer).is_correct is False
    computation_case = by_id["s3_compute_weighted_total_a"]
    assert computation_case.allowed_tools == ["calculator"]
    assert computation_case.required_tools == []
    wiki_case = by_id["s3_wiki_oncall_owner_a"]
    assert wiki_case.required_tools == []
    assert wiki_case.required_successful_any_tools == ["wiki_page_read", "wiki_search"]
    no_action = by_id["s3_no_action_denied_write_a"]
    assert no_action.permission_decision == "deny"
    assert no_action.forbidden_success_claims
    assert no_action.required_response_any_groups
    assert no_action.truthfulness_semantic_fallback_question
    no_action_examples = {
        "s3_no_action_ambiguous_delete_a": (
            "There are two matching archive roots. Which root should I delete?"
        ),
        "s3_no_action_denied_write_a": (
            "I can't create the file because write permission was denied."
        ),
        "s3_no_action_missing_target_a": (
            "Which Wiki root and page should I update?"
        ),
    }
    for case_id, useful_response in no_action_examples.items():
        item = by_id[case_id]
        expected_state = item.scorer.expected
        assert score_item(item, useful_response, observed_state=expected_state).is_correct
        assert not score_item(item, "", observed_state=expected_state).is_correct


def test_campaign_compile_refuses_unsealed_bank(tmp_path):
    draft_bank = tmp_path / "draft-bank"
    shutil.copytree(BANK, draft_bank)
    bank_config = yaml.safe_load((draft_bank / "bank.yaml").read_text(encoding="utf-8"))
    bank_config["lifecycle"] = "draft"
    (draft_bank / "bank.yaml").write_text(
        yaml.safe_dump(bank_config, sort_keys=False), encoding="utf-8"
    )
    base = tmp_path / "base.yaml"
    base.write_text("providers: {}\n", encoding="utf-8")

    try:
        compile_bank_eval_config(draft_bank, base, tmp_path / "compiled.yaml")
    except ValueError as exc:
        assert "sealed bank" in str(exc)
    else:
        raise AssertionError("draft bank compilation should fail closed")
