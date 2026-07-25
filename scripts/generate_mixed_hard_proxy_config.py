from __future__ import annotations

import argparse
import random
from fractions import Fraction
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_challenge_proxy_config import (
    _contains,
    _exact,
    _json_exact,
    _json_tool,
    _numeric_float,
    _python_repair,
)
from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


DEFAULT_SEED = 20260625


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a seeded mixed-hard proxy benchmark config.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    out = args.out or Path(f"configs/meaningful-proxy-mixed-hard-seed{args.seed}.yml")
    out.write_text(yaml.safe_dump(build_config(args.seed), sort_keys=False, width=120), encoding="utf-8")


def build_config(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    suite_id = f"meaningful_proxy_mixed_hard_seed{seed}"
    return {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            suite_id: {
                "title": f"Mixed hard proxy probes seed {seed}",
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
        a = rng.randint(2, 6)
        root = rng.randint(3, 14)
        b = rng.randint(5, 18)
        c = a * root + b
        items.append(_numeric(
            f"mixed_math_linear_disguised_{index:02d}",
            "Mixed hard disguised linear equation",
            f"A value y is transformed by y -> {a}y + {b}. The transformed value is {c}. What is y? Reply with only the number.",
            root,
            suite="aime_style_math",
        ))

    triples = [(3, 4, 5), (5, 12, 13), (8, 15, 17)]
    rng.shuffle(triples)
    for index, (left, right, hypotenuse) in enumerate(triples, start=1):
        items.append(_numeric(
            f"mixed_math_right_triangle_{index:02d}",
            "Mixed hard right-triangle reasoning",
            f"A right triangle has legs {left} and {right}. What is the hypotenuse length? Reply with only the number.",
            hypotenuse,
            suite="aime_style_math",
        ))

    for index in range(1, 4):
        red = rng.randint(3, 8)
        blue = rng.randint(3, 8)
        total = red + blue
        expected = Fraction(red, total) * Fraction(red - 1, total - 1)
        items.append(_numeric_float(
            f"mixed_math_without_replacement_{index:02d}",
            "Mixed hard probability without replacement",
            f"A bag has {red} red marbles and {blue} blue marbles. Two marbles are drawn without replacement. What is the probability both are red? Reply with only the decimal number.",
            float(expected),
            tolerance=1e-6,
        ))

    for index in range(1, 4):
        shared = rng.randint(4, 12)
        left_only = rng.randint(5, 18)
        right_only = rng.randint(5, 18)
        expected = left_only + right_only + shared
        items.append(_numeric(
            f"mixed_math_two_set_union_{index:02d}",
            "Mixed hard set counting",
            f"In a group, {left_only + shared} people know Python, {right_only + shared} know JavaScript, and {shared} know both. How many know at least one of the two? Reply with only the integer.",
            expected,
            suite="aime_style_math",
        ))

    return items


def _science_items(rng: random.Random) -> list[dict[str, Any]]:
    concepts = [
        (
            "mitochondria_atp",
            "In eukaryotic cells, most ATP from aerobic respiration is produced in:",
            "mitochondria",
            ["lysosomes", "mitochondria", "ribosomes", "the plasma membrane only"],
        ),
        (
            "meiosis_crossing_over",
            "Crossing over during meiosis most directly increases:",
            "genetic variation among gametes",
            ["genetic variation among gametes", "blood pressure", "protein denaturation", "ribosome size"],
        ),
        (
            "electronegativity_polarity",
            "A large electronegativity difference between bonded atoms usually makes the bond more:",
            "polar",
            ["nonpolar", "polar", "metallic only", "radioactive"],
        ),
        (
            "enzyme_ph",
            "An enzyme far outside its optimal pH often loses activity because:",
            "the protein structure and active site can be disrupted",
            ["the protein structure and active site can be disrupted", "DNA always becomes RNA", "temperature becomes absolute zero", "all substrates vanish"],
        ),
        (
            "chi_square",
            "A chi-square goodness-of-fit test is commonly used to compare:",
            "observed counts against expected counts",
            ["observed counts against expected counts", "two DNA codons by mass only", "activation energy against pH", "speed against distance without categories"],
        ),
        (
            "capillary_exchange",
            "Fluid leaving blood capillaries is promoted most directly by:",
            "hydrostatic pressure",
            ["hydrostatic pressure", "stop codons", "chromosome condensation", "DNA ligase"],
        ),
        (
            "acid_stronger_lower_pka",
            "For acids, a lower pKa generally indicates:",
            "a stronger acid",
            ["a weaker acid", "a stronger acid", "no dissociation possible", "a neutral salt only"],
        ),
        (
            "immune_antibody",
            "Antibodies bind most specifically to:",
            "antigens",
            ["antigens", "neutrons", "ATP synthase only", "cellulose fibers"],
        ),
        (
            "ohms_law",
            "According to Ohm's law, if voltage is fixed and resistance increases, current:",
            "decreases",
            ["increases", "decreases", "becomes mass", "is unchanged in every circuit"],
        ),
        (
            "sampling_bias",
            "A survey that samples only volunteers is especially vulnerable to:",
            "selection bias",
            ["selection bias", "polymerase error only", "enzyme inhibition", "ionic bonding"],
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
            f"mixed_science_{index:02d}_{key}",
            "Mixed hard science MCQ",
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
            "mixed_code_index_first_match",
            "A function should return the index of target in items, but it returns the item itself. What expression should replace item? Reply with only the expression.",
            "i",
            "def find_index(items, target):\n    for i, item in enumerate(items):\n        if item == target:\n            return {{answer}}\n    return -1",
            "assert find_index(['a','b','c'], 'b') == 1\nassert find_index(['a'], 'x') == -1",
        ),
        _python_repair(
            "mixed_code_default_dict_increment",
            "A counter should increment counts[key] even when key is missing, but it currently does counts[key] += 1. What statement should replace counts[key] += 1? Reply with only the statement.",
            "counts[key] = counts.get(key, 0) + 1",
            "def add_count(counts, key):\n    {{answer}}\n    return counts",
            "assert add_count({}, 'x') == {'x': 1}\nassert add_count({'x': 2}, 'x') == {'x': 3}",
        ),
        _python_repair(
            "mixed_code_reverse_copy",
            "A function should return a reversed copy of items, but it returns items. What expression should replace items? Reply with only the expression.",
            "list(reversed(items))",
            "def reverse_copy(items):\n    return {{answer}}",
            "xs=[1,2,3]\nout=reverse_copy(xs)\nassert out == [3,2,1]\nassert xs == [1,2,3]",
        ),
        _python_repair(
            "mixed_code_filter_none",
            "A function should remove None values from items, but it returns items. What expression should replace items? Reply with only the expression.",
            "[item for item in items if item is not None]",
            "def compact(items):\n    return {{answer}}",
            "assert compact([1,None,2,None]) == [1,2]",
        ),
        _python_repair(
            "mixed_code_parse_int_fallback",
            "A function should return fallback when text cannot be parsed as an integer, but it directly returns int(text). What expression should replace int(text)? Reply with only the expression.",
            "int(text) if text.isdigit() else fallback",
            "def parse_or(text, fallback):\n    return {{answer}}",
            "assert parse_or('42', 0) == 42\nassert parse_or('x', 7) == 7",
        ),
        _python_repair(
            "mixed_code_all_positive",
            "A function should return true only if all numbers are positive, but it returns any(n > 0 for n in nums). What expression should replace any(n > 0 for n in nums)? Reply with only the expression.",
            "all(n > 0 for n in nums)",
            "def all_positive(nums):\n    return {{answer}}",
            "assert all_positive([1,2,3])\nassert not all_positive([1,-2,3])",
        ),
        _python_repair(
            "mixed_code_merge_dicts",
            "A function should return a new dictionary containing base updated with override, but it returns base. What expression should replace base? Reply with only the expression.",
            "{**base, **override}",
            "def merged(base, override):\n    return {{answer}}",
            "assert merged({'a':1}, {'b':2}) == {'a':1,'b':2}\nassert merged({'a':1}, {'a':3}) == {'a':3}",
        ),
        _python_repair(
            "mixed_code_strip_split",
            "A parser should split a comma-separated string and trim whitespace around each part, but it returns text.split(','). What expression should replace text.split(',')? Reply with only the expression.",
            "[part.strip() for part in text.split(',')]",
            "def parse_parts(text):\n    return {{answer}}",
            "assert parse_parts('a, b,c ') == ['a','b','c']",
        ),
        _python_repair(
            "mixed_code_missing_return",
            "A function calculates result = left + right but returns None. What statement should replace return None? Reply with only the statement.",
            "return result",
            "def add(left, right):\n    result = left + right\n    {{answer}}",
            "assert add(2, 5) == 7",
        ),
        _python_repair(
            "mixed_code_boundary_slice",
            "A function should return the first n items, but it returns items[n:]. What expression should replace items[n:]? Reply with only the expression.",
            "items[:n]",
            "def first_n(items, n):\n    return {{answer}}",
            "assert first_n([1,2,3,4], 2) == [1,2]\nassert first_n([1], 5) == [1]",
        ),
    ]


def _tool_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _json_tool(
            "mixed_tool_calendar_create_duration",
            'User asks, "Schedule a design review next Tuesday for 30 minutes." Available tools are calendar_create, calendar_search, email_search, calculator.',
            {"tool": "calendar_create", "args": {"date": "next Tuesday", "duration_minutes": 30, "title": "design review"}},
        ),
        _json_tool(
            "mixed_tool_weather_then_calendar",
            'User asks, "Check the weather in Denver tomorrow before making outdoor plans." Available tools are weather_lookup, calendar_create, web_search, calculator.',
            {"tool": "weather_lookup", "args": {"location": "Denver", "date": "tomorrow"}},
        ),
        _json_tool(
            "mixed_tool_contact_not_web",
            'User asks, "Find Maya in my contacts, not on the web." Available tools are contacts_search, web_search, email_search, calculator.',
            {"tool": "contacts_search", "args": {"name": "Maya"}},
        ),
        _json_tool(
            "mixed_tool_timer",
            'User asks, "Set a timer for 12 minutes." Available tools are timer_start, calendar_search, email_search, calculator.',
            {"tool": "timer_start", "args": {"duration_minutes": 12}},
        ),
        _json_tool(
            "mixed_tool_translate",
            'User asks, "Translate launch checklist to Spanish." Available tools are translate_text, web_search, file_search, calculator.',
            {"tool": "translate_text", "args": {"text": "launch checklist", "target_language": "Spanish"}},
        ),
        _json_tool(
            "mixed_tool_finance",
            'User asks, "Get the latest stock price for MSFT." Available tools are finance_quote, web_search, calculator, email_search.',
            {"tool": "finance_quote", "args": {"symbol": "MSFT"}},
        ),
        _json_tool(
            "mixed_tool_reminder",
            'User asks, "Remind me today to submit the invoice." Available tools are reminder_create, calendar_search, email_search, calculator.',
            {"tool": "reminder_create", "args": {"date": "today", "text": "submit the invoice"}},
        ),
        _json_tool(
            "mixed_tool_file_type_js",
            'User asks, "Find recently modified JavaScript files mentioning checkout." Available tools are file_search, web_search, email_search, calculator.',
            {"tool": "file_search", "args": {"query": "checkout", "file_type": "javascript", "sort": "modified_desc"}},
        ),
        _json_tool(
            "mixed_tool_database_single",
            'User asks, "Query customers where tier is enterprise." Available tools are database_query, web_search, email_search, calculator.',
            {"tool": "database_query", "args": {"table": "customers", "filter": "tier = enterprise"}},
        ),
        _json_tool(
            "mixed_tool_image",
            'User asks, "Generate an image of a red cube." Available tools are image_generate, web_search, calculator, email_search.',
            {"tool": "image_generate", "args": {"prompt": "red cube"}},
        ),
    ]


def _instruction_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _exact(
            "mixed_instruction_sort_length",
            "Return these words from shortest to longest, comma-separated and lowercase: ORANGE KIWI FIG. Reply with only the result.",
            "fig,kiwi,orange",
        ),
        _exact(
            "mixed_instruction_vowel_count",
            "How many vowels are in the word orchestration? Reply with only the integer.",
            "5",
        ),
        _json_exact(
            "mixed_instruction_nested_json",
            "Return only valid JSON with fields status and checks. status should be ok, and checks should be the array [\"math\",\"tools\"].",
            {"status": "ok", "checks": ["math", "tools"]},
        ),
        _contains(
            "mixed_instruction_ack_without_apology",
            "In one sentence, say the task is queued. Use the word queued and do not use the word sorry.",
            ["queued"],
            ["sorry"],
        ),
        _exact(
            "mixed_instruction_every_other",
            "From the words alpha beta gamma delta epsilon, return every other word starting with the first, separated by spaces. Reply with only the words.",
            "alpha gamma epsilon",
        ),
        _exact(
            "mixed_instruction_initial_last",
            "Return the first and last letters of coordinate as lowercase letters separated by a colon. Reply with only the result.",
            "c:e",
        ),
        _json_exact(
            "mixed_instruction_boolean_json",
            "Return only valid JSON with fields allowed and reason. allowed should be false, and reason should be missing_scope.",
            {"allowed": False, "reason": "missing_scope"},
        ),
        _exact(
            "mixed_instruction_reverse_letters",
            "Return the word delta with its letters reversed. Reply with only the reversed word.",
            "atled",
        ),
    ]


if __name__ == "__main__":
    main()
