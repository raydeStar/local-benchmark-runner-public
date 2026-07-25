from __future__ import annotations

from pathlib import Path
from collections import Counter

from benchrun.config import BenchConfig
from benchrun.eval_config import load_eval_config


def test_target_config_supports_explicit_cases():
    config = BenchConfig.model_validate(
        {
            "targets": {
                "pack": {
                    "adapter": "sir-thaddeus",
                    "repo_path": "C:/repo",
                    "cases": [
                        {"suite": "smoke", "test": "smoke_casual_no_tools", "bucket": "no-tools"}
                    ],
                }
            }
        }
    )

    target = config.targets["pack"]
    assert target.cases[0].suite == "smoke"
    assert target.cases[0].test == "smoke_casual_no_tools"
    assert target.cases[0].bucket == "no-tools"


def test_reference_config_carries_leaderboard_metadata():
    config = BenchConfig.model_validate(
        {
            "reference_benchmarks": {
                "aime25": {
                    "command": ["lm-eval"],
                    "benchmark_family": "AIME 2025",
                    "official_task": "aime25",
                    "dataset": "math-ai/aime25",
                    "expected_samples": 30,
                    "score_kind": "exact_match",
                    "leaderboard_comparable": True,
                    "methodology": "full exact-match run",
                }
            }
        }
    )

    reference = config.reference_benchmarks["aime25"]
    assert reference.benchmark_family == "AIME 2025"
    assert reference.expected_samples == 30
    assert reference.leaderboard_comparable is True


def test_leaderboard_config_exposes_full_swebench_lanes():
    config = BenchConfig.model_validate(
        __import__("yaml").safe_load(Path("bench-leaderboard.yml").read_text(encoding="utf-8"))
    )

    generation = config.reference_benchmarks["swebench-verified-gemma4-full"]
    evaluation = config.reference_benchmarks["swebench-verified-gemma4-full-official-eval"]

    assert generation.expected_samples == 500
    assert generation.output_path == Path("reports/swebench/gemma4-verified-full")
    assert generation.clean_output_path is False
    assert "--slice" not in generation.command
    assert "--redo-existing" not in generation.command
    assert evaluation.expected_samples == 500
    assert evaluation.clean_output_path is True
    assert "reports/swebench/gemma4-verified-full/preds.json" in evaluation.command[-1]
    assert "--instance_ids" not in evaluation.command[-1]


def test_lfm_leaderboard_config_exposes_real_full_lanes():
    config = BenchConfig.model_validate(
        __import__("yaml").safe_load(Path("bench-lfm-leaderboard.yml").read_text(encoding="utf-8"))
    )

    mmlu = config.reference_benchmarks["mmlu-lfm-hf-full"]
    assert mmlu.benchmark_family == "MMLU"
    assert mmlu.official_task == "mmlu"
    assert mmlu.expected_samples == 14042
    assert mmlu.leaderboard_comparable is True
    mmlu_pro = config.reference_benchmarks["mmlu-pro-lfm-hf-full"]
    assert mmlu_pro.benchmark_family == "MMLU-Pro"
    assert mmlu_pro.official_task == "mmlu_pro"
    assert mmlu_pro.expected_samples == 12032
    assert mmlu_pro.leaderboard_comparable is True
    mmlu_pro_sample = config.reference_benchmarks["mmlu-pro-lfm-hf-sample-140"]
    assert mmlu_pro_sample.benchmark_family == "MMLU-Pro"
    assert mmlu_pro_sample.expected_samples == 12032
    assert mmlu_pro_sample.leaderboard_comparable is False
    assert "--limit 10" in mmlu_pro_sample.command[-1]
    assert "--batch_size 16" in mmlu_pro_sample.command[-1]
    mmlu_pro_pilot = config.reference_benchmarks["mmlu-pro-lfm-lmstudio-pilot-10"]
    assert mmlu_pro_pilot.benchmark_family == "MMLU-Pro"
    assert mmlu_pro_pilot.expected_samples == 12032
    assert mmlu_pro_pilot.leaderboard_comparable is False
    mmlu_pro_harness_smoke = config.harness_benchmarks["mmlu-pro-lfm-sir-smoke-20"]
    assert mmlu_pro_harness_smoke.benchmark_family == "MMLU-Pro"
    assert mmlu_pro_harness_smoke.limit == 20
    assert mmlu_pro_harness_smoke.expected_samples == 12032
    ifeval = config.reference_benchmarks["ifeval-lfm-unsloth-full"]
    assert ifeval.benchmark_family == "IFEval"
    assert ifeval.expected_samples == 541
    assert ifeval.leaderboard_comparable is True
    ifeval_lmstudio = config.reference_benchmarks["ifeval-lfm-lmstudio-full"]
    assert ifeval_lmstudio.benchmark_family == "IFEval"
    assert ifeval_lmstudio.model_endpoint == "http://127.0.0.1:1234/v1"
    assert config.reference_benchmarks["aime25-lfm-unsloth-full"].expected_samples == 30
    assert config.reference_benchmarks["gpqa-diamond-lfm-unsloth-full"].expected_samples == 198
    generation = config.reference_benchmarks["swebench-verified-lfm-full"]
    evaluation = config.reference_benchmarks["swebench-verified-lfm-full-official-eval"]

    assert generation.expected_samples == 500
    assert generation.output_path == Path("reports/swebench/lfm-verified-full")
    assert generation.clean_output_path is False
    assert "--slice" not in generation.command
    assert evaluation.expected_samples == 500
    assert evaluation.clean_output_path is True
    assert "reports/swebench/lfm-verified-full/preds.json" in evaluation.command[-1]
    assert "--instance_ids" not in evaluation.command[-1]


def test_meaningful_proxy_suite_has_balanced_challenge_coverage():
    config = load_eval_config(Path("configs/meaningful-proxy.yml"))
    suite = config.suites["meaningful_proxy"]
    suite_counts = Counter(item.suite_id for item in suite.items)
    scorer_counts = Counter(item.scorer.type for item in suite.items)

    assert len(suite.items) >= 20
    assert len({item.id for item in suite.items}) == len(suite.items)
    assert suite_counts == {
        "aime_style_math": 4,
        "frontiermath_style_recurrence": 4,
        "gpqa_style_science": 4,
        "swe_style_code_repair": 4,
        "tau_style_tool_routing": 4,
        "instruction_contract": 4,
    }
    assert scorer_counts["numeric"] >= 8
    assert scorer_counts["json_equals"] >= 5
    assert scorer_counts["python_tests"] >= 4
    assert scorer_counts["multiple_choice"] >= 1
    assert all(item.data_kind == "proxy" for item in suite.items)
