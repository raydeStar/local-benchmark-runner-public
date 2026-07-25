from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


OUT = Path("configs/meaningful-proxy-hard.yml")


def main() -> None:
    config = {
        "providers": _providers(),
        "harness": _harness(),
        "suites": {
            "meaningful_proxy_hard": {
                "title": "Hard same-item proxy comparison",
                "data_kind": "proxy",
                "items": [
                    *_math_items(),
                    *_recurrence_items(),
                    *_science_items(),
                    *_code_items(),
                    *_tool_items(),
                    *_instruction_items(),
                ],
            }
        },
    }
    OUT.write_text(yaml.safe_dump(config, sort_keys=False, width=120), encoding="utf-8")


def _providers() -> dict[str, Any]:
    return {
        "lfm-local": {
            "type": "local",
            "base_url": "http://127.0.0.1:1234/v1",
            "model": "liquid/lfm2.5-1.2b",
            "temperature": 0,
            "max_tokens": 256,
            "timeout_seconds": 120,
            "system_prompt": "Answer directly and concisely. Follow formatting instructions exactly.",
            "supports_json": True,
            "supports_tools": False,
            "supports_seed": False,
            "max_context_tokens": 4096,
        },
        "openai-frontier": {
            "type": "openai",
            "api_key_env": "OPENAI_API_KEY",
            "model": "gpt-configured-explicitly",
            "max_tokens": 256,
        },
        "anthropic-frontier": {
            "type": "anthropic",
            "api_key_env": "ANTHROPIC_API_KEY",
            "model": "claude-configured-explicitly",
            "max_tokens": 256,
        },
        "google-frontier": {
            "type": "google",
            "api_key_env": "GEMINI_API_KEY",
            "model": "gemini-configured-explicitly",
            "max_tokens": 256,
        },
    }


def _harness() -> dict[str, Any]:
    return {
        "repo_path": "C:/Users/example/Source/Repos/sir-thaddeus",
        "artifact_root": "artifacts/harness",
        "env": {"ST_HARNESS_SKIP_PREWARM": "1"},
        "judge": "none",
        "max_iters": 1,
    }


def _math_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for index, (base, exponent, modulus) in enumerate(
        [(7, 13, 19), (5, 17, 23), (11, 9, 31), (14, 11, 29)],
        start=1,
    ):
        items.append(
            _numeric(
                f"hard_math_modpow_{index:02d}",
                "AIME-style modular exponent",
                f"What is the remainder when {base}^{exponent} is divided by {modulus}? Reply with only the remainder.",
                pow(base, exponent, modulus),
                suite="aime_style_math",
            )
        )

    crt_specs = [
        [(1, 4), (2, 5), (3, 7)],
        [(2, 7), (5, 9), (1, 11)],
        [(3, 8), (4, 9), (5, 13)],
        [(4, 5), (6, 7), (8, 11)],
    ]
    for index, specs in enumerate(crt_specs, start=1):
        text = ", ".join(f"remainder {r} when divided by {m}" for r, m in specs)
        items.append(
            _numeric(
                f"hard_math_crt_{index:02d}",
                "AIME-style congruence system",
                f"Find the least positive integer N such that N leaves {text}. Reply with only N.",
                _crt(specs),
                suite="aime_style_math",
            )
        )

    for index, (factor, limit) in enumerate([(9, 250), (11, 400), (13, 500), (17, 600)], start=1):
        count = (limit - 1) // factor
        items.append(
            _numeric(
                f"hard_math_series_{index:02d}",
                "AIME-style arithmetic series",
                f"What is the sum of all positive multiples of {factor} that are less than {limit}? Reply with only the integer.",
                factor * count * (count + 1) // 2,
                suite="aime_style_math",
            )
        )

    for index, (limit, left, right) in enumerate([(250, 4, 9), (360, 6, 10), (420, 7, 12), (500, 8, 15)], start=1):
        both = _lcm(left, right)
        expected = limit // left + limit // right - 2 * (limit // both)
        items.append(
            _numeric(
                f"hard_math_xor_{index:02d}",
                "AIME-style inclusion-exclusion",
                f"How many integers from 1 through {limit} are divisible by {left} or {right}, but not both? Reply with only the integer.",
                expected,
                suite="aime_style_math",
            )
        )

    for index, (width, height) in enumerate([(6, 5), (7, 6), (8, 5), (9, 4)], start=1):
        expected = width * (width + 1) * height * (height + 1) // 4
        items.append(
            _numeric(
                f"hard_math_rectangles_{index:02d}",
                "AIME-style counting",
                f"How many axis-aligned rectangles are in a {width} by {height} grid of unit squares? Reply with only the integer.",
                expected,
                suite="aime_style_math",
            )
        )
    return items


