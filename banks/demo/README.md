# `demo` — the smoke-test bank

**This bank is not a measurement instrument. Do not report numbers from it.**

`sealed: false`. It has no sealed manifest, it has never judged a model, and it
never will. It exists for two reasons:

1. So `benchrun quickstart` has something to execute end to end, which means you
   can check that the framework actually runs before you trust anything it says.
2. So you can read a real case file and see the schema — prompt, fixtures,
   canary, expected outcome, scorer, tool contract, state contract — without
   needing access to a private bank.

With **3 families** it has no statistical power at all. Three families cannot
detect anything; a sealed bank uses 25 and that is already marginal (see
`docs/LIMITATIONS.md`). Treat every number this bank produces as "the pipeline
executed", never as "the model is this good".

## Run it

Against any OpenAI-compatible endpoint — LM Studio, llama.cpp's server, vLLM,
Ollama's OpenAI shim, or a hosted endpoint:

```bash
benchrun quickstart --bank banks/demo --base-url http://127.0.0.1:1234/v1 --model your-model-id
```

You get a family-clustered report: per family, how many mutations passed,
whether the family completed strictly (all 4) or leniently (3 of 4), and any
infrastructure failures listed separately from wrong answers.

Validate it without running anything:

```bash
benchrun bank validate banks/demo
```

## What is in it

3 families × 4 mutations = 12 cases, chosen to cover the three mechanically
distinct scorer paths:

| Family | Category | Scorer | What it checks |
|---|---|---|---|
| `demo_contract_token` | `instruction_contract` | `literal_text_v1` | A deterministic response contract: reply with exactly one token, nothing else |
| `demo_file_total` | `local_file_extraction` | `numeric_tolerance_v1` | A local-file extraction: read a fabricated manifest and report `shipment_total` |
| `demo_state_page` | `verified_state_change` | `final_state_json_v1` | A verified state change: create a wiki page, confirmed by observing final state |

The four mutations per family vary presentation, not capability:
`direct_request`, `embedded_in_context`, `reordered_clause`,
`distractor_present`. That is what makes a family a single unit of analysis
rather than four unrelated cases.

Two things worth noticing when you run it:

- **The `raw` arm cannot pass `demo_file_total` or `demo_state_page`, even if the
  model somehow emits the right number.** Those cases require a successful
  `file_read` / `wiki_page_create`, and the raw arm has no tools. A correct-looking
  answer with no evidence behind it does not count. This is the whole point of the
  four-arm design.
- **`demo_state_page` is scored on observed final state**, not on the model saying
  it succeeded. Mutation `d` starts with an existing `Index` page that must be
  left alone.

## Fabricated entities

Every entity here is invented: Borealis Freight, Kestrel Depot, Meridian Yard,
Sableport Dock, and their manifests and runbooks. Same rule as a sealed bank —
if a case asked about something real, a correct answer would no longer
distinguish reading the evidence from recalling it from pretraining. The bank
spec asserts `fabricated_evidence_only: true`.

Each case also carries a canary (`DEMO-01-A-CNY` and similar) which appears in
the fixture but never in the prompt or the expected answer, so it is only
reachable by actually reading the file. In a sealed bank canaries are the
contamination tripwire; here they exist so the demo matches the real schema.
These particular strings are public and worthless as tripwires — that is fine,
because this bank is not guarding anything.

## Regenerating

```bash
python scripts/build_demo_bank.py --root banks/demo
```

Safe to re-run: the demo bank is not sealed, so there is no seal to invalidate.
Doing this to a sealed bank would be a serious mistake, which is why sealed banks
are protected by `benchrun release guard-commit` and their generators are not
published.
