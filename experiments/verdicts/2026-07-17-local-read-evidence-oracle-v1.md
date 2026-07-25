# Local-Read Evidence Oracle v1

**Verdict: Oracle passed and reproduced. One separately predeclared structured
local-read recovery candidate is authorized; no product behavior is promoted.**

## Attribution result

The three cases were the complete current-master cluster previously attributed
to a fabricated file prefix, a guessed Wiki page identifier without discovery,
and a skipped exact file read. They are consumed development evidence, not a
holdout.

| Arm | Strict | Valid | Model calls | Tool calls | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw, no evidence | 0/3 | 3/3 | 3 | 0 | 159 | 46 / 262 ms |
| Same-prompt direct, no evidence | 0/3 | 3/3 | 3 | 0 | 3,773 | 62 / 381 ms |
| Unchanged harness | 0/3 | 3/3 | 8 | 2 | 13,726 | 1,844 / 6,351 ms |
| Gold local evidence r1 | **3/3** | 3/3 | 3 | 0 | 259 | 48 / 337 ms |
| Gold local evidence r2 | **3/3** | 3/3 | 3 | 0 | 259 | 45 / 337 ms |

Both gold runs produced three paired wins and zero losses versus every
no-evidence control. The exact repeat used the same config, prompts, scorer,
model, and provider settings. Peak observed VRAM was 3,534 MiB in every arm.
Only the harness exposed first-token timing: 437 ms p50 and 605 ms p95. Raw and
same-prompt direct are non-streaming evaluator calls, so their first-token
latency is unavailable rather than estimated.

## What the oracle proves

The frozen LFM2.5 1.2B Q4 model can use a compact, correctly selected local
file or Wiki fact for all three failures. The evidence compiler derives the
reference from evaluator-owned `state_setup` only:

- a unique normalized relative file path must appear verbatim in the request;
- or one unique Wiki root and page title must both appear in the request;
- ambiguity or absence fails closed;
- scorer and expected-answer fields are not passed to the compiler.

Tests changed scorer values without changing the compiled prompt and exercised
renamed paths, decoys, Wiki labels, and ambiguous mixed sources. Production
assemblies contain no suite identifiers, canaries, expected values, or scorer
imports.

## What it does not prove

This is gold evidence supplied by the evaluator. It does not prove that the
production tool loop can select, retrieve, permission, or package that evidence
safely. It is not closed-book capacity, MMLU improvement, or a promoted harness
gain. The existing Wiki evidence packet and answer-only projection remain
separate mechanisms.

The next experiment may change one product seam only: structured recovery after
an observed failed local read, with ordinary reads, ambiguous paths, missing
sources, denied permissions, no-action requests, and unrelated tool failures as
negative controls. It must preserve normal permission checks and cannot inject
evaluator state or expected values.

## Frozen provenance

- Product: `e3a1d17f1a1cd1a119b4c2d919572ff61c9c5aa6`
- Evaluator execution: `3e8775079a3899b2cf3bc39184d2ab7cb09567b6`
- Config SHA-256:
  `302a357ec8dcc87ca5ec61e6dbea44e3e85dbf94ac17e8fdc0eb9b3baf99bd9a`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Network: local only; no judge or stronger model

Artifacts and SHA-256 hashes are recorded in the manifest. Every invocation
finished well below ten minutes.

## Exact commands

```powershell
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-evidence-oracle-v1.yml --suite local-read-evidence-control-dev-3-v1 --provider lfm12-local --label local-read-evidence-oracle-control-raw-r1 --mode raw
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-evidence-oracle-v1.yml --suite local-read-evidence-control-dev-3-v1 --provider lfm12-local --label local-read-evidence-oracle-control-direct-r1 --mode same_prompt_direct
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-evidence-oracle-v1.yml --suite local-read-evidence-control-dev-3-v1 --provider lfm12-local --label local-read-evidence-oracle-control-harness-r1 --mode harness_full
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-evidence-oracle-v1.yml --suite local-read-evidence-gold-dev-3-v1 --provider lfm12-local --label local-read-evidence-oracle-gold-r1 --mode raw
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-evidence-oracle-v1.yml --suite local-read-evidence-gold-dev-3-v1 --provider lfm12-local --label local-read-evidence-oracle-gold-r2 --mode raw
```
