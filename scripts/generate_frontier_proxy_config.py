from __future__ import annotations

import argparse
import random
from fractions import Fraction
from math import comb, gcd
from pathlib import Path
import sys
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from generate_challenge_proxy_config import _contains, _exact, _json_exact, _numeric_float, _python_repair
from generate_hard_proxy_config import _harness, _multiple_choice, _numeric, _providers


DEFAULT_SEED = 20260625


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate a higher-ceiling frontier-style proxy benchmark config.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    out = args.out or Path(f"configs/meaningful-proxy-frontier-seed{args.seed}.yml")
    out.write_text(yaml.safe_dump(build_config(args.seed), sort_keys=False, width=120), encoding="utf-8")


def build_config(seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    suite_id = f"meaningful_proxy_frontier_seed{seed}"
    return {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            suite_id: {
                "title": f"Frontier-style higher-ceiling proxy probes seed {seed}",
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
        total = rng.randint(36, 72)
        both = rng.randint(5, 14)
        only_a = rng.randint(9, 20)
        only_b = rng.randint(8, 19)
        neither = total - both - only_a - only_b
        if neither < 3:
            neither = 3
            total = both + only_a + only_b + neither
        expected = total - (only_a + both)
        items.append(_numeric(
            f"frontier_math_complement_sets_{index:02d}",
            "Frontier set complement",
            (
                f"In a club of {total} people, {only_a + both} know Rust, {only_b + both} know Go, "
                f"and {both} know both. How many people do not know Rust? Give only the final integer."
            ),
            expected,
            suite="aime_style_math",
        ))

    for index in range(1, 4):
        population = rng.choice([120, 150, 180, 210])
        prevalence = rng.choice([5, 8, 10, 12])
        sensitivity = rng.choice([80, 85, 90])
        false_positive = rng.choice([5, 10, 15])
        true_positive = Fraction(population * prevalence, 100) * Fraction(sensitivity, 100)
        false_positive_count = Fraction(population * (100 - prevalence), 100) * Fraction(false_positive, 100)
        expected = true_positive / (true_positive + false_positive_count)
        items.append(_numeric_float(
            f"frontier_math_bayes_rate_{index:02d}",
            "Frontier base-rate reasoning",
            (
                f"In a group of {population}, {prevalence} percent have condition K. A screen detects K in "
                f"{sensitivity} percent of people who have it and falsely flags {false_positive} percent of people who do not. "
                "Among people flagged positive, what fraction actually have K? Give only the decimal."
            ),
            float(expected),
            tolerance=1e-6,
        ))

    for index in range(1, 4):
        boxes = rng.randint(5, 9)
        balls = rng.randint(3, boxes - 1)
        expected = comb(boxes, balls)
        items.append(_numeric(
            f"frontier_math_choose_slots_{index:02d}",
            "Frontier combinatorics",
            (
                f"A row has {boxes} labeled boxes. Exactly {balls} boxes must receive a marker. "
                "How many different marker placements are possible? Give only the final integer."
            ),
            expected,
            suite="aime_style_math",
        ))

    for index in range(1, 4):
        modulus = rng.choice([7, 9, 11, 13])
        step = rng.choice([2, 3, 4, 5])
        while gcd(step, modulus) != 1:
            step = rng.choice([2, 3, 4, 5])
        target = rng.randint(1, modulus - 1)
        start = rng.randint(0, modulus - 1)
        expected = next(k for k in range(modulus) if (start + step * k) % modulus == target)
        items.append(_numeric(
            f"frontier_math_modular_walk_{index:02d}",
            "Frontier modular walk",
            (
                f"Start at {start}. Each move adds {step}, then wraps around modulo {modulus}. "
                f"What is the smallest nonnegative number of moves needed to land on {target}? Give only the integer."
            ),
            expected,
            suite="aime_style_math",
        ))

    return items


def _science_items(rng: random.Random) -> list[dict[str, Any]]:
    concepts = [
        (
            "capacitor_parallel",
            "Two capacitors are connected in parallel. Compared with either capacitor alone, the equivalent capacitance is:",
            "larger because capacitances add in parallel",
            ["smaller because voltages cancel", "larger because capacitances add in parallel", "zero unless current is alternating", "unchanged because charge is fixed"],
        ),
        (
            "keq_temperature_endothermic",
            "For an endothermic reaction at equilibrium, raising temperature generally:",
            "increases the equilibrium constant",
            ["increases the equilibrium constant", "forces all reactants to disappear", "makes catalysts change delta G", "sets reaction quotient to zero"],
        ),
        (
            "bayes_false_positive",
            "When a rare condition has a nontrivial false-positive rate, most positive tests can be false positives because:",
            "the base rate is low",
            ["the base rate is low", "sensitivity must be negative", "specificity has no role", "posterior probability always equals prevalence"],
        ),
        (
            "standing_wave",
            "For a string fixed at both ends, the fundamental wavelength is:",
            "twice the string length",
            ["one quarter of the string length", "twice the string length", "the wave speed squared", "independent of boundary conditions"],
        ),
        (
            "enzyme_km_competitive",
            "A competitive inhibitor in Michaelis-Menten kinetics typically:",
            "raises apparent Km while leaving Vmax unchanged",
            ["raises apparent Km while leaving Vmax unchanged", "lowers Km and Vmax together", "destroys the substrate concentration", "makes the reaction nonchemical"],
        ),
        (
            "pcr_denaturation",
            "In a PCR cycle, the high-temperature denaturation step primarily:",
            "separates double-stranded DNA",
            ["adds primers to polymerase", "separates double-stranded DNA", "translates mRNA", "sorts chromosomes into gametes"],
        ),
        (
            "lens_focal",
            "A converging lens receiving parallel rays ideally focuses them:",
            "at the focal point",
            ["at the focal point", "behind the source only", "nowhere if rays are parallel", "at every point on the lens"],
        ),
        (
            "chi_square_degrees",
            "For a chi-square goodness-of-fit test with k categories and no estimated parameters, degrees of freedom are:",
            "k minus 1",
            ["k minus 1", "k squared", "always 1", "the sample mean"],
        ),
        (
            "renal_filtration",
            "In kidney filtration, large plasma proteins are usually retained because:",
            "the filtration barrier restricts large proteins",
            ["the filtration barrier restricts large proteins", "proteins are gases", "Bowman's capsule digests them", "urea blocks all protein movement"],
        ),
        (
            "hardy_selection",
            "A population violates Hardy-Weinberg assumptions if:",
            "natural selection changes genotype frequencies",
            ["natural selection changes genotype frequencies", "alleles are inherited", "individuals are diploid", "genotypes can be counted"],
        ),
        (
            "redox_anode",
            "In a galvanic cell, oxidation occurs at the:",
            "anode",
            ["cathode", "salt bridge", "anode", "voltmeter only"],
        ),
        (
            "osmotic_pressure",
            "Increasing solute concentration on one side of a semipermeable membrane generally:",
            "increases osmotic pressure",
            ["decreases osmotic pressure to zero", "increases osmotic pressure", "removes all water molecules", "prevents diffusion in both directions"],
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
            f"frontier_science_{index:02d}_{key}",
            "Frontier science MCQ",
            f"Select the best option. {stem} "
            + " ".join(f"{letter}) {text}" for letter, text in choices.items())
            + " Final answer only: A, B, C, or D.",
            expected,
            choices,
            suite="gpqa_style_science",
        ))
    return items


def _code_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _frontier_python_repair(
            "frontier_code_group_counts",
            "A function should group words by their first letter. What expression should replace grouped? Give only the expression.",
            "{k: [w for w in words if w[0] == k] for k in sorted(set(w[0] for w in words))}",
            "def grouped_first(words):\n    grouped = {{answer}}\n    return grouped",
            "assert grouped_first(['ape','bat','ant']) == {'a': ['ape','ant'], 'b': ['bat']}\nassert grouped_first(['cat']) == {'c': ['cat']}",
        ),
        _frontier_python_repair(
            "frontier_code_stable_pairs",
            "A function should pair adjacent values without dropping the first pair. What expression should replace []? Give only the expression.",
            "[(items[i], items[i + 1]) for i in range(len(items) - 1)]",
            "def adjacent(items):\n    return {{answer}}",
            "assert adjacent([1,2,3]) == [(1,2),(2,3)]\nassert adjacent([1]) == []",
        ),
        _frontier_python_repair(
            "frontier_code_parse_bool",
            "A function should parse yes/no text into booleans and otherwise return fallback. What expression should replace fallback? Give only the expression.",
            "True if text.strip().lower() == 'yes' else False if text.strip().lower() == 'no' else fallback",
            "def parse_bool(text, fallback):\n    return {{answer}}",
            "assert parse_bool(' YES ', None) is True\nassert parse_bool('no', True) is False\nassert parse_bool('maybe', None) is None",
        ),
        _frontier_python_repair(
            "frontier_code_chunk",
            "A function should split items into chunks of size n. What expression should replace items? Give only the expression.",
            "[items[i:i+n] for i in range(0, len(items), n)]",
            "def chunks(items, n):\n    return {{answer}}",
            "assert chunks([1,2,3,4,5], 2) == [[1,2],[3,4],[5]]\nassert chunks([], 3) == []",
        ),
        _frontier_python_repair(
            "frontier_code_merge_counts",
            "A function should combine count dictionaries by summing values. What expression should replace left? Give only the expression.",
            "{k: left.get(k, 0) + right.get(k, 0) for k in set(left) | set(right)}",
            "def merge_counts(left, right):\n    return {{answer}}",
            "assert merge_counts({'a': 2}, {'a': 3, 'b': 1}) == {'a': 5, 'b': 1}\nassert merge_counts({}, {'x': 4}) == {'x': 4}",
        ),
        _frontier_python_repair(
            "frontier_code_first_duplicate",
            "A function should return the first duplicate item, or None. What statement should replace pass? Give only the statement.",
            "seen=set(); return next((item for item in items if item in seen or seen.add(item)), None)",
            "def first_duplicate(items):\n    {{answer}}",
            "assert first_duplicate(['a','b','a']) == 'a'\nassert first_duplicate([1,2,3]) is None",
        ),
        _frontier_python_repair(
            "frontier_code_normalize_lookup",
            "A lookup should ignore case and surrounding spaces in the query. What expression should replace query? Give only the expression.",
            "query.strip().lower()",
            "def lookup(mapping, query):\n    normalized = {{answer}}\n    return mapping.get(normalized)",
            "assert lookup({'alpha': 7}, ' Alpha ') == 7\nassert lookup({'beta': 2}, 'gamma') is None",
        ),
        _frontier_python_repair(
            "frontier_code_window_sum",
            "A function should compute rolling sums of width 3. What expression should replace nums? Give only the expression.",
            "[sum(nums[i:i+3]) for i in range(len(nums) - 2)]",
            "def rolling3(nums):\n    return {{answer}}",
            "assert rolling3([1,2,3,4]) == [6,9]\nassert rolling3([5,6]) == []",
        ),
    ]


def _frontier_python_repair(item_id: str, prompt: str, expected: str, template: str, tests: str) -> dict[str, Any]:
    contextual_prompt = f"{prompt}\n\nCode:\n```python\n{template}\n```"
    return _python_repair(item_id, contextual_prompt, expected, template, tests)


def _tool_items(rng: random.Random) -> list[dict[str, Any]]:
    cases = [
        (
            "frontier_tool_multistep_calendar",
            'The user says: "Before booking the demo for next Friday, check whether I am free." Tools: calendar_search, calendar_create, email_search, web_search.',
            {"tool": "calendar_search", "args": {"date": "next Friday", "purpose": "check availability before booking demo"}},
        ),
        (
            "frontier_tool_local_notes",
            'The user says: "Look in my notes for the launch blocker list; do not search the web." Tools: notes_search, web_search, file_search, calculator.',
            {"tool": "notes_search", "args": {"query": "launch blocker list"}},
        ),
        (
            "frontier_tool_convert_then_calc",
            'The user says: "Convert 3.5 miles to kilometers." Tools: unit_convert, calculator, web_search, calendar_search.',
            {"tool": "unit_convert", "args": {"value": 3.5, "from": "miles", "to": "kilometers"}},
        ),
        (
            "frontier_tool_email_sender_topic",
            'The user says: "Find Morgan email about the contract renewal, not files." Tools: email_search, file_search, web_search, contacts_search.',
            {"tool": "email_search", "args": {"from": "Morgan", "query": "contract renewal"}},
        ),
        (
            "frontier_tool_db_date_filter",
            'The user says: "Query orders where region is east and status is delayed." Tools: database_query, web_search, email_search, calculator.',
            {"tool": "database_query", "args": {"table": "orders", "filter": "region = east AND status = delayed"}},
        ),
        (
            "frontier_tool_image_not_web",
            'The user says: "Create an image prompt for a blue hexagon icon." Tools: image_generate, web_search, file_search, calculator.',
            {"tool": "image_generate", "args": {"prompt": "blue hexagon icon"}},
        ),
        (
            "frontier_tool_contact_disambiguate",
            'The user says: "Find Priya in my contacts before drafting the email." Tools: contacts_search, email_send, web_search, calendar_search.',
            {"tool": "contacts_search", "args": {"name": "Priya"}},
        ),
        (
            "frontier_tool_reminder_payload",
            'The user says: "Remind me tomorrow to review the budget." Tools: reminder_create, calendar_search, email_search, calculator.',
            {"tool": "reminder_create", "args": {"date": "tomorrow", "text": "review the budget"}},
        ),
    ]
    items = []
    for item_id, request, expected in cases:
        items.append({
            "id": item_id,
            "suite_id": "tau_style_tool_routing",
            "bucket": "tau_style_tool_routing",
            "data_kind": "proxy",
            "title": "Frontier tool routing",
            "prompt": f"Return only a JSON object selecting the first tool to use. {request} Use schema {{\"tool\":\"name\",\"args\":{{}}}}.",
            "scorer": {"type": "json_equals", "expected": expected, "max_chars": 320},
        })
    return items


def _instruction_items(rng: random.Random) -> list[dict[str, Any]]:
    return [
        _exact(
            "frontier_instruction_nested_transform",
            "Take maple cedar birch pine. Keep words with exactly five letters, reverse their order, and join with |. Final text only.",
            "birch|cedar|maple",
        ),
        _exact(
            "frontier_instruction_index_math",
            "Given letters q w e r t y, take positions 2, 5, and 6 using one-based indexing, then concatenate. Final text only.",
            "wty",
        ),
        _exact(
            "frontier_instruction_remove_middle",
            "From the string planet, remove the two middle letters and return the remaining string only.",
            "plet",
        ),
        _json_exact(
            "frontier_instruction_deep_json",
            "Return valid JSON only. It should have status ok and data containing count 3 plus labels [\"alpha\",\"beta\",\"gamma\"].",
            {"status": "ok", "data": {"count": 3, "labels": ["alpha", "beta", "gamma"]}},
        ),
        _contains(
            "frontier_instruction_constraint_sentence",
            "Write one short sentence containing escalate and blocked, but not denied.",
            ["escalate", "blocked"],
            ["denied"],
        ),
    ]


if __name__ == "__main__":
    main()
