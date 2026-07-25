from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "build_mmlu_mini_eval.py"
SPEC = importlib.util.spec_from_file_location("build_mmlu_mini_eval", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_select_stratified_samples_takes_equal_count_per_subject(monkeypatch, tmp_path):
    samples = [
        {"doc_id": index, "doc": {"category": subject}}
        for subject in ("biology", "business", "law")
        for index in range(5)
    ]
    monkeypatch.setattr(MODULE, "load_reference_samples", lambda _: samples)

    selected = MODULE.select_stratified_samples(tmp_path, per_subject=2)

    assert len(selected) == 6
    assert [sample["doc"]["category"] for sample in selected] == [
        "biology",
        "biology",
        "business",
        "business",
        "law",
        "law",
    ]


def test_select_stratified_samples_supports_unseen_holdout_offset(monkeypatch, tmp_path):
    samples = [
        {"doc_id": index, "doc": {"category": subject}}
        for subject in ("biology", "business")
        for index in range(6)
    ]
    monkeypatch.setattr(MODULE, "load_reference_samples", lambda _: samples)

    selected = MODULE.select_stratified_samples(
        tmp_path,
        per_subject=2,
        offset_per_subject=3,
    )

    assert [(sample["doc"]["category"], sample["doc_id"]) for sample in selected] == [
        ("biology", 3),
        ("biology", 4),
        ("business", 3),
        ("business", 4),
    ]


def test_select_unseen_dataset_samples_excludes_logged_questions_and_keeps_answers_out_of_prompt():
    reference_samples = []
    dataset_rows = []
    for subject in ("biology", "business"):
        reference_samples.append(
            {
                "doc_id": 1,
                "doc": {
                    "question_id": f"{subject}-logged",
                    "category": subject,
                },
                "arguments": {
                    "gen_args_0": {
                        "arg_0": (
                            f"Official few-shot prefix for {subject}.\n\n"
                            "Question:\nLogged question\nOptions:\nA. old\nB. old\n"
                            "Answer: Let's think step by step."
                        )
                    }
                },
            }
        )
        dataset_rows.extend(
            [
                {
                    "question_id": f"{subject}-logged",
                    "category": subject,
                    "question": "Must be excluded",
                    "options": ["old", "old"],
                    "answer": "A",
                },
                {
                    "question_id": f"{subject}-fresh-1",
                    "category": subject,
                    "question": "Fresh one?",
                    "options": ["alpha", "beta"],
                    "answer": "B",
                },
                {
                    "question_id": f"{subject}-fresh-2",
                    "category": subject,
                    "question": "Fresh two?",
                    "options": ["gamma", "delta"],
                    "answer": "A",
                },
            ]
        )

    selected = MODULE.select_unseen_dataset_samples(
        reference_samples,
        dataset_rows,
        per_subject=1,
        offset_per_subject=1,
    )

    assert [sample["doc"]["question_id"] for sample in selected] == [
        "biology-fresh-2",
        "business-fresh-2",
    ]
    for sample in selected:
        prompt = sample["arguments"]["gen_args_0"]["arg_0"]
        assert "Official few-shot prefix" in prompt
        assert "Fresh two?" in prompt
        assert "Must be excluded" not in prompt
        assert "The answer is A" not in prompt


def test_build_config_uses_same_prompt_and_deterministic_choice_scorer(tmp_path):
    sample = {
        "doc_id": 7,
        "doc": {
            "category": "biology",
            "question": "Which option is correct?",
            "options": ["alpha", "beta", "gamma"],
            "answer": "B",
        },
        "target": "B",
    }

    config = MODULE.build_config(
        [sample],
        repo_path=tmp_path,
        base_url="http://localhost:1234/v1",
        model="local-model",
        max_tokens=512,
        context_tokens=8192,
        quantization="Q4_K_M",
        harness_env={"ST_SELF_CONSISTENCY": "3"},
    )

    item = config["suites"]["mmlu-pro-mini-stratified"]["items"][0]
    assert item["expected_answer"] == "B"
    assert item["scorer"]["expected"] == "B"
    assert item["scorer"]["choices"] == {"A": "alpha", "B": "beta", "C": "gamma"}
    assert "max_chars" not in item["scorer"]
    assert "Final answer: <answer>" in item["prompt"]
    assert config["providers"]["lfm-local"]["max_tokens"] == 512
    assert config["providers"]["lfm-local"]["quantization"] == "Q4_K_M"
    assert config["harness"]["env"] == {"ST_SELF_CONSISTENCY": "3"}


def test_named_suites_are_disjoint_and_balanced_after_consumed_prefix():
    subjects = [f"subject-{index:02d}" for index in range(14)]
    reference_samples = []
    dataset_rows = []
    for subject in subjects:
        reference_samples.append(
            {
                "doc_id": f"{subject}-logged",
                "doc": {"question_id": f"{subject}-logged", "category": subject},
                "arguments": {
                    "gen_args_0": {
                        "arg_0": (
                            f"Few shot {subject}.\n\nQuestion:\nLogged\nOptions:\nA. old\nB. old\n"
                            "Answer: Let's think step by step."
                        )
                    }
                },
            }
        )
        for index in range(60):
            dataset_rows.append(
                {
                    "question_id": f"{subject}-{index:02d}",
                    "category": subject,
                    "question": f"Question {index}?",
                    "options": ["alpha", "beta"],
                    "answer": "A",
                }
            )

    suites = {
        name: MODULE.select_named_unseen_suite(
            reference_samples,
            dataset_rows,
            suite_profile=name,
        )
        for name in MODULE.SUITE_PROFILES
    }

    assert len(suites["mmlu-dev-20-v1"]) == 20
    assert len(suites["mmlu-validation-56-v1"]) == 56
    assert len(suites["mmlu-confirm-140-v1"]) == 140
    ids = [
        {sample["doc"]["question_id"] for sample in samples}
        for samples in suites.values()
    ]
    assert ids[0].isdisjoint(ids[1])
    assert ids[0].isdisjoint(ids[2])
    assert ids[1].isdisjoint(ids[2])
    assert all(int(question_id.rsplit("-", 1)[1]) >= 40 for item_ids in ids for question_id in item_ids)


def test_suite_manifest_contains_public_fingerprints_but_no_answers():
    samples = [
        {
            "doc_id": "q-1",
            "doc": {
                "question_id": "q-1",
                "category": "biology",
                "question": "Question?",
                "options": ["alpha", "beta"],
                "answer": "B",
            },
            "arguments": {"gen_args_0": {"arg_0": "Question?\nA. alpha\nB. beta"}},
        }
    ]

    manifest = MODULE.build_suite_manifest(samples, "mmlu-dev-20-v1")

    assert manifest["contains_expected_answers"] is False
    assert manifest["item_count"] == 1
    assert set(manifest["items"][0]) == {"question_id", "subject", "prompt_sha256"}
