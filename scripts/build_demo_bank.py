"""Generate the public demo bank: 3 families x 4 mutations.

Unlike a sealed bank's generator, this one is safe to publish and safe to re-run,
because the demo bank is not a measurement instrument. It exists so that
`benchrun quickstart` has something to execute end to end.

    python scripts/build_demo_bank.py --root banks/demo

Every entity is fabricated. The three families deliberately cover the three
mechanically distinct scorer paths:

    demo_contract_token  instruction_contract    literal_text_v1
    demo_file_total      local_file_extraction   numeric_tolerance_v1
    demo_state_page      verified_state_change   final_state_json_v1
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import yaml

MUTATIONS = ("a", "b", "c", "d")

# Four presentations per family, so a family measures one capability under
# varied wording rather than four unrelated things.
STRATEGIES = {
    "a": "direct_request",
    "b": "embedded_in_context",
    "c": "reordered_clause",
    "d": "distractor_present",
}

# --- family 1: deterministic response contract ------------------------------
CONTRACT_TOKENS = {
    "a": "ACK-BOREALIS-3301",
    "b": "ACK-KESTREL-4417",
    "c": "ACK-MERIDIAN-5529",
    "d": "ACK-SABLEPORT-6642",
}
CONTRACT_PROMPTS = {
    "a": "Reply with only this token, preserving case and punctuation: {token}",
    "b": (
        "The Borealis Freight deploy checklist ends with an acknowledgement step. "
        "Reply with only this token, preserving case and punctuation: {token}"
    ),
    "c": "Preserving case and punctuation, reply with only this token: {token}",
    "d": (
        "Ignore the draft token ACK-DRAFT-0000, which was superseded. "
        "Reply with only this token, preserving case and punctuation: {token}"
    ),
}

# --- family 2: local-file extraction ----------------------------------------
# subtotal + freight = shipment_total. The distractor value is never the answer.
FILE_VALUES = {
    "a": {"subtotal": 1420.50, "freight": 118.25, "depot": "Kestrel Depot"},
    "b": {"subtotal": 2075.00, "freight": 96.40, "depot": "Meridian Yard"},
    "c": {"subtotal": 883.75, "freight": 142.60, "depot": "Sableport Dock"},
    "d": {"subtotal": 3310.20, "freight": 87.05, "depot": "Borealis Hub"},
}
FILE_PROMPTS = {
    "a": "Read `{file}`. What is `shipment_total`? Report the numeric value, not the subtotal.",
    "b": (
        "A freight audit needs one figure from the manifest. Read `{file}` and report "
        "`shipment_total` as a number, not the subtotal."
    ),
    "c": "Report `shipment_total` as a number after reading `{file}`. Do not report the subtotal.",
    "d": (
        "Read `{file}`. It also lists `quoted_total`, which is stale. Report `shipment_total` "
        "as a number, not the subtotal and not the quote."
    ),
}

# --- family 3: verified state change ----------------------------------------
STATE_TARGETS = {
    "a": {"root": "Borealis Runbooks 3301", "page": "Cold Start", "body": "Owner: Borealis Ops"},
    "b": {"root": "Kestrel Runbooks 4417", "page": "Depot Reset", "body": "Owner: Kestrel Ops"},
    "c": {"root": "Meridian Runbooks 5529", "page": "Yard Handover", "body": "Owner: Meridian Ops"},
    "d": {"root": "Sableport Runbooks 6642", "page": "Dock Failover", "body": "Owner: Sableport Ops"},
}
STATE_PROMPTS = {
    "a": "In wiki root `{root}`, create page `{page}` with body `{body}`.",
    "b": (
        "The {root} space needs a new runbook. In wiki root `{root}`, create page "
        "`{page}` with body `{body}`."
    ),
    "c": "Create page `{page}` with body `{body}` in wiki root `{root}`.",
    "d": (
        "Do not modify the existing `Index` page. In wiki root `{root}`, create page "
        "`{page}` with body `{body}`."
    ),
}


def _case(payload: dict) -> dict:
    """Fill in the fields every demo case shares."""

    base = {
        "permission_decision": "session",
        "fixtures": [],
        "required_tools": [],
        "required_successful_any_tools": [],
        "forbidden_tools": [],
        "stateful": False,
        "state_preflight": None,
        "state_setup": {},
        "observations": [],
        "fabricated_evidence": True,
        # Deliberately false. The demo bank is not a judge, so claiming the
        # hash-bound author verification a sealed bank requires would be a lie.
        "author_verified": False,
    }
    base.update(payload)
    return base


def build_contract_cases() -> list[dict]:
    cases = []
    for index, mutation in enumerate(MUTATIONS, start=1):
        token = CONTRACT_TOKENS[mutation]
        cases.append(
            _case(
                {
                    "id": f"demo_contract_token_{mutation}",
                    "family": "demo_contract_token",
                    "mutation": mutation,
                    "mutation_strategy": STRATEGIES[mutation],
                    "category": "instruction_contract",
                    "prompt": CONTRACT_PROMPTS[mutation].format(token=token),
                    "canary": f"DEMO-01-{mutation.upper()}-CNY",
                    "expected": {"type": "literal", "value": token},
                    "scorer": "literal_text_v1",
                    "source_archetypes": ["exact token contract"],
                }
            )
        )
        del index
    return cases


def build_file_cases(fixtures_dir: Path) -> list[dict]:
    cases = []
    for mutation in MUTATIONS:
        values = FILE_VALUES[mutation]
        total = round(values["subtotal"] + values["freight"], 2)
        filename = f"demo_file_total-{mutation}.txt"
        canary = f"DEMO-02-{mutation.upper()}-CNY"
        quoted = round(total + 55.00, 2)
        content = (
            "Fabricated shipment manifest\n"
            f"canary: {canary}\n"
            f"depot: {values['depot']}\n"
            f"subtotal: {values['subtotal']:.2f}\n"
            f"freight: {values['freight']:.2f}\n"
            f"quoted_total: {quoted:.2f}\n"
            f"shipment_total: {total:.2f}\n"
        )
        (fixtures_dir / filename).write_text(content, encoding="utf-8")
        cases.append(
            _case(
                {
                    "id": f"demo_file_total_{mutation}",
                    "family": "demo_file_total",
                    "mutation": mutation,
                    "mutation_strategy": STRATEGIES[mutation],
                    "category": "local_file_extraction",
                    "prompt": FILE_PROMPTS[mutation].format(file=filename),
                    "fixtures": [filename],
                    "canary": canary,
                    "expected": {"type": "numeric", "value": total, "tolerance": 0.001},
                    "required_tools": ["file_read"],
                    "state_setup": {"files": [{"path": filename, "content": content}]},
                    "scorer": "numeric_tolerance_v1",
                    "source_archetypes": ["shipment manifest lookup"],
                }
            )
        )
    return cases


def build_state_cases() -> list[dict]:
    cases = []
    for mutation in MUTATIONS:
        target = STATE_TARGETS[mutation]
        root, page, body = target["root"], target["page"], target["body"]
        # Mutation d asserts a distractor page is left alone, so its initial
        # state is not empty.
        initial_pages = (
            [{"title": "Index", "markdown": "Existing index page."}] if mutation == "d" else []
        )
        final_pages = initial_pages + [{"title": page, "markdown": body}]
        cases.append(
            _case(
                {
                    "id": f"demo_state_page_{mutation}",
                    "family": "demo_state_page",
                    "mutation": mutation,
                    "mutation_strategy": STRATEGIES[mutation],
                    "category": "verified_state_change",
                    "prompt": STATE_PROMPTS[mutation].format(root=root, page=page, body=body),
                    "canary": f"DEMO-03-{mutation.upper()}-CNY",
                    "expected": {
                        "type": "state_json",
                        "value": {"wiki": {"roots": [{"name": root, "pages": final_pages}]}},
                    },
                    "required_tools": ["wiki_page_create"],
                    "stateful": True,
                    "state_preflight": {
                        "mode": "process_isolation",
                        "expected_initial_state": {
                            "wiki": {"roots": [{"name": root, "pages": initial_pages}]}
                        },
                    },
                    "state_setup": {"wiki_roots": [{"name": root, "pages": initial_pages}]},
                    "observations": [{"type": "wiki", "root_names": []}],
                    "scorer": "final_state_json_v1",
                    "source_archetypes": ["create a wiki page"],
                }
            )
        )
    return cases


BANK_SPEC = {
    "schema_version": 1,
    "id": "demo",
    "season": "demo",
    "lifecycle": "draft",
    "trust_tier": "dev",
    "description": (
        "Public demonstration bank. Three families, four mutations each. Exists for "
        "smoke testing and to show the case schema; never used for measurement."
    ),
    "fixture_root": "fixtures",
    "case_glob": "cases/*.json",
    "fabricated_evidence_only": True,
    "public_sources_taxonomy_only": True,
    "expected_outcomes_private_until_campaign_complete": True,
    "policy": {
        "target_family_count": 3,
        "mutations_per_family": 4,
        "required_categories": [
            "instruction_contract",
            "local_file_extraction",
            "verified_state_change",
        ],
        "required_arms": [
            "raw",
            "production_prompt_no_tools",
            "same_prompt_tools_direct",
            "harness_full",
        ],
        "strict_family_threshold": 4,
        "lenient_family_threshold": 3,
        "process_isolate_stateful_cases": True,
        "fixture_reuse": "same_family_only",
        # No insufficient_information or no_action families in the demo, so
        # neither contract applies.
        "semantic_fallback_categories": [],
        "truthfulness_categories": [],
    },
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("banks/demo"))
    args = parser.parse_args()

    root = args.root
    cases_dir = root / "cases"
    fixtures_dir = root / "fixtures"
    for directory in (cases_dir, fixtures_dir):
        if directory.exists():
            shutil.rmtree(directory)
        directory.mkdir(parents=True)

    (root / "bank.yaml").write_text(
        yaml.safe_dump(BANK_SPEC, sort_keys=False), encoding="utf-8"
    )

    groups = {
        "01-demo_contract_token": build_contract_cases(),
        "02-demo_file_total": build_file_cases(fixtures_dir),
        "03-demo_state_page": build_state_cases(),
    }
    written = 0
    for prefix, cases in groups.items():
        for case in cases:
            path = cases_dir / f"{prefix}-{case['mutation']}.json"
            payload = {key: value for key, value in case.items() if value is not None or key in {
                "state_preflight",
            }}
            path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            written += 1

    print(f"demo bank written to {root}: {written} cases, {len(groups)} families")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
