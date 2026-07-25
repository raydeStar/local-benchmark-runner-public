from pathlib import Path

import pytest
import yaml

from benchrun.representative_portfolio import RepresentativePortfolio
from benchrun.representative_portfolio import load_representative_portfolio


PORTFOLIO = (
    Path(__file__).resolve().parents[1]
    / "experiments"
    / "task-portfolios"
    / "representative-task-pilot-v1.yaml"
)


def test_representative_portfolio_is_balanced_and_valid() -> None:
    portfolio = load_representative_portfolio(PORTFOLIO)

    assert len(portfolio.tasks) == 15
    assert len(portfolio.source_families) == 5
    assert all(source.content_copied is False for source in portfolio.source_families)
    assert all(task.execution_status == "design_only" for task in portfolio.tasks)


def test_representative_portfolio_rejects_source_imbalance() -> None:
    payload = yaml.safe_load(PORTFOLIO.read_text(encoding="utf-8"))
    payload["tasks"][0]["source_family"] = "bfcl-archetype"

    with pytest.raises(ValueError, match="exactly three"):
        RepresentativePortfolio.model_validate(payload)


def test_representative_portfolio_rejects_copied_content_claim() -> None:
    payload = yaml.safe_load(PORTFOLIO.read_text(encoding="utf-8"))
    payload["source_families"][0]["content_copied"] = True

    with pytest.raises(ValueError):
        RepresentativePortfolio.model_validate(payload)