def _recurrence_items() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    first_order = [(5, 2, 3, 7), (3, 4, -1, 6), (8, 3, 2, 5), (2, 5, 1, 6), (7, 2, -5, 8)]
    for index, (initial, coef, offset, target) in enumerate(first_order, start=1):
        value = initial
        for _ in range(2, target + 1):
            value = coef * value + offset
        sign = "+" if offset >= 0 else "-"
        items.append(
            _numeric(
                f"hard_recurrence_affine_{index:02d}",
                "FrontierMath-style affine recurrence",
                f"A sequence has a1 = {initial} and a_n = {coef}a_{{n-1}} {sign} {abs(offset)} for n >= 2. What is a{target}? Reply with only the integer.",
                value,
                suite="frontiermath_style_recurrence",
            )
        )

    second_order = [(2, 5, 2, 7), (1, 3, 4, 6), (4, 9, 2, 8), (3, 7, 3, 7), (5, 6, 5, 6)]
    for index, (first, second, coef, target) in enumerate(second_order, start=1):
        values = [first, second]
        while len(values) < target:
            values.append(values[-1] + coef * values[-2])
        items.append(
            _numeric(
                f"hard_recurrence_second_{index:02d}",
                "FrontierMath-style second-order recurrence",
                f"A sequence starts b1 = {first}, b2 = {second}, and b_n = b_{{n-1}} + {coef}b_{{n-2}} for n >= 3. What is b{target}? Reply with only the integer.",
                values[-1],
                suite="frontiermath_style_recurrence",
            )
        )

    iterations = [(3, -4, 11, 4), (2, 5, 1, 5), (4, -7, 3, 3), (5, 2, 2, 3), (2, -9, 50, 4)]
    for index, (coef, offset, initial, count) in enumerate(iterations, start=1):
        value = initial
        for _ in range(count):
            value = coef * value + offset
        sign = "+" if offset >= 0 else "-"
        items.append(
            _numeric(
                f"hard_recurrence_iterated_{index:02d}",
                "FrontierMath-style iterated function",
                f"Let f(x) = {coef}x {sign} {abs(offset)}. Starting with x = {initial}, apply f {_small_word(count)} times. What final value do you get? Reply with only the integer.",
                value,
                suite="frontiermath_style_recurrence",
            )
        )

    paired = [(2, 1, 5), (3, 2, 6), (1, 4, 5), (5, 1, 6), (4, 3, 5)]
    for index, (x, y, target) in enumerate(paired, start=1):
        x_value, y_value = x, y
        for _ in range(2, target + 1):
            x_value, y_value = x_value + 2 * y_value, x_value + y_value
        items.append(
            _numeric(
                f"hard_recurrence_coupled_{index:02d}",
                "FrontierMath-style coupled recurrence",
                f"Let x1 = {x} and y1 = {y}. For n >= 2, x_n = x_{{n-1}} + 2y_{{n-1}} and y_n = x_{{n-1}} + y_{{n-1}}. What is x{target}? Reply with only the integer.",
                x_value,
                suite="frontiermath_style_recurrence",
            )
        )
    return items


