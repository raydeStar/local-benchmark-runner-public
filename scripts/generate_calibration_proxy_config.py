from __future__ import annotations

from math import comb
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


OUT = Path("configs/meaningful-proxy-calibration.yml")


def main() -> None:
    config = {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            "meaningful_proxy_calibration": {
                "title": "Calibration proxy probes",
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
    items: list[dict[str, Any]] = []
    for index, (chosen, total) in enumerate([(4, 11), (6, 13), (3, 10), (5, 14)], start=1):
        items.append(
            _numeric(
                f"cal_math_committee_{index:02d}",
                "AIME-style combinatorics calibration",
                f"How many {chosen}-person committees can be chosen from {total} people? Reply with only the integer.",
                comb(total, chosen),
                suite="aime_style_math",
            )
        )

    for index, (coef, offset, result) in enumerate([(5, 9, 49), (7, -4, 45), (4, 11, 59), (9, -6, 75)], start=1):
        op = "+" if offset >= 0 else "-"
        items.append(
            _numeric(
                f"cal_math_linear_{index:02d}",
                "AIME-style algebra calibration",
                f"Solve for x: {coef}x {op} {abs(offset)} = {result}. Reply with only the value of x.",
                (result - offset) // coef,
                suite="aime_style_math",
            )
        )

    for index, (sides, total) in enumerate([(6, 8), (8, 9), (10, 12), (12, 14)], start=1):
        expected = sum(1 for first in range(1, sides + 1) if 1 <= total - first <= sides)
        items.append(
            _numeric(
                f"cal_math_dice_{index:02d}",
                "AIME-style probability calibration",
                f"A fair {sides}-sided die is rolled twice. How many ordered outcomes have a sum of {total}? Reply with only the integer.",
                expected,
                suite="aime_style_math",
            )
        )

    for index, (width, height) in enumerate([(5, 4), (10, 3), (6, 6), (8, 7)], start=1):
        expected = width * (width + 1) * height * (height + 1) // 4
        items.append(
            _numeric(
                f"cal_math_rectangles_{index:02d}",
                "AIME-style counting calibration",
                f"How many axis-aligned rectangles are in a {width} by {height} grid of unit squares? Reply with only the integer.",
                expected,
                suite="aime_style_math",
            )
        )
    return items


def _science_items() -> list[dict[str, Any]]:
    specs = [
        (
            "cal_science_le_chatelier_pressure",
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
            "cal_science_type_two_error",
            "A type II error is:",
            "C",
            {
                "A": "rejecting a true null hypothesis",
                "B": "choosing a random control",
                "C": "failing to reject a false null hypothesis",
                "D": "increasing sample size",
            },
        ),
        (
            "cal_science_mitosis",
            "During mitosis, sister chromatids are separated mainly in:",
            "D",
            {
                "A": "interphase",
                "B": "prophase only",
                "C": "telophase before alignment",
                "D": "anaphase",
            },
        ),
        (
            "cal_science_entropy",
            "For an isolated system, the second law of thermodynamics says entropy tends to:",
            "A",
            {
                "A": "increase or remain constant",
                "B": "always decrease",
                "C": "become negative mass",
                "D": "remove energy conservation",
            },
        ),
        (
            "cal_science_michaelis",
            "In Michaelis-Menten kinetics, Km is commonly interpreted as:",
            "B",
            {
                "A": "the maximum velocity itself",
                "B": "the substrate concentration at half Vmax",
                "C": "the product concentration at equilibrium",
                "D": "the enzyme molecular weight",
            },
        ),
        (
            "cal_science_punnett",
            "In a monohybrid Aa x Aa cross with complete dominance, the expected phenotype ratio is:",
            "A",
            {
                "A": "3 dominant to 1 recessive",
                "B": "1 dominant to 3 recessive",
                "C": "all recessive",
                "D": "2 dominant to 2 recessive always",
            },
        ),
        (
            "cal_science_photosynthesis",
            "The light reactions of photosynthesis directly produce:",
            "C",
            {
                "A": "only glucose",
                "B": "DNA polymerase",
                "C": "ATP and NADPH",
                "D": "lactic acid",
            },
        ),
        (
            "cal_science_homeostasis",
            "Negative feedback in physiology usually:",
            "D",
            {
                "A": "amplifies a disturbance without limit",
                "B": "prevents any sensor from working",
                "C": "requires no response pathway",
                "D": "counteracts deviation from a set point",
            },
        ),
        (
            "cal_science_elisa",
            "An ELISA assay is commonly used to detect:",
            "B",
            {
                "A": "planetary motion",
                "B": "specific proteins or antibodies",
                "C": "only DNA sequence length",
                "D": "electrical resistance of metals",
            },
        ),
        (
            "cal_science_nmr",
            "In proton NMR, splitting patterns mainly reflect:",
            "C",
            {
                "A": "atomic number only",
                "B": "sample color",
                "C": "neighboring nonequivalent hydrogens",
                "D": "the speed of light in vacuum",
            },
        ),
        (
            "cal_science_cell_membrane",
            "A phospholipid bilayer forms because phospholipids are:",
            "A",
            {
                "A": "amphipathic, with hydrophilic heads and hydrophobic tails",
                "B": "only hydrophilic",
                "C": "only hydrophobic",
                "D": "made only of nucleotides",
            },
        ),
        (
            "cal_science_p_value",
            "A p-value is best described as:",
            "D",
            {
                "A": "the probability the null is true",
                "B": "the effect size",
                "C": "the sample mean",
                "D": "the probability of data at least as extreme assuming the null model",
            },
        ),
    ]
    return [
        _multiple_choice(
            key,
            "GPQA-style science calibration",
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
            "cal_code_index_bound",
            "A loop should access rows[i] safely, but it continues while i <= len(rows). What condition should replace i <= len(rows)? Reply with only the condition.",
            "i < len(rows)",
            "def total(rows):\n    i = 0\n    result = 0\n    while {{answer}}:\n        result += rows[i]\n        i += 1\n    return result",
            "assert total([2, 4]) == 6\nassert total([]) == 0",
        ),
        (
            "cal_code_copy",
            "A function should return a shallow copy of values, but it returns values. What expression should replace values? Reply with only the expression.",
            "values.copy()",
            "def copied(values):\n    return {{answer}}",
            "xs=[1,2]\nout=copied(xs)\nassert out == xs\nassert out is not xs",
        ),
        (
            "cal_code_default",
            "A function uses items=[] as a default argument but should create a fresh list when items is missing. What expression should replace items=[] in the signature? Reply with only the replacement expression.",
            "items=None",
            "def add(value, {{answer}}):\n    if items is None:\n        items = []\n    items.append(value)\n    return items",
            "assert add(1) == [1]\nassert add(2) == [2]",
        ),
        (
            "cal_code_clamp_high",
            "A clamp should never return greater than 100, but it returns score. What expression should replace score? Reply with only the expression.",
            "min(100, score)",
            "def clamp(score):\n    return {{answer}}",
            "assert clamp(120) == 100\nassert clamp(42) == 42",
        ),
        (
            "cal_code_suffix",
            "A function should check whether path ends with suffix, but it uses suffix in path. What expression should replace suffix in path? Reply with only the expression.",
            "path.endswith(suffix)",
            "def has_suffix(path, suffix):\n    return {{answer}}",
            "assert has_suffix('a.txt', '.txt')\nassert not has_suffix('txt.a', '.txt')",
        ),
        (
            "cal_code_truthy",
            "A function checks len(items) > 0 to see whether items has any entries. What concise condition should replace len(items) > 0? Reply with only the condition.",
            "bool(items)",
            "def has_any(items):\n    return {{answer}}",
            "assert has_any([1])\nassert not has_any([])",
        ),
        (
            "cal_code_floor_div",
            "A function should return an integer page count, but it uses total / page_size. What expression should replace total / page_size? Reply with only the expression.",
            "(total + page_size - 1) // page_size",
            "def pages(total, page_size):\n    return {{answer}}",
            "assert pages(10, 5) == 2\nassert pages(11, 5) == 3",
        ),
        (
            "cal_code_join",
            "A function should join words with commas, but it returns words. What expression should replace words? Reply with only the expression.",
            "\",\".join(words)",
            "def csv(words):\n    return {{answer}}",
            "assert csv(['a','b']) == 'a,b'",
        ),
    ]
    return [
        {
            "id": key,
            "suite_id": "swe_style_code_repair",
            "bucket": "swe_style_code_repair",
            "data_kind": "proxy",
            "title": "SWE-style calibration repair",
            "prompt": prompt,
            "expected_answer": expected,
            "scorer": {
                "type": "python_tests",
                "code_template": template,
                "tests": tests,
                "max_chars": 220,
            },
        }
        for key, prompt, expected, template, tests in specs
    ]


def _tool_items() -> list[dict[str, Any]]:
    specs = [
        (
            "cal_tool_calendar",
            'User asks, "Schedule design review next Tuesday for 30 minutes." Available tools are calendar_create, email_search, calculator, web_search.',
            {"tool": "calendar_create", "args": {"date": "next Tuesday", "duration_minutes": 30, "title": "design review"}},
        ),
        (
            "cal_tool_file",
            'User asks, "Find recently modified TypeScript files mentioning payments." Available tools are file_search, web_search, calendar_search, calculator.',
            {"tool": "file_search", "args": {"query": "payments", "file_type": "typescript", "sort": "modified_desc"}},
        ),
        (
            "cal_tool_math",
            'User asks, "What is 22 percent of the sum of 150 and 50?" Available tools are calculator, web_search, email_search, time_now.',
            {"tool": "calculator", "args": {"expression": "0.22 * (150 + 50)"}},
        ),
        (
            "cal_tool_email_range",
            'User asks, "Find emails from Morgan about deployment from last week." Available tools are calendar_search, email_search, calculator, time_now.',
            {"tool": "email_search", "args": {"from": "Morgan", "query": "deployment", "date_range": "last week"}},
        ),
        (
            "cal_tool_calendar_search_range",
            'User asks, "What meetings do I have next Monday?" Available tools are calendar_search, email_search, calculator, web_search.',
            {"tool": "calendar_search", "args": {"date": "next Monday"}},
        ),
        (
            "cal_tool_unit_temp",
            'User asks, "Convert 32 fahrenheit to celsius." Available tools are unit_convert, calculator, web_search, email_search.',
            {"tool": "unit_convert", "args": {"value": 32, "from": "fahrenheit", "to": "celsius"}},
        ),
        (
            "cal_tool_database_number",
            'User asks, "Query invoices where amount is 100." Available tools are database_query, web_search, calendar_search, calculator.',
            {"tool": "database_query", "args": {"table": "invoices", "filter": "amount = 100"}},
        ),
        (
            "cal_tool_translate_phrase",
            'User asks, "Translate good morning to German." Available tools are translate_text, web_search, calculator, email_search.',
            {"tool": "translate_text", "args": {"text": "good morning", "target_language": "German"}},
        ),
    ]
    return [
        {
            "id": key,
            "suite_id": "tau_style_tool_routing",
            "bucket": "tau_style_tool_routing",
            "data_kind": "proxy",
            "title": "TAU-style calibration tool routing",
            "prompt": f'Choose the best tool and return only JSON: {prompt} Schema: {{"tool":"tool_name","args":{{"key":"value"}}}}',
            "scorer": {"type": "json_equals", "expected": expected, "max_chars": 260},
        }
        for key, prompt, expected in specs
    ]


def _instruction_items() -> list[dict[str, Any]]:
    exact_specs = [
        ("cal_instruction_sort", "Return these words alphabetically, comma-separated and lowercase: ZEBRA ALPHA MANGO.", "alpha,mango,zebra"),
        ("cal_instruction_repeat", "Return the word ready exactly three times, separated by spaces. Reply with only the words.", "ready ready ready"),
        ("cal_instruction_initials", "Return the initials for Katherine Johnson as two uppercase letters only.", "KJ"),
        ("cal_instruction_no_punct", "Return the phrase ship it with no punctuation.", "ship it"),
    ]
    items = [
        {
            "id": key,
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "Instruction calibration exact",
            "prompt": prompt,
            "scorer": {"type": "exact", "expected": expected, "case_sensitive": True, "max_chars": 100},
        }
        for key, prompt, expected in exact_specs
    ]
    items.extend(
        [
            {
                "id": "cal_instruction_nested_json",
                "suite_id": "instruction_contract",
                "bucket": "instruction_contract",
                "data_kind": "proxy",
                "title": "Instruction calibration JSON",
                "prompt": "Return only valid JSON with fields status and details. status should be pending, and details should contain priority 5.",
                "scorer": {
                    "type": "json_equals",
                    "expected": {"status": "pending", "details": {"priority": 5}},
                    "max_chars": 180,
                },
            },
            {
                "id": "cal_instruction_include_exclude",
                "suite_id": "instruction_contract",
                "bucket": "instruction_contract",
                "data_kind": "proxy",
                "title": "Instruction calibration contains",
                "prompt": "In one sentence, say escalation is needed. Use the word escalate and do not use the word panic.",
                "scorer": {
                    "type": "contains",
                    "contains": ["escalate"],
                    "excludes": ["panic"],
                    "case_sensitive": False,
                    "max_chars": 160,
                },
            },
        ]
    )
    return items


if __name__ == "__main__":
    main()
