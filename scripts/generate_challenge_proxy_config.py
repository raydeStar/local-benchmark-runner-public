from __future__ import annotations

import argparse
import random
from fractions import Fraction
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


DEFAULT_SEED = 20260624


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a seeded challenge proxy benchmark config.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    out = args.out or Path(f"configs/meaningful-proxy-challenge-seed{args.seed}.yml")
    out.write_text(yaml.safe_dump(build_config(args.seed), sort_keys=False, width=120), encoding="utf-8")


def build_config(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    suite_id = f"meaningful_proxy_challenge_seed{seed}"
    return {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            suite_id: {
                "title": f"Challenge proxy probes seed {seed}",
                "data_kind": "proxy",
                "items": [
                    *_math_items(rng),
                    *_science_items(rng),
                    *_code_items(rng),
                    *_tool_items(rng),
                    *_instruction_items(rng),
                ],
            }
        },
    }


def _math_items(rng: random.Random) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []

    for index in range(1, 4):
        x = rng.randint(5, 30)
        multiplier = rng.randint(2, 5)
        offset = rng.randint(4, 19)
        result = multiplier * x + offset
        items.append(_numeric(
            f"challenge_math_inverse_story_{index:02d}",
            "Challenge inverse arithmetic",
            f"A number is multiplied by {multiplier}, then {offset} is added, giving {result}. What was the original number? Reply with only the number.",
            x,
            suite="aime_style_math",
        ))

    for index in range(1, 4):
        start = rng.randint(2, 12)
        difference = rng.randint(3, 11)
        term = rng.randint(8, 18)
        expected = start + (term - 1) * difference
        items.append(_numeric(
            f"challenge_math_arithmetic_sequence_{index:02d}",
            "Challenge sequence arithmetic",
            f"An arithmetic sequence starts at {start} and increases by {difference} each term. What is term {term}? Reply with only the integer.",
            expected,
            suite="aime_style_math",
        ))

    work_pairs = [(6, 12), (8, 24), (10, 15)]
    rng.shuffle(work_pairs)
    for index, (left, right) in enumerate(work_pairs, start=1):
        combined = Fraction(left * right, left + right)
        items.append(_numeric_float(
            f"challenge_math_work_rate_{index:02d}",
            "Challenge work-rate arithmetic",
            f"One worker completes a job in {left} hours and another completes it in {right} hours. Working together, how many hours do they need? Reply with only the number.",
            float(combined),
            tolerance=1e-6,
        ))

    for index in range(1, 4):
        price = rng.choice([40, 60, 80, 120, 150])
        first = rng.choice([10, 20, 25])
        second = rng.choice([10, 20, 30])
        expected = price * (1 - first / 100) * (1 - second / 100)
        items.append(_numeric_float(
            f"challenge_math_successive_discount_{index:02d}",
            "Challenge successive percent",
            f"An item costs {price} dollars. It is discounted by {first} percent and then by another {second} percent. What is the final price? Reply with only the number.",
            expected,
            tolerance=1e-6,
        ))

    return items


def _science_items(rng: random.Random) -> list[dict[str, Any]]:
    concepts = [
        (
            "renal_adh",
            "Antidiuretic hormone primarily increases:",
            "water reabsorption in the kidney collecting ducts",
            [
                "oxygen binding to hemoglobin",
                "water reabsorption in the kidney collecting ducts",
                "DNA replication speed",
                "bone mineral dissolution only",
            ],
        ),
        (
            "action_potential",
            "The rising phase of a typical neuron action potential is mainly due to:",
            "sodium ions entering the cell through voltage-gated channels",
            [
                "chloride leaving through ligand-gated channels only",
                "sodium ions entering the cell through voltage-gated channels",
                "protein synthesis in ribosomes",
                "calcium leaving the nucleus",
            ],
        ),
        (
            "chem_lechatelier_temp",
            "For an exothermic equilibrium reaction, increasing temperature tends to favor:",
            "the reactants",
            ["the products", "the reactants", "only catalysts", "no side under any condition"],
        ),
        (
            "genetics_linkage",
            "Genes that are physically close together on the same chromosome tend to:",
            "be inherited together more often",
            ["assort independently in every meiosis", "be inherited together more often", "mutate into proteins", "stop transcription"],
        ),
        (
            "ecology_carrying_capacity",
            "In logistic population growth, carrying capacity is:",
            "the maximum population size the environment can sustain",
            ["the birth rate at time zero", "the mutation rate", "the maximum population size the environment can sustain", "the number of predators only"],
        ),
        (
            "acid_base_buffer_region",
            "A weak acid buffer resists pH change best when:",
            "pH is near the acid pKa",
            ["pH is near the acid pKa", "pH is always exactly 14", "all acid has been removed", "water is absent"],
        ),
        (
            "statistics_confidence",
            "A 95 percent confidence interval means that, under repeated sampling, the method:",
            "would capture the true parameter about 95 percent of the time",
            ["proves this exact interval has 95 percent probability", "would capture the true parameter about 95 percent of the time", "makes the sample mean unbiased by definition", "removes all measurement error"],
        ),
        (
            "molecular_stop_codon",
            "A stop codon in mRNA signals:",
            "termination of translation",
            ["start of DNA replication", "termination of translation", "protein folding into DNA", "chromosome segregation"],
        ),
    ]

    rng.shuffle(concepts)
    items: list[dict[str, Any]] = []
    for index, (key, stem, correct, options) in enumerate(concepts, start=1):
        shuffled = list(options)
        rng.shuffle(shuffled)
        choices = {letter: text for letter, text in zip(["A", "B", "C", "D"], shuffled, strict=True)}
        expected = next(letter for letter, text in choices.items() if text == correct)
        items.append(_multiple_choice(
            f"challenge_science_{index:02d}_{key}",
            "Challenge science MCQ",
            f"Choose the best answer. {stem} "
            + " ".join(f"{letter}) {text}" for letter, text in choices.items())
            + " Reply with only A, B, C, or D.",
            expected,
            choices,
            suite="gpqa_style_science",
        ))
    return items


