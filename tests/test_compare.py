from __future__ import annotations

from datetime import datetime, timezone

from benchrun.compare import compare_runs
from benchrun.models import CaseResult, RunRecord, write_json


def _run(path, label, cases):
    record = RunRecord(
        label=label,
        target="sir-thaddeus",
        adapter="sir-thaddeus",
        command=["cmd"],
        exit_code=0,
        started_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        cases=cases,
    )
    write_json(path / "run.json", record)


def _case(suite, test_id, passed, score, hard_gates=None, latency_ms=None):
    return CaseResult(
        suite=suite,
        test_id=test_id,
        passed=passed,
        overall_score=score,
        hard_gates=hard_gates or [],
        latency_ms=latency_ms,
    )


def test_compare_classifies_core_deltas(tmp_path):
    before = tmp_path / "before"
    after = tmp_path / "after"
    before.mkdir()
    after.mkdir()
    _run(
        before,
        "before",
        [
            _case("smoke", "stable", True, 0.9),
            _case("smoke", "regressed", True, 0.9),
            _case("smoke", "failed", False, 0.7),
            _case("smoke", "removed", True, 1.0),
            _case("smoke", "new_failure", True, 0.95),
            _case("smoke", "hard_gate", True, 0.9),
        ],
    )
    _run(
        after,
        "after",
        [
            _case("smoke", "stable", True, 0.9),
            _case("smoke", "regressed", True, 0.8),
            _case("smoke", "failed", True, 0.88),
            _case("smoke", "added", True, 0.91),
            _case("smoke", "new_failure", False, 0.6),
            _case("smoke", "hard_gate", True, 0.9, ["fabricated citation"]),
        ],
    )

    report = compare_runs(before, after)

    assert [item.key for item in report.regressions] == ["smoke/regressed"]
    assert [item.key for item in report.resolved_failures] == ["smoke/failed"]
    assert [item.key for item in report.added] == ["smoke/added"]
    assert [item.key for item in report.removed] == ["smoke/removed"]
    assert [item.key for item in report.new_failures] == ["smoke/new_failure"]
    assert [item.key for item in report.hard_gate_changes] == ["smoke/hard_gate"]
    assert report.has_regressions() is True
