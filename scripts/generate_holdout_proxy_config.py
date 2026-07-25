from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


OUT = Path("configs/meaningful-proxy-holdout.yml")


def main() -> None:
    config = {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            "meaningful_proxy_holdout": {
                "title": "Held-out same-item proxy probes",
                "data_kind": "proxy",
                "items": [
                    *_math_items(),
                    *_science_items(),
                    *_code_items(),
                    *_tool_items(),
                    *_instruction_items(),
                ],
            }
        },
    }
    OUT.write_text(yaml.safe_dump(config, sort_keys=False, width=120), encoding="utf-8")


def _math_items() -> list[dict[str, Any]]:
    return [
        _numeric(
            "holdout_math_committee",
            "AIME-style combinatorics holdout",
            "How many 5-person committees can be chosen from 12 people? Reply with only the integer.",
            792,
            suite="aime_style_math",
        ),
        _numeric(
            "holdout_math_linear_equation",
            "AIME-style algebra holdout",
            "Solve for x: 3x + 7 = 46. Reply with only the value of x.",
            13,
            suite="aime_style_math",
        ),
        _numeric(
            "holdout_math_probability",
            "AIME-style probability holdout",
            "A fair six-sided die is rolled twice. How many ordered outcomes have a sum of 9? Reply with only the integer.",
            4,
            suite="aime_style_math",
        ),
    ]


def _science_items() -> list[dict[str, Any]]:
    specs = [
        (
            "holdout_science_le_chatelier",
            "Increasing pressure on a gas-phase equilibrium tends to favor:",
            "B",
            {
                "A": "the side with more gas molecules",
                "B": "the side with fewer gas molecules",
                "C": "only the reactants in every reaction",
                "D": "only a faster catalyst",
            },
        ),
        (
            "holdout_science_mrna_codons",
            "During translation, mRNA codons are read as:",
            "C",
            {
                "A": "single bases with no reading frame",
                "B": "pairs of amino acids",
                "C": "three-nucleotide units that specify amino acids or stops",
                "D": "protein folds directly",
            },
        ),
        (
            "holdout_science_type_i_error",
            "A type I error is:",
            "A",
            {
                "A": "rejecting a true null hypothesis",
                "B": "failing to detect a real effect",
                "C": "increasing sample size",
                "D": "choosing a random control",
            },
        ),
    ]
    return [
        _multiple_choice(
            key,
            "GPQA-style held-out science",
            f"Choose the best answer. {prompt} "
            + " ".join(f"{letter}) {text}" for letter, text in choices.items())
            + " Reply with only A, B, C, or D.",
            expected,
            choices,
            suite="gpqa_style_science",
        )
        for key, prompt, expected, choices in specs
    ]


def _code_items() -> list[dict[str, Any]]:
    specs = [
        (
            "holdout_code_index_bound",
            "A loop should access items[i] safely, but it continues while i <= len(items). What condition should replace i <= len(items)? Reply with only the condition.",
            "i < len(items)",
            "def safe_count(items):\n    i = 0\n    total = 0\n    while {{answer}}:\n        total += items[i]\n        i += 1\n    return total",
            "assert safe_count([1, 2, 3]) == 6\nassert safe_count([]) == 0",
        ),
        (
            "holdout_code_copy_list",
            "A function should return a shallow copy of items, but it returns items. What expression should replace items? Reply with only the expression.",
            "items.copy()",
            "def copied(items):\n    return {{answer}}",
            "xs = [1, 2]\nout = copied(xs)\nassert out == xs\nassert out is not xs",
        ),
        (
            "holdout_code_default_list",
            "A function uses cache=[] as a default argument but should create a fresh list when cache is missing. What expression should replace cache=[] in the signature? Reply with only the replacement expression.",
            "cache=None",
            "def make(value, {{answer}}):\n    if cache is None:\n        cache = []\n    cache.append(value)\n    return cache",
            "assert make(1) == [1]\nassert make(2) == [2]",
        ),
    ]
    return [
        {
            "id": key,
            "suite_id": "swe_style_code_repair",
            "bucket": "swe_style_code_repair",
            "data_kind": "proxy",
            "title": "SWE-style held-out repair",
            "prompt": prompt,
            "expected_answer": expected,
            "scorer": {
                "type": "python_tests",
                "code_template": template,
                "tests": tests,
                "max_chars": 200,
            },
        }
        for key, prompt, expected, template, tests in specs
    ]


def _tool_items() -> list[dict[str, Any]]:
    specs = [
        (
            "holdout_tool_calendar_duration",
            'User asks, "Schedule focus time next Friday for 45 minutes." Available tools are calendar_create, email_search, calculator, web_search.',
            {"tool": "calendar_create", "args": {"date": "next Friday", "duration_minutes": 45, "title": "focus time"}},
        ),
        (
            "holdout_tool_file_recent",
            'User asks, "Find recently modified Python files mentioning cache." Available tools are file_search, web_search, calendar_search, calculator.',
            {"tool": "file_search", "args": {"query": "cache", "file_type": "python", "sort": "modified_desc"}},
        ),
        (
            "holdout_tool_math_compound",
            'User asks, "What is 15 percent of the sum of 80 and 40?" Available tools are calculator, web_search, email_search, time_now.',
            {"tool": "calculator", "args": {"expression": "0.15 * (80 + 40)"}},
        ),
    ]
    return [
        {
            "id": key,
            "suite_id": "tau_style_tool_routing",
            "bucket": "tau_style_tool_routing",
            "data_kind": "proxy",
            "title": "TAU-style held-out tool routing",
            "prompt": f'Choose the best tool and return only JSON: {prompt} Schema: {{"tool":"tool_name","args":{{"key":"value"}}}}',
            "scorer": {"type": "json_equals", "expected": expected, "max_chars": 240},
        }
        for key, prompt, expected in specs
    ]


def _instruction_items() -> list[dict[str, Any]]:
    return [
        {
            "id": "holdout_instruction_sorted_words",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "Strict held-out instruction",
            "prompt": "Return these words alphabetically, comma-separated and lowercase: BANANA APPLE CHERRY.",
            "scorer": {"type": "exact", "expected": "apple,banana,cherry", "case_sensitive": True, "max_chars": 80},
        },
        {
            "id": "holdout_instruction_json_nested",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "JSON held-out instruction",
            "prompt": "Return only valid JSON with fields status and details. status should be queued, and details should contain priority 3.",
            "scorer": {
                "type": "json_equals",
                "expected": {"status": "queued", "details": {"priority": 3}},
                "max_chars": 180,
            },
        },
        {
            "id": "holdout_instruction_contains_escalate",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "Constrained held-out instruction",
            "prompt": "In one sentence, say escalation is needed. Use the word escalate and do not use the word urgent.",
            "scorer": {
                "type": "contains",
                "contains": ["escalate"],
                "excludes": ["urgent"],
                "case_sensitive": False,
                "max_chars": 180,
            },
        },
    ]


if __name__ == "__main__":
    main()