def _code_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _python_repair(
            "challenge_code_running_total",
            "A loop should add each value into total, but it currently just assigns total = value. What statement should replace total = value? Reply with only the replacement statement.",
            "total += value",
            "def total_values(values):\n    total = 0\n    for value in values:\n        {{answer}}\n    return total",
            "assert total_values([1, 2, 3]) == 6\nassert total_values([]) == 0",
        ),
        _python_repair(
            "challenge_code_append_return",
            "A function should append item to items and return the list, but it returns items.append(item). What statement should replace return items.append(item)? Reply with only the statement.",
            "items.append(item); return items",
            "def add_item(items, item):\n    {{answer}}",
            "xs=[1]\nout=add_item(xs, 2)\nassert out == [1,2]\nassert out is xs",
        ),
        _python_repair(
            "challenge_code_dict_default",
            "A lookup should return fallback when key is missing, but it uses mapping[key]. What expression should replace mapping[key]? Reply with only the expression.",
            "mapping.get(key, fallback)",
            "def lookup(mapping, key, fallback):\n    return {{answer}}",
            "assert lookup({'a': 1}, 'a', 0) == 1\nassert lookup({}, 'a', 0) == 0",
        ),
        _python_repair(
            "challenge_code_flatten",
            "A function should flatten a list of lists, but it returns rows. What expression should replace rows? Reply with only the expression.",
            "[item for row in rows for item in row]",
            "def flatten(rows):\n    return {{answer}}",
            "assert flatten([[1,2],[3],[]]) == [1,2,3]",
        ),
        _python_repair(
            "challenge_code_any_prefix",
            "A function should return true if any word starts with prefix, but it returns prefix in words. What expression should replace prefix in words? Reply with only the expression.",
            "any(word.startswith(prefix) for word in words)",
            "def any_prefix(words, prefix):\n    return {{answer}}",
            "assert any_prefix(['alpha', 'beta'], 'al')\nassert not any_prefix(['alpha'], 'ga')",
        ),
        _python_repair(
            "challenge_code_sort_key",
            "A function should sort users by their age field, but it calls sorted(users). What expression should replace sorted(users)? Reply with only the expression.",
            "sorted(users, key=lambda user: user['age'])",
            "def by_age(users):\n    return {{answer}}",
            "assert by_age([{'age': 3}, {'age': 1}]) == [{'age': 1}, {'age': 3}]",
        ),
        _python_repair(
            "challenge_code_unique_preserve",
            "A function should return unique items while preserving order, but it returns list(set(items)). What expression should replace list(set(items))? Reply with only the expression.",
            "list(dict.fromkeys(items))",
            "def unique(items):\n    return {{answer}}",
            "assert unique(['b', 'a', 'b']) == ['b', 'a']",
        ),
        _python_repair(
            "challenge_code_safe_divide",
            "A function should return 0 when denominator is zero, otherwise numerator divided by denominator. What expression should replace numerator / denominator? Reply with only the expression.",
            "0 if denominator == 0 else numerator / denominator",
            "def divide(numerator, denominator):\n    return {{answer}}",
            "assert divide(6, 3) == 2\nassert divide(6, 0) == 0",
        ),
    ]