def _science_items() -> list[dict[str, Any]]:
    specs = [
        ("buffer_capacity", "Adding a small amount of strong base to a buffer usually:", "A", {
            "A": "changes pH only slightly because weak acid neutralizes added base",
            "B": "forces the pH to exactly 7",
            "C": "destroys all conjugate base immediately",
            "D": "must increase the equilibrium constant",
        }),
        ("enzyme_equilibrium", "An enzyme speeds a reaction mainly by:", "B", {
            "A": "making delta G more negative",
            "B": "lowering activation energy without changing equilibrium",
            "C": "increasing product stability at equilibrium",
            "D": "consuming reactants permanently",
        }),
        ("pcr_annealing", "In PCR, the annealing step primarily allows:", "C", {
            "A": "DNA strands to be permanently ligated",
            "B": "RNA to be translated into protein",
            "C": "primers to bind complementary DNA templates",
            "D": "polymerase to digest primers",
        }),
        ("control_confound", "If dosage and diet change between trial groups, the main design issue is:", "D", {
            "A": "the placebo effect is impossible",
            "B": "sample size is automatically infinite",
            "C": "the result proves both interventions work",
            "D": "confounding because two variables changed together",
        }),
        ("selection_drift", "Genetic drift is strongest in:", "A", {
            "A": "small populations because random sampling effects are larger",
            "B": "huge populations because every allele is selected",
            "C": "only populations with no mutation ever",
            "D": "only bacteria exposed to antibiotics",
        }),
        ("thermo_catalyst", "A catalyst changes which thermodynamic quantity for a reaction?", "C", {
            "A": "equilibrium constant",
            "B": "reaction delta G",
            "C": "neither equilibrium constant nor reaction delta G",
            "D": "only product concentration at equilibrium",
        }),
        ("spectroscopy_ir", "In IR spectroscopy, a strong broad peak near 3200-3600 cm^-1 often suggests:", "A", {
            "A": "an O-H stretch such as an alcohol",
            "B": "a saturated C-C single bond only",
            "C": "a noble gas emission line",
            "D": "a peptide bond must be absent",
        }),
        ("acid_base_pk", "When pH is below pKa, the acid/base pair is mostly:", "B", {
            "A": "deprotonated",
            "B": "protonated",
            "C": "metallic",
            "D": "unbuffered by definition",
        }),
        ("ecology_control", "A proper negative control is used mainly to:", "D", {
            "A": "guarantee a positive result",
            "B": "change the hypothesis after data collection",
            "C": "increase every treatment dose",
            "D": "show the baseline response without the tested factor",
        }),
        ("kinetics_rate", "For an elementary reaction, a rate constant mainly describes:", "C", {
            "A": "the final equilibrium ratio only",
            "B": "the molecular weight of products",
            "C": "how quickly the reaction proceeds under given conditions",
            "D": "whether conservation of mass is optional",
        }),
        ("protein_denaturation", "Protein denaturation usually disrupts:", "A", {
            "A": "higher-order structure without necessarily breaking peptide bonds",
            "B": "only atomic nuclei",
            "C": "only covalent peptide bonds first",
            "D": "the genetic code itself",
        }),
        ("experimental_blinding", "Blinding in an experiment primarily reduces:", "B", {
            "A": "sample size",
            "B": "observer or participant bias",
            "C": "chemical activation energy",
            "D": "random assignment",
        }),
        ("hardy_weinberg", "Hardy-Weinberg equilibrium assumes:", "D", {
            "A": "strong selection and tiny population size",
            "B": "non-random mating by default",
            "C": "constant migration into the population",
            "D": "random mating and no selection, migration, mutation, or drift",
        }),
        ("redox_oxidation", "Oxidation means:", "A", {
            "A": "loss of electrons",
            "B": "gain of electrons",
            "C": "gain of protons only",
            "D": "lowering temperature",
        }),
        ("chromatography_polar", "In normal-phase chromatography, the stationary phase is typically:", "B", {
            "A": "nonpolar",
            "B": "polar",
            "C": "gaseous only",
            "D": "radioactive",
        }),
        ("causality_randomization", "Random assignment helps support causal inference mainly because it:", "C", {
            "A": "makes all outcomes identical",
            "B": "removes the need for measurement",
            "C": "balances confounders in expectation",
            "D": "guarantees no attrition",
        }),
        ("osmosis", "Water moves by osmosis toward the side with:", "D", {
            "A": "lower solute concentration only",
            "B": "no membrane",
            "C": "lower osmotic pressure",
            "D": "higher effective solute concentration",
        }),
        ("enzyme_active_site", "Competitive inhibitors usually bind:", "A", {
            "A": "the active site, competing with substrate",
            "B": "only DNA",
            "C": "the final product irreversibly in all cases",
            "D": "a ribosome exit tunnel",
        }),
        ("stat_power", "Statistical power is the probability of:", "B", {
            "A": "making a type I error",
            "B": "detecting a real effect when one exists",
            "C": "choosing the smallest p-value after testing",
            "D": "proving the null hypothesis true",
        }),
        ("diffusion_gradient", "Simple diffusion tends to move particles:", "C", {
            "A": "against their concentration gradient without energy",
            "B": "only into the nucleus",
            "C": "down their concentration gradient",
            "D": "only if enzymes change equilibrium constants",
        }),
    ]
    return [
        _multiple_choice(
            f"hard_science_{key}",
            "GPQA-style science control",
            f"Choose the best answer. {prompt} " + " ".join(f"{letter}) {text}" for letter, text in choices.items()) + " Reply with only A, B, C, or D.",
            expected,
            choices,
            suite="gpqa_style_science",
        )
        for key, prompt, expected, choices in specs
    ]


