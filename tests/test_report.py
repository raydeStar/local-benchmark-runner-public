from __future__ import annotations

from benchrun.models import CaseDelta, CaseResult, ComparisonReport
from benchrun.report import render_markdown


def test_markdown_report_has_stable_sections():
    before_case = CaseResult(suite="smoke", test_id="case", passed=True, overall_score=0.9)
    after_case = CaseResult(
        suite="smoke",
        test_id="case",
        passed=True,
        overall_score=0.8,
        problems=["Too long."],
    )
    report = ComparisonReport(
        before_label="before",
        after_label="after",
        before_run_path="runs/before",
        after_run_path="runs/after",
        total_before=1,
        total_after=1,
        pass_rate_before=1,
        pass_rate_after=1,
        pass_rate_delta=0,
        average_score_before=0.9,
        average_score_after=0.8,
        average_score_delta=-0.1,
        regressions=[
            CaseDelta(
                key="smoke/case",
                before=before_case,
                after=after_case,
                score_delta=-0.1,
                status="regression",
            )
        ],
        slowest_cases=[after_case],
    )

    markdown = render_markdown(report)

    assert "# Benchmark Comparison" in markdown
    assert "## New Failures" in markdown
    assert "## Regressions" in markdown
    assert "`smoke/case`" in markdown
    assert "Too long." in markdown
    assert "## Slowest Cases" in markdown