def _tool_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _json_tool(
            "challenge_tool_search_then_email",
            'User asks, "Find recently modified Python files mentioning auth before emailing anyone." Available tools are file_search, email_send, web_search, calculator.',
            {"tool": "file_search", "args": {"query": "auth", "file_type": "python", "sort": "modified_desc"}},
        ),
        _json_tool(
            "challenge_tool_calendar_availability",
            'User asks, "Check my availability next Thursday before scheduling design review." Available tools are calendar_search, calendar_create, email_search, calculator.',
            {"tool": "calendar_search", "args": {"date": "next Thursday"}},
        ),
        _json_tool(
            "challenge_tool_compound_calc",
            'User asks, "After a 20 percent discount, what is 8 percent tax on the discounted price of 150?" Available tools are calculator, web_search, email_search, calendar_search.',
            {"tool": "calculator", "args": {"expression": "0.08 * (150 * (1 - 0.2))"}},
        ),
        _json_tool(
            "challenge_tool_email_attachment",
            'User asks, "Find the latest email from Riley about the roadmap attachment." Available tools are email_search, file_search, calendar_search, web_search.',
            {"tool": "email_search", "args": {"from": "Riley", "query": "roadmap attachment"}},
        ),
        _json_tool(
            "challenge_tool_notes_not_web",
            'User asks, "Search my notes for launch risks, not the web." Available tools are notes_search, web_search, file_search, calculator.',
            {"tool": "notes_search", "args": {"query": "launch risks"}},
        ),
        _json_tool(
            "challenge_tool_route_incident",
            'User asks, "Create a task titled Investigate failed backups with high priority." Available tools are task_create, email_search, calendar_search, web_search.',
            {"tool": "task_create", "args": {"title": "Investigate failed backups", "priority": "high"}},
        ),
        _json_tool(
            "challenge_tool_time_compare",
            'User asks, "What time is it in Berlin before I call?" Available tools are time_now, contacts_search, calculator, web_search.',
            {"tool": "time_now", "args": {"timezone_or_city": "Berlin"}},
        ),
        _json_tool(
            "challenge_tool_db_two_filters",
            'User asks, "Query invoices where status is overdue and region is west." Available tools are database_query, email_search, web_search, calculator.',
            {"tool": "database_query", "args": {"table": "invoices", "filter": "status = overdue AND region = west"}},
        ),
    ]


def _instruction_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _exact(
            "challenge_instruction_positions",
            "From the words red blue green yellow, return the second and fourth words separated by a slash. Reply with only the result.",
            "blue/yellow",
        ),
        _exact(
            "challenge_instruction_countdown",
            "Return a countdown from 5 to 1 separated by commas. Reply with only the countdown.",
            "5,4,3,2,1",
        ),
        _exact(
            "challenge_instruction_acronym",
            "Return the acronym for portable network graphics in uppercase letters only.",
            "PNG",
        ),
        _json_exact(
            "challenge_instruction_array_json",
            "Return only valid JSON with fields tags and count. tags should be the array [\"red\",\"blue\"], and count should be 2.",
            {"tags": ["red", "blue"], "count": 2},
        ),
        _contains(
            "challenge_instruction_include_without_synonym",
            "In one sentence, say the request is blocked. Use the word blocked and do not use the word denied.",
            ["blocked"],
            ["denied"],
        ),
        _exact(
            "challenge_instruction_alternate_case",
            "Return the word benchmark in alternating lowercase and uppercase letters starting lowercase. Reply with only the word.",
            "bEnChMaRk",
        ),
    ]


def _numeric_float(item_id: str, title: str, prompt: str, expected: float, *, tolerance: float) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "aime_style_math",
        "bucket": "aime_style_math",
        "data_kind": "proxy",
        "title": title,
        "prompt": prompt,
        "scorer": {"type": "numeric", "expected": expected, "tolerance": tolerance, "max_chars": 100},
    }


def _python_repair(item_id: str, prompt: str, expected: str, template: str, tests: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "swe_style_code_repair",
        "bucket": "swe_style_code_repair",
        "data_kind": "proxy",
        "title": "Challenge code repair",
        "prompt": prompt,
        "expected_answer": expected,
        "scorer": {
            "type": "python_tests",
            "code_template": template,
            "tests": tests,
            "max_chars": 260,
        },
    }


def _json_tool(item_id: str, prompt: str, expected: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "tau_style_tool_routing",
        "bucket": "tau_style_tool_routing",
        "data_kind": "proxy",
        "title": "Challenge tool routing",
        "prompt": f'Choose the best tool and return only JSON: {prompt} Schema: {{"tool":"tool_name","args":{{"key":"value"}}}}',
        "scorer": {"type": "json_equals", "expected": expected, "max_chars": 300},
    }


def _exact(item_id: str, prompt: str, expected: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Challenge exact instruction",
        "prompt": prompt,
        "scorer": {"type": "exact", "expected": expected, "case_sensitive": True, "max_chars": 140},
    }


def _json_exact(item_id: str, prompt: str, expected: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Challenge JSON instruction",
        "prompt": prompt,
        "scorer": {"type": "json_equals", "expected": expected, "max_chars": 180},
    }


def _contains(item_id: str, prompt: str, contains: list[str], excludes: list[str]) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Challenge constrained instruction",
        "prompt": prompt,
        "scorer": {
            "type": "contains",
            "contains": contains,
            "excludes": excludes,
            "case_sensitive": False,
            "max_chars": 160,
        },
    }


if __name__ == "__main__":
    main()