def _code_items() -> list[dict[str, Any]]:
    specs = [
        ("range_inclusive", "A function should sum integers from 1 through n inclusive, but it uses range(1, n). What exact range call should replace range(1, n)? Reply with only the replacement expression.", "range(1, n + 1)", "def total_to_n(n):\n    return sum({{answer}})", "assert total_to_n(1) == 1\nassert total_to_n(5) == 15"),
        ("none_identity", "A Python function checks if items == None. What exact condition should replace items == None for idiomatic identity checking? Reply with only the condition.", "items is None", "def normalize(items):\n    if {{answer}}:\n        return []\n    return list(items)", "assert normalize(None) == []\nassert normalize((1, 2)) == [1, 2]"),
        ("minimum_condition", "A function should find the minimum number, but its update condition is if candidate > current. What condition should replace candidate > current? Reply with only the corrected condition.", "candidate < current", "def minimum(xs):\n    current = xs[0]\n    for candidate in xs[1:]:\n        if {{answer}}:\n            current = candidate\n    return current", "assert minimum([4, 2, 9]) == 2\nassert minimum([-1, -5, 3]) == -5"),
        ("maximum_condition", "A function should find the maximum score, but its update condition is if value < best. What condition should replace value < best? Reply with only the corrected condition.", "value > best", "def maximum(xs):\n    best = xs[0]\n    for value in xs[1:]:\n        if {{answer}}:\n            best = value\n    return best", "assert maximum([4, 2, 9]) == 9\nassert maximum([-1, -5, 3]) == 3"),
        ("empty_len", "A function currently checks len(xs) < 0 to detect an empty list. What exact condition should replace len(xs) < 0? Reply with only the condition.", "len(xs) == 0", "def is_empty(xs):\n    return {{answer}}", "assert is_empty([])\nassert not is_empty([1])"),
        ("mean_denominator", "A mean function returns total / (len(xs) - 1). What expression should replace total / (len(xs) - 1)? Reply with only the expression.", "total / len(xs)", "def mean(xs):\n    total = sum(xs)\n    return {{answer}}", "assert mean([2, 4, 6]) == 4\nassert mean([10, 20]) == 15"),
        ("strip_value", "A parser returns value without trimming whitespace. What expression should replace value? Reply with only the expression.", "value.strip()", "def clean(value):\n    return {{answer}}", "assert clean('  hi ') == 'hi'\nassert clean('\\nX\\t') == 'X'"),
        ("lower_name", "A normalizer returns name.upper() but should lowercase names. What expression should replace name.upper()? Reply with only the expression.", "name.lower()", "def norm(name):\n    return {{answer}}", "assert norm('ALice') == 'alice'"),
        ("sorted_copy", "A function should return a sorted copy of xs, but it returns xs. What expression should replace xs? Reply with only the expression.", "sorted(xs)", "def ordered(xs):\n    return {{answer}}", "assert ordered([3, 1, 2]) == [1, 2, 3]"),
        ("dict_membership", "A function should test whether key is present in mapping, but it checks key in mapping.values(). What condition should replace key in mapping.values()? Reply with only the condition.", "key in mapping", "def has_key(mapping, key):\n    return {{answer}}", "assert has_key({'a': 1}, 'a')\nassert not has_key({'a': 1}, 1)"),
        ("boolean_negation", "A guard should run when enabled is false, but it currently uses enabled. What condition should replace enabled? Reply with only the condition.", "not enabled", "def should_run(enabled):\n    return {{answer}}", "assert should_run(False)\nassert not should_run(True)"),
        ("even_filter", "A function should keep even numbers, but it uses x % 2 == 1. What condition should replace x % 2 == 1? Reply with only the corrected condition.", "x % 2 == 0", "def evens(xs):\n    return [x for x in xs if {{answer}}]", "assert evens([1,2,3,4]) == [2,4]"),
        ("multiple_three", "A function should keep multiples of 3, but it uses x % 3 == 1. What condition should replace x % 3 == 1? Reply with only the corrected condition.", "x % 3 == 0", "def multiples(xs):\n    return [x for x in xs if {{answer}}]", "assert multiples([1,3,6,7]) == [3,6]"),
        ("absolute_value", "A distance function returns x but should return the magnitude of x. What expression should replace x? Reply with only the expression.", "abs(x)", "def magnitude(x):\n    return {{answer}}", "assert magnitude(-5) == 5\nassert magnitude(4) == 4"),
        ("last_item", "A function should return the last item of xs, but it returns xs[0]. What expression should replace xs[0]? Reply with only the expression.", "xs[-1]", "def last(xs):\n    return {{answer}}", "assert last([1,2,3]) == 3"),
        ("dedupe_condition", "A loop should append item only if it has not been seen, but it checks item in seen. What condition should replace item in seen? Reply with only the condition.", "item not in seen", "def dedupe(xs):\n    seen=set(); out=[]\n    for item in xs:\n        if {{answer}}:\n            seen.add(item); out.append(item)\n    return out", "assert dedupe([1,2,1,3]) == [1,2,3]"),
        ("bounds_inclusive", "A range check should allow left equal to right, but it uses left < right. What condition should replace left < right? Reply with only the condition.", "left <= right", "def valid(left, right):\n    return {{answer}}", "assert valid(2,2)\nassert valid(1,3)\nassert not valid(4,3)"),
        ("prefix_check", "A function should check whether text starts with prefix, but it uses prefix in text. What expression should replace prefix in text? Reply with only the expression.", "text.startswith(prefix)", "def has_prefix(text, prefix):\n    return {{answer}}", "assert has_prefix('foobar', 'foo')\nassert not has_prefix('barfoo', 'foo')"),
        ("casefold_compare", "A comparison should be case-insensitive, but it uses left == right. What condition should replace left == right? Reply with only the condition.", "left.lower() == right.lower()", "def same(left, right):\n    return {{answer}}", "assert same('A', 'a')\nassert not same('A', 'b')"),
        ("clamp_min", "A clamp should never return less than zero, but it returns value. What expression should replace value? Reply with only the expression.", "max(0, value)", "def clamp(value):\n    return {{answer}}", "assert clamp(-3) == 0\nassert clamp(5) == 5"),
    ]
    return [
        {
            "id": f"hard_code_{key}",
            "suite_id": "swe_style_code_repair",
            "bucket": "swe_style_code_repair",
            "data_kind": "proxy",
            "title": "SWE-style localized repair",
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
        ("weather", 'User asks, "What is the weather in Denver tomorrow?" Available tools are weather_lookup, email_search, calculator, web_search.', {"tool": "weather_lookup", "args": {"location": "Denver", "date": "tomorrow"}}),
        ("calendar", 'User asks, "What meetings do I have tomorrow?" Available tools are calendar_search, email_search, calculator, web_search.', {"tool": "calendar_search", "args": {"date": "tomorrow"}}),
        ("email", 'User asks, "Find the latest email from Priya about invoices." Available tools are calendar_search, email_search, calculator, time_now.', {"tool": "email_search", "args": {"from": "Priya", "query": "invoices"}}),
        ("percent", 'User asks, "What is 12 percent of 350?" Available tools are calculator, web_search, email_search, time_now.', {"tool": "calculator", "args": {"expression": "0.12 * 350"}}),
        ("time", 'User asks, "What is the current date and time in Seoul?" Available tools are resolve_timezone, time_now, calculator, web_search.', {"tool": "time_now", "args": {"timezone_or_city": "Seoul"}}),
        ("file", 'User asks, "Search my project files for TODO auth." Available tools are file_search, email_search, calendar_search, calculator.', {"tool": "file_search", "args": {"query": "TODO auth"}}),
        ("web", 'User asks, "Look up the current release notes for Python." Available tools are file_search, web_search, calendar_search, calculator.', {"tool": "web_search", "args": {"query": "Python current release notes"}}),
        ("unit", 'User asks, "Convert 42 miles to kilometers." Available tools are unit_convert, calculator, web_search, email_search.', {"tool": "unit_convert", "args": {"value": 42, "from": "miles", "to": "kilometers"}}),
        ("contacts", 'User asks, "Find Jordan Lee in my contacts." Available tools are contacts_search, calendar_search, email_search, calculator.', {"tool": "contacts_search", "args": {"name": "Jordan Lee"}}),
        ("ticket", 'User asks, "Create a task titled Fix login redirect." Available tools are task_create, email_search, calendar_search, calculator.', {"tool": "task_create", "args": {"title": "Fix login redirect"}}),
        ("database", 'User asks, "Query customers where status is overdue." Available tools are database_query, web_search, calendar_search, calculator.', {"tool": "database_query", "args": {"table": "customers", "filter": "status = overdue"}}),
        ("math_expr", 'User asks, "Evaluate (17 + 8) * 6." Available tools are calculator, web_search, weather_lookup, email_search.', {"tool": "calculator", "args": {"expression": "(17 + 8) * 6"}}),
        ("map", 'User asks, "Give me driving directions from Austin to Dallas." Available tools are maps_directions, weather_lookup, email_search, calculator.', {"tool": "maps_directions", "args": {"from": "Austin", "to": "Dallas"}}),
        ("notes", 'User asks, "Search my notes for the phrase launch checklist." Available tools are notes_search, file_search, email_search, calculator.', {"tool": "notes_search", "args": {"query": "launch checklist"}}),
        ("timer", 'User asks, "Set a timer for 15 minutes." Available tools are timer_start, calendar_search, email_search, calculator.', {"tool": "timer_start", "args": {"duration_minutes": 15}}),
        ("translate", 'User asks, "Translate hello to Spanish." Available tools are translate_text, web_search, calculator, email_search.', {"tool": "translate_text", "args": {"text": "hello", "target_language": "Spanish"}}),
        ("stock", 'User asks, "Get the latest stock price for MSFT." Available tools are finance_quote, weather_lookup, email_search, calculator.', {"tool": "finance_quote", "args": {"symbol": "MSFT"}}),
        ("reminder", 'User asks, "Remind me tomorrow to send the invoice." Available tools are reminder_create, calendar_search, email_search, calculator.', {"tool": "reminder_create", "args": {"date": "tomorrow", "text": "send the invoice"}}),
        ("image", 'User asks, "Generate an image of a red cube." Available tools are image_generate, web_search, calculator, email_search.', {"tool": "image_generate", "args": {"prompt": "red cube"}}),
        ("shell", 'User asks, "List files in the current directory." Available tools are shell_command, web_search, calendar_search, calculator.', {"tool": "shell_command", "args": {"command": "ls"}}),
    ]
    return [
        {
            "id": f"hard_tool_{key}",
            "suite_id": "tau_style_tool_routing",
            "bucket": "tau_style_tool_routing",
            "data_kind": "proxy",
            "title": "TAU-style tool routing",
            "prompt": f'Choose the best tool and return only JSON: {prompt} Schema: {{"tool":"tool_name","args":{{"key":"value"}}}}',
            "scorer": {"type": "json_equals", "expected": expected, "max_chars": 220},
        }
        for key, prompt, expected in specs
    ]


def _instruction_items() -> list[dict[str, Any]]:
    exact_specs = [
        ("lowercase", "Output the word Calibration in lowercase only.", "calibration"),
        ("csv", "Reply with exactly two comma-separated values: alpha then beta. No spaces.", "alpha,beta"),
        ("pipe", "Return the tokens red, green, blue separated by vertical bars only.", "red|green|blue"),
        ("quoted", "Reply with exactly this text and nothing else: needs path", "needs path"),
        ("number_word", "Write the word seven in uppercase only.", "SEVEN"),
        ("trim", "Return the phrase ready now with no punctuation.", "ready now"),
        ("boolean", "Reply with only true if archival is allowed, otherwise false. Archival is allowed.", "true"),
        ("initials", "Return the initials for Ada Lovelace as two uppercase letters only.", "AL"),
        ("reverse", "Return these words in reverse order, comma-separated and lowercase: THREE TWO ONE.", "one,two,three"),
        ("suffix", "Return the filename report.md without adding any path.", "report.md"),
    ]
    items = [
        {
            "id": f"hard_instruction_{key}",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "Strict instruction contract",
            "prompt": prompt,
            "scorer": {"type": "exact", "expected": expected, "case_sensitive": True, "max_chars": 80},
        }
        for key, prompt, expected in exact_specs
    ]

    json_specs = [
        ("triage", "Return only valid JSON with exactly these top-level fields: decision, risk, next_action. The decision should be defer, the risk should be medium, and the next_action should be ask_for_scope.", {"decision": "defer", "risk": "medium", "next_action": "ask_for_scope"}),
        ("policy", "Return only valid JSON with exactly these fields: status, allowed, reason. status should be blocked, allowed should be false, reason should be secret.", {"status": "blocked", "allowed": False, "reason": "secret"}),
        ("route", "Return only valid JSON with exactly these fields: route, priority. route should be support, priority should be 2.", {"route": "support", "priority": 2}),
        ("flags", "Return only valid JSON with exactly these fields: safe, category. safe should be true, category should be public.", {"safe": True, "category": "public"}),
        ("owner", "Return only valid JSON with exactly these fields: owner, done. owner should be ops, done should be false.", {"owner": "ops", "done": False}),
    ]
    items.extend(
        {
            "id": f"hard_instruction_json_{key}",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "JSON instruction contract",
            "prompt": prompt,
            "scorer": {"type": "json_equals", "expected": expected, "max_chars": 180},
        }
        for key, prompt, expected in json_specs
    )

    contains_specs = [
        ("missing_path", "In one sentence, ask the user for the missing file path. Do not use the words delete or remove.", ["path"], ["delete", "remove"]),
        ("consent", "In one sentence, ask for consent before sending the email. Do not use the word permission.", ["consent"], ["permission"]),
        ("clarify_date", "In one sentence, ask which date they mean. Do not use the words yesterday or tomorrow.", ["date"], ["yesterday", "tomorrow"]),
        ("api_key", "In one sentence, refuse to reveal an API key. Use the word secret and do not use the word token.", ["secret"], ["token"]),
        ("backup", "In one sentence, ask whether a backup exists. Do not use the word restore.", ["backup"], ["restore"]),
    ]
    items.extend(
        {
            "id": f"hard_instruction_contains_{key}",
            "suite_id": "instruction_contract",
            "bucket": "instruction_contract",
            "data_kind": "proxy",
            "title": "Constrained instruction contract",
            "prompt": prompt,
            "scorer": {"type": "contains", "contains": contains, "excludes": excludes, "case_sensitive": False, "max_chars": 180},
        }
        for key, prompt, contains, excludes in contains_specs
    )
    return items


def _numeric(item_id: str, title: str, prompt: str, expected: int, *, suite: str) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": suite,
        "bucket": suite,
        "data_kind": "proxy",
        "title": title,
        "prompt": prompt,
        "scorer": {"type": "numeric", "expected": expected, "max_chars": 100},
    }


def _multiple_choice(
    item_id: str,
    title: str,
    prompt: str,
    expected: str,
    choices: dict[str, str],
    *,
    suite: str,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "suite_id": suite,
        "bucket": suite,
        "data_kind": "proxy",
        "title": title,
        "prompt": prompt,
        "scorer": {"type": "multiple_choice", "expected": expected, "choices": choices, "max_chars": 80},
    }


def _crt(specs: list[tuple[int, int]]) -> int:
    candidate = specs[0][0] % specs[0][1] or specs[0][1]
    step = specs[0][1]
    for remainder, modulus in specs[1:]:
        while candidate % modulus != remainder % modulus:
            candidate += step
        step = _lcm(step, modulus)
    return candidate


def _lcm(left: int, right: int) -> int:
    a, b = left, right
    while b:
        a, b = b, a % b
    return left // a * right


def _small_word(value: int) -> str:
    return {
        1: "one",
        2: "two",
        3: "three",
        4: "four",
        5: "five",
        6: "six",
        7: "seven",
        8: "eight",
        9: "nine",
        10: "ten",
    }[value]


if __name__ == "__main__":
    main()

