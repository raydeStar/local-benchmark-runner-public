from __future__ import annotations

import json
from pathlib import Path

import pytest

import benchrun.learning_capacity_suites as suites
from benchrun.learning_capacity_suites import (
    CANARY_MARKERS,
    CROSS_BENCHMARK_SUITE,
    DEVELOPMENT_SUITE,
    GOLD_EVIDENCE_SUITE,
    MUTATION_SUITE,
    TRAIN_SUITE,
    VALIDATION_SUITE,
    PriorExclusions,
    assert_canaries_absent,
    build_phase_a_manifests,
    load_prior_exclusions,
    validate_frozen_manifests,
    write_manifests,
)


class _Rows(list[dict[str, object]]):
    _fingerprint = "synthetic-fingerprint"


def _datasets() -> dict[str, _Rows]:
    mmlu = _Rows()
    for category in suites.SCIENCE_CATEGORIES:
        for index in range(160):
            mmlu.append(
                {
                    "question_id": f"{category}-{index}",
                    "question": f"{category} question {index}?",
                    "options": ["one", "two", "three", "four"],
                    "answer": "A",
                    "answer_index": 0,
                    "category": category,
                }
            )
    sciq_train = _Rows(
        {
            "question": f"training science question {index}?",
            "distractor1": "one",
            "distractor2": "two",
            "distractor3": "three",
            "correct_answer": "four",
            "support": f"support {index}",
        }
        for index in range(600)
    )
    sciq_validation = _Rows(
        {
            "question": f"gold science question {index}?",
            "distractor1": "one",
            "distractor2": "two",
            "distractor3": "three",
            "correct_answer": "four",
            "support": f"gold support {index}",
        }
        for index in range(40)
    )
    arc = _Rows(
        {
            "id": f"arc-{index}",
            "question": f"arc question {index}?",
            "choices": {"text": ["one", "two", "three", "four"]},
            "answerKey": "A",
        }
        for index in range(40)
    )
    openbook = _Rows(
        {
            "id": f"open-{index}",
            "question_stem": f"openbook question {index}?",
            "choices": {"text": ["one", "two", "three", "four"]},
            "answerKey": "A",
            "fact1": f"fact {index}",
        }
        for index in range(40)
    )
    return {
        "mmlu_pro": mmlu,
        "sciq_train": sciq_train,
        "sciq_validation": sciq_validation,
        "arc_challenge": arc,
        "openbookqa": openbook,
    }


def test_phase_a_builder_is_deterministic_balanced_and_answer_free() -> None:
    first = build_phase_a_manifests(_datasets(), PriorExclusions.empty())
    second = build_phase_a_manifests(_datasets(), PriorExclusions.empty())

    assert first == second
    assert first[TRAIN_SUITE]["item_count"] == 512
    assert first[DEVELOPMENT_SUITE]["category_counts"] == {
        "biology": 40,
        "chemistry": 40,
        "physics": 40,
    }
    assert first[MUTATION_SUITE]["category_counts"] == {
        "biology": 4,
        "chemistry": 4,
        "physics": 4,
    }
    assert first[GOLD_EVIDENCE_SUITE]["item_count"] == 30
    assert first[VALIDATION_SUITE]["item_count"] == 300
    assert first[CROSS_BENCHMARK_SUITE]["category_counts"] == {
        "arc_challenge": 30,
        "openbookqa": 30,
    }
    serialized = json.dumps(first, sort_keys=True)
    assert "correct_answer" not in serialized
    assert "answer_index" not in serialized
    assert '"expected"' not in serialized


def test_phase_a_builder_honors_source_and_question_exclusions() -> None:
    data = _datasets()
    excluded_question = data["sciq_train"][0]["question"]
    exclusions = PriorExclusions(
        source_ids={"mmlu_pro": {"biology-0"}, "openbookqa": {"open-0"}},
        question_hashes={suites.normalized_text_hash(str(excluded_question))},
        evidence=[],
    )

    manifests = build_phase_a_manifests(data, exclusions)
    serialized = json.dumps(manifests, sort_keys=True)

    assert '"biology-0"' not in serialized
    assert '"open-0"' not in serialized
    assert suites.normalized_text_hash(str(excluded_question)) not in serialized


def test_phase_a_builder_excludes_sciq_rows_without_human_support() -> None:
    data = _datasets()
    excluded_ids = set()
    for row in data["sciq_train"][:20]:
        row["support"] = ""
        excluded_ids.add("sciq-" + suites.normalized_text_hash(str(row["question"]))[:24])

    manifests = build_phase_a_manifests(data, PriorExclusions.empty())
    selected_ids = {item["source_id"] for item in manifests[TRAIN_SUITE]["items"]}

    assert selected_ids.isdisjoint(excluded_ids)


def test_phase_a_builder_deduplicates_questions_across_source_ids() -> None:
    data = _datasets()
    data["mmlu_pro"].append(
        {
            "question_id": "biology-duplicate",
            "question": "biology question 0?",
            "options": ["one", "two", "three", "four"],
            "answer": "A",
            "answer_index": 0,
            "category": "biology",
        }
    )

    manifests = build_phase_a_manifests(data, PriorExclusions.empty())
    mmlu_items = [
        *manifests[DEVELOPMENT_SUITE]["items"],
        *manifests[VALIDATION_SUITE]["items"],
    ]

    question_hashes = [item["question_sha256"] for item in mmlu_items]
    assert len(question_hashes) == len(set(question_hashes))


def test_frozen_manifest_validation_detects_drift(tmp_path: Path) -> None:
    manifests = build_phase_a_manifests(_datasets(), PriorExclusions.empty())
    write_manifests(manifests, tmp_path)

    validate_frozen_manifests(manifests, tmp_path)
    path = tmp_path / f"{DEVELOPMENT_SUITE}.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["item_count"] = 119
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="drifted"):
        validate_frozen_manifests(manifests, tmp_path)


def test_canary_guard_fails_closed() -> None:
    with pytest.raises(ValueError, match="Canary marker"):
        assert_canaries_absent({"prompt": CANARY_MARKERS[0]}, CANARY_MARKERS)


def test_tracked_exclusions_protect_prior_mmlu_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    suites_root = tmp_path / "experiments" / "suites"
    suites_root.mkdir(parents=True)
    (suites_root / "mmlu-prior.json").write_text(
        json.dumps(
            {
                "suite": "mmlu-prior",
                "items": [{"question_id": 123, "subject": "biology"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(suites, "CONSUMED_ARTIFACTS", ())

    exclusions = load_prior_exclusions(tmp_path, suites_root)

    assert exclusions.source_ids["mmlu_pro"] == {"123"}
