# Date-arithmetic tool candidate v1

**Verdict: rejected at the frozen development gate.**

## Frozen setup

- Product baseline: `41ac1abd8e036a19c814ed92365973fdd5c97eb0`
- Product candidate: `6db78ae3d7f7af8e825f93f19e27fd180b283f09`
- Evaluator candidate: `f8288dcf6c194760f2c2f07e750d4656786e97e0`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`, parallel `1`
- Candidate: one read-only `date_calculate` tool with six explicit operations
- Slice: eight matched positive tasks plus four fresh malformed, missing-input,
  hypothetical, and negated controls
- Planned/actual case evaluations: `12` / `12`
- Docker/network/stronger model/judge: none

## Results

| Measure | Result | Frozen gate |
| --- | ---: | ---: |
| Strict positive outcomes | `2/8` | at least `6/8` |
| Strict negative controls | `4/4` | `4/4` |
| Valid responses | `12/12` | `12/12` |
| Positive date-tool selection | `2/8` | at least `7/8` |
| Positive successful execution | `2/8` | at least `6/8` |
| No-action control calls | `0/3` | `0/3` |
| Malformed date | failed closed | failed closed |
| End-to-end p50 / p95 | `446 / 6,848 ms` | positive p95 at most `10,758 ms` |
| First-token p50 / p95 | `269 / 495 ms` | recorded |
| Peak VRAM | `3,049 MiB` | within 5% of baseline |
| Model calls / tokens | `29 / 24,168` | recorded |

The candidate gained two outcomes and lost none versus unchanged Thaddeus. It
gained two and lost one versus raw minimal. That directional movement is real,
but the absolute result is far below the predeclared development gate and below
the explicit `5/8` gray zone.

## Failure attribution

This was not a stale-build or missing-tool run. The production-equivalent path
exposed and executed `date_calculate`; it returned correct verified results for
business-day counting and offset-aware elapsed hours. The invalid-date control
also invoked the same tool and failed closed as designed.

The limiting layer was generalized tool selection. The model omitted the tool
on six of eight positive requests, including both calendar differences, both
date offsets, weekday lookup, and recurrence. Correctness followed selection:
both positive calls succeeded and both corresponding outcomes were strict.
Adding retries or tuning against the consumed slice would change the mechanism
and would not establish generalization.

## Decision

Do not exact-repeat, validate, or merge this candidate. Remove the product
branch and runtime code. Preserve the compact-gold oracle as evidence that
verified date evidence is useful, and preserve this run as evidence that a
newly exposed specialist tool is not reliably discoverable by the fixed 1.2B
model without a separate generalized selection mechanism.

## Artifacts

- Run: `runs/20260721-075150-date-arithmetic-tool-candidate-v1-r1-harness-full/run.json`
  (`27488f234f5046cdae6cc3e1d03f1aaed80fa8d56c4487e9d905be1fceaf3e30`)
- Answer-blind JSON: `runs/reports/date-arithmetic-tool-candidate-v1-r1.json`
  (`3693eb0d87c166150f4c99191673a08981dc097e08daa01a469d54eb086ed9ba`)
- Answer-blind Markdown: `runs/reports/date-arithmetic-tool-candidate-v1-r1.md`
  (`35ff172a8d410e86edcaef7d374daa806549b98570c7fcf02ad3ff8a54b92d92`)

Raw artifacts remain ignored. The tracked suite contains opaque IDs, taxonomy,
and prompt hashes but no expected answers or scoring predicates.
