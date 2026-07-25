from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).parents[1]
VERDICT = ROOT / "experiments" / "redirect" / "REDIRECT_CAMPAIGN_VERDICT_V1.md"


def test_redirect_verdict_records_controls_oracles_and_no_product_candidate() -> None:
    text = VERDICT.read_text(encoding="utf-8")

    assert "Raw minimal | 9/32" in text
    assert "Unchanged harness | 9/32" in text
    assert "13/32, +4 vs raw and harness" in text
    assert "11/32, +2 vs raw and harness" in text
    assert "No Sir Thaddeus branch was created" in text
    assert "No MMLU or model-capacity improvement" in text
