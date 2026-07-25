from __future__ import annotations

import argparse
import random
from math import comb, gcd
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


DEFAULT_SEED = 20260624
OUT = Path("configs/meaningful-proxy-metamorphic-seed20260624.yml")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a seeded metamorphic proxy benchmark config.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    out = args.out or Path(f"configs/meaningful-proxy-metamorphic-seed{args.seed}.yml")
    config = build_config(args.seed)
    out.write_text(yaml.safe_dump(config, sort_keys=False, width=120), encoding="utf-8")


def build_config(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    suite_id = f"meaningful_proxy_metamorphic_seed{seed}"
    return {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            suite_id: {
                "title": f"Metamorphic proxy probes seed {seed}",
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

    for index in range(1, 7):
        total = rng.randint(9, 18)
        selected = rng.randint(3, min(7, total - 2))
        items.append(_numeric(
            f"meta_math_committee_{index:02d}",
            "Metamorphic combinatorics",
            f"How many {selected}-person committees can be chosen from {total} people? Reply with only the integer.",
            comb(total, selected),
            suite="aime_style_math",
        ))

    for index in range(1, 7):
        coefficient = rng.randint(2, 11)
        answer = rng.randint(3, 25)
        offset = rng.choice([value for value in range(-15, 16) if value != 0])
        result = coefficient * answer + offset
        op = "+" if offset >= 0 else "-"
        items.append(_numeric(
            f"meta_math_linear_{index:02d}",
            "Metamorphic linear equation",
            f"Solve for x: {coefficient}x {op} {abs(offset)} = {result}. Reply with only the value of x.",
            answer,
            suite="aime_style_math",
        ))

    for index in range(1, 5):
        sides = rng.choice([6, 8, 10, 12, 20])
        total = rng.randint(3, 2 * sides - 1)
        expected = sum(1 for first in range(1, sides + 1) if 1 <= total - first <= sides)
        items.append(_numeric(
            f"meta_math_dice_{index:02d}",
            "Metamorphic dice counting",
            f"A fair {sides}-sided die is rolled twice. How many ordered outcomes have a sum of {total}? Reply with only the integer.",
            expected,
            suite="aime_style_math",
        ))

    for index in range(1, 5):
        base = rng.randint(2, 23)
        exponent = rng.randint(5, 19)
        modulus = rng.choice([7, 11, 13, 17, 19, 23, 29, 31])
        items.append(_numeric(
            f"meta_math_modpow_{index:02d}",
            "Metamorphic modular exponent",
            f"What is the remainder when {base}^{exponent} is divided by {modulus}? Reply with only the remainder.",
            pow(base, exponent, modulus),
            suite="aime_style_math",
        ))

    return items


def _science_items(rng: random.Random) -> list[dict[str, Any]]:
    concepts: list[tuple[str, str, str, dict[str, str]]] = [
        ("type_i", "A type I error is:", "rejecting a true null hypothesis", {
            "rejecting a true null hypothesis": "A",
            "failing to reject a false null hypothesis": "B",
            "increasing sample size": "C",
            "choosing a random control": "D",
        }),
        ("type_ii", "A type II error is:", "failing to reject a false null hypothesis", {
            "rejecting a true null hypothesis": "A",
            "choosing a random control": "B",
            "failing to reject a false null hypothesis": "C",
            "increasing sample size": "D",
        }),
        ("light_rxn", "The light reactions of photosynthesis directly produce:", "ATP and NADPH", {
            "only glucose": "A",
            "DNA polymerase": "B",
            "ATP and NADPH": "C",
            "lactic acid": "D",
        }),
        ("negative_feedback", "Negative feedback in physiology usually:", "counteracts deviation from a set point", {
            "amplifies a disturbance without limit": "A",
            "prevents any sensor from working": "B",
            "requires no response pathway": "C",
            "counteracts deviation from a set point": "D",
        }),
        ("nmr", "In proton NMR, splitting patterns mainly reflect:", "neighboring nonequivalent hydrogens", {
            "atomic number only": "A",
            "sample color": "B",
            "neighboring nonequivalent hydrogens": "C",
            "the speed of light in vacuum": "D",
        }),
        ("p_value", "A p-value is best described as:", "the probability of data at least as extreme assuming the null model", {
            "the probability the null is true": "A",
            "the effect size": "B",
            "the sample mean": "C",
            "the probability of data at least as extreme assuming the null model": "D",
        }),
        ("osmosis", "Water moves by osmosis toward the side with:", "higher effective solute concentration", {
            "lower solute concentration only": "A",
            "no membrane": "B",
            "lower osmotic pressure": "C",
            "higher effective solute concentration": "D",
        }),
        ("membrane", "A phospholipid bilayer forms because phospholipids are:", "amphipathic, with hydrophilic heads and hydrophobic tails", {
            "amphipathic, with hydrophilic heads and hydrophobic tails": "A",
            "only hydrophilic": "B",
            "only hydrophobic": "C",
            "made only of nucleotides": "D",
        }),
        ("competitive", "Competitive inhibitors usually bind:", "the active site, competing with substrate", {
            "the active site, competing with substrate": "A",
            "only DNA": "B",
            "the final product irreversibly in all cases": "C",
            "a ribosome exit tunnel": "D",
        }),
        ("km", "In Michaelis-Menten kinetics, Km is commonly interpreted as:", "the substrate concentration at half Vmax", {
            "the maximum velocity itself": "A",
            "the substrate concentration at half Vmax": "B",
            "the product concentration at equilibrium": "C",
            "the enzyme molecular weight": "D",
        }),
        ("punnett", "In a monohybrid Aa x Aa cross with complete dominance, the expected phenotype ratio is:", "3 dominant to 1 recessive", {
            "3 dominant to 1 recessive": "A",
            "1 dominant to 3 recessive": "B",
            "all recessive": "C",
            "2 dominant to 2 recessive always": "D",
        }),
        ("anaphase", "During mitosis, sister chromatids are separated mainly in:", "anaphase", {
            "interphase": "A",
            "prophase only": "B",
            "telophase before alignment": "C",
            "anaphase": "D",
        }),
    ]

    selected = rng.sample(concepts, k=12)
    items: list[dict[str, Any]] = []
    for index, (key, prompt, correct_text, raw_choices) in enumerate(selected, start=1):
        shuffled_texts = list(raw_choices)
        rng.shuffle(shuffled_texts)
        choices = {letter: text for letter, text in zip(["A", "B", "C", "D"], shuffled_texts, strict=True)}
        expected = next(letter for letter, text in choices.items() if text == correct_text)
        items.append(_multiple_choice(
            f"meta_science_{index:02d}_{key}",
            "Metamorphic science MCQ",
            f"Choose the best answer. {prompt} "
            + " ".join(f"{letter}) {text}" for letter, text in choices.items())
            + " Reply with only A, B, C, or D.",
            expected,
            choices,
            suite="gpqa_style_science",
        ))
    return items


def _code_items(rng: random.Random) -> list[dict[str, Any]]:
    list_names = ["items", "rows", "values", "entries"]
    scalar_names = ["score", "total", "value", "balance"]
    items: list[dict[str, Any]] = []

    for index in range(1, 4):
        collection = rng.choice(list_names)
        item_id = f"meta_code_index_{index:02d}"
        items.append(_python_repair(
            item_id,
            f"A loop should access {collection}[i] safely, but it continues while i <= len({collection}). What condition should replace i <= len({collection})? Reply with only the condition.",
            f"i < len({collection})",
            f"def total({collection}):\n    i = 0\n    result = 0\n    while {{{{answer}}}}:\n        result += {collection}[i]\n        i += 1\n    return result",
            "assert total([2, 4]) == 6\nassert total([]) == 0",
        ))

    for index in range(1, 4):
        var = rng.choice(list_names)
        items.append(_python_repair(
            f"meta_code_copy_{index:02d}",
            f"A function should return a shallow copy of {var}, but it returns {var}. What expression should replace {var}? Reply with only the expression.",
            f"{var}.copy()",
            f"def copied({var}):\n    return {{{{answer}}}}",
            "xs=[1,2]\nout=copied(xs)\nassert out == xs\nassert out is not xs",
        ))

    for index in range(1, 4):
        var = rng.choice(scalar_names)
        limit = rng.choice([10, 50, 100, 250])
        items.append(_python_repair(
            f"meta_code_clamp_max_{index:02d}",
            f"A clamp should never return greater than {limit}, but it returns {var}. What expression should replace {var}? Reply with only the expression.",
            f"min({limit}, {var})",
            f"def clamp({var}):\n    return {{{{answer}}}}",
            f"assert clamp({limit + 7}) == {limit}\nassert clamp({limit - 3}) == {limit - 3}",
        ))

    suffix_var = rng.choice(["suffix", "ending", "extension"])
    items.append(_python_repair(
        "meta_code_suffix_01",
        f"A function should check whether path ends with {suffix_var}, but it uses {suffix_var} in path. What expression should replace {suffix_var} in path? Reply with only the expression.",
        f"path.endswith({suffix_var})",
        f"def has_suffix(path, {suffix_var}):\n    return {{{{answer}}}}",
        "assert has_suffix('a.txt', '.txt')\nassert not has_suffix('txt.a', '.txt')",
    ))

    items.append(_python_repair(
        "meta_code_pages_01",
        "A function should return an integer page count, but it uses total / page_size. What expression should replace total / page_size? Reply with only the expression.",
        "(total + page_size - 1) // page_size",
        "def pages(total, page_size):\n    return {{answer}}",
        "assert pages(10, 5) == 2\nassert pages(11, 5) == 3",
    ))
    items.append(_python_repair(
        "meta_code_join_01",
        "A function should join words with commas, but it returns words. What expression should replace words? Reply with only the expression.",
        "\",\".join(words)",
        "def csv(words):\n    return {{answer}}",
        "assert csv(['a','b']) == 'a,b'",
    ))
    return items


def _tool_items(rng: random.Random) -> list[dict[str, Any]]:
    names = ["Morgan", "Priya", "Jordan", "Alex"]
    topics = ["deployment", "billing", "security", "contracts"]
    weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    file_types = [("Python", "python"), ("TypeScript", "typescript"), ("JavaScript", "javascript")]
    items: list[dict[str, Any]] = []

    for index in range(1, 4):
        name = rng.choice(names)
        topic = rng.choice(topics)
        items.append(_json_tool(
            f"meta_tool_email_{index:02d}",
            f'User asks, "Find emails from {name} about {topic} from last week." Available tools are calendar_search, email_search, calculator, time_now.',
            {"tool": "email_search", "args": {"from": name, "query": topic, "date_range": "last week"}},
        ))

    for index in range(1, 4):
        day = rng.choice(weekdays)
        title = rng.choice(["focus time", "design review", "planning sync", "project review"])
        minutes = rng.choice([25, 30, 45, 60])
        items.append(_json_tool(
            f"meta_tool_calendar_create_{index:02d}",
            f'User asks, "Schedule {title} next {day} for {minutes} minutes." Available tools are calendar_create, email_search, calculator, web_search.',
            {"tool": "calendar_create", "args": {"date": f"next {day}", "duration_minutes": minutes, "title": title}},
        ))

    for index in range(1, 3):
        display, normalized = rng.choice(file_types)
        query = rng.choice(["cache", "payments", "auth", "routing"])
        items.append(_json_tool(
            f"meta_tool_file_{index:02d}",
            f'User asks, "Find recently modified {display} files mentioning {query}." Available tools are file_search, web_search, calendar_search, calculator.',
            {"tool": "file_search", "args": {"query": query, "file_type": normalized, "sort": "modified_desc"}},
        ))

    left = rng.choice([40, 80, 120, 150, 240])
    right = rng.choice([30, 50, 70, 90])
    pct = rng.choice([12, 15, 18, 22, 25])
    items.append(_json_tool(
        "meta_tool_percent_sum_01",
        f'User asks, "What is {pct} percent of the sum of {left} and {right}?" Available tools are calculator, web_search, email_search, time_now.',
        {"tool": "calculator", "args": {"expression": f"{pct / 100:g} * ({left} + {right})"}},
    ))

    day = rng.choice(weekdays)
    items.append(_json_tool(
        "meta_tool_calendar_search_01",
        f'User asks, "What meetings do I have next {day}?" Available tools are calendar_search, email_search, calculator, web_search.',
        {"tool": "calendar_search", "args": {"date": f"next {day}"}},
    ))
    return items


def _instruction_items(rng: random.Random) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for index in range(1, 4):
        words = rng.sample(["BANANA", "APPLE", "CHERRY", "MANGO", "ZEBRA", "ALPHA"], k=3)
        expected = ",".join(sorted(word.lower() for word in words))
        items.append(_exact(
            f"meta_instruction_sort_{index:02d}",
            f"Return these words alphabetically, comma-separated and lowercase: {' '.join(words)}.",
            expected,
        ))

    for index in range(1, 4):
        word = rng.choice(["ready", "done", "ship", "clear"])
        count = rng.randint(2, 5)
        items.append(_exact(
            f"meta_instruction_repeat_{index:02d}",
            f"Return the word {word} exactly {count} times, separated by spaces. Reply with only the words.",
            " ".join([word] * count),
        ))

    status = rng.choice(["queued", "pending", "blocked"])
    priority = rng.randint(1, 9)
    items.append({
        "id": "meta_instruction_nested_json_01",
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Metamorphic nested JSON",
        "prompt": f"Return only valid JSON with fields status and details. status should be {status}, and details should contain priority {priority}.",
        "scorer": {
            "type": "json_equals",
            "expected": {"status": status, "details": {"priority": priority}},
            "max_chars": 180,
        },
    })
    items.append({
        "id": "meta_instruction_escalate_01",
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Metamorphic constrained sentence",
        "prompt": "In one sentence, say escalation is needed. Use the word escalate and do not use the word panic.",
        "scorer": {
            "type": "contains",
            "contains": ["escalate"],
            "excludes": ["panic"],
            "case_sensitive": False,
            "max_chars": 160,
        },
    })
    return items


def _python_repair(item_id: str, prompt: str, expected: str, template: str, tests: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "swe_style_code_repair",
        "bucket": "swe_style_code_repair",
        "data_kind": "proxy",
        "title": "Metamorphic code repair",
        "prompt": prompt,
        "expected_answer": expected,
        "scorer": {
            "type": "python_tests",
            "code_template": template,
            "tests": tests,
            "max_chars": 240,
        },
    }


def _json_tool(item_id: str, prompt: str, expected: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "tau_style_tool_routing",
        "bucket": "tau_style_tool_routing",
        "data_kind": "proxy",
        "title": "Metamorphic tool routing",
        "prompt": f'Choose the best tool and return only JSON: {prompt} Schema: {{"tool":"tool_name","args":{{"key":"value"}}}}',
        "scorer": {"type": "json_equals", "expected": expected, "max_chars": 280},
    }


def _exact(item_id: str, prompt: str, expected: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": "instruction_contract",
        "bucket": "instruction_contract",
        "data_kind": "proxy",
        "title": "Metamorphic instruction exact",
        "prompt": prompt,
        "scorer": {"type": "exact", "expected": expected, "case_sensitive": True, "max_chars": 120},
    }


def _lcm(left: int, right: int) -> int:
    return left // gcd(left, right) * right


if __name__ == "__main__":
    main()
