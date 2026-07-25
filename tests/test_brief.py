from __future__ import annotations

import json

from benchrun.brief import write_leaderboard_brief


def test_leaderboard_brief_renders_snapshot_and_preflight(tmp_path):
    source = tmp_path / "dashboard.json"
    out = tmp_path / "brief.md"
    source.write_text(
        json.dumps(
            {
                "with_harness": {
                    "average_score": 0.9,
                    "pass_rate": 1.0,
                    "passed": 2,
                    "cases": 2,
                    "model": "local",
                },
                "without_harness": {
                    "average_score": 0.4,
                    "pass_rate": 0.5,
                    "passed": 1,
                    "cases": 2,
                    "model": "local",
                },
                "leaderboard_snapshot": [
                    {
                        "benchmark": "AIME 2025",
                        "score": "10.0%",
                        "samples": "30 / 30",
                        "status": "ready",
                        "next_action": "Use the score.",
                    }
                ],
                "preflight": {
                    "ok": 3,
                    "warn": 1,
                    "blocked": 1,
                    "checks": [
                        {"name": "Docker", "status": "ok", "detail": "ok"},
                        {
                            "name": "GPQA access",
                            "status": "blocked",
                            "detail": "gated",
                            "next_action": "Request access.",
                        },
                        {
                            "name": "SWE full preds",
                            "status": "warn",
                            "detail": "missing",
                            "next_action": "Run full SWE.",
                        },
                    ],
                },
                "scorecard": [
                    {
                        "benchmark": "AIME-style math",
                        "with_harness_score": 0.9,
                        "without_harness_score": 0.1,
                        "delta": 0.8,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    write_leaderboard_brief(source, out)

    text = out.read_text(encoding="utf-8")
    assert "# Leaderboard Brief" in text
    assert "| AIME 2025 | 10.0% | 30 / 30 | ready | Use the score. |" in text
    assert "- Ready checks: `3`" in text
    assert "| GPQA access | blocked | Request access. |" in text
    assert "- Request access." in text
    assert "- Run full SWE." in text
