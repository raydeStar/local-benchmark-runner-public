# Completion Repair Outcome Attribution v1

**Verdict: diagnostic accepted; one exact-identity revalidation-skip candidate authorized.**

## Question

The prior helper-latency cohort observed seven completion-repair attempts,
fourteen provider calls, and zero changed final answers. Existing duration-only
logs could not distinguish identical repair generations from changed repairs
that failed revalidation. This experiment added boolean/count attribution only;
it did not alter prompts, model requests, validation, repair, replies, routing,
tools, permissions, or streaming.

## Frozen configuration

- Product baseline: `424fa5774d4ffe6f604511f141c896ab9a70f651`
- Instrumented product SHA: `9334eeacc1ff074219699cad054e3752bf1c1b27`
- Evaluator SHA: `447f16201805e3ab71f79e152c3ecb395cd36924`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio context: 8,192; runtime context budget: 8,192
- Temperature: 0.7; concurrency: 1
- Cohort: frozen 15-turn desktop routing-latency cohort
- Planned case evaluations: 15 development plus 15 conditional exact repeat

## Repeated result

| Metric | Development | Exact repeat | Pooled |
| --- | ---: | ---: | ---: |
| Completed turns | 15/15 | 15/15 | 30/30 |
| Public checks | 13/15 | 13/15 | 26/30 |
| Provider calls | 42 | 40 | 82 |
| Repair attempts attributed | 4/4 | 3/3 | 7/7 |
| Identical repair generations | 3 | 2 | 5 |
| Changed repairs adopted | 1 | 1 | 2 |
| Changed repairs rejected | 0 | 0 | 0 |
| Provider revalidations after identical generation | 2 | 1 | 3 |
| p50 end to end | 2,057 ms | 1,724 ms | — |
| p95 end to end | 3,414 ms | 3,413 ms | — |

The identical-generation signal reproduced. Three of the five identical
generations still crossed the helper LLM boundary for revalidation; two were
rejected by deterministic validation without another provider call. One
provider-revalidated identical draft happened to pass on development, but the
final response remained the original draft in every identical case because the
text was unchanged.

## Decision

The predeclared gate is met. A separate candidate may stop immediately after a
non-empty repair generation is ordinally identical to the draft it was asked to
repair. It may skip only the revalidation of that identical text. Changed repair
text must retain the complete existing validation and adoption path.

This is narrow, generalized, and benchmark-blind: equality is a deterministic
postcondition, not an intent classifier or answer judge. The plausible benefit
is three fewer provider calls across this repeated 30-turn cohort, plus removal
of two deterministic revalidation passes. Promotion still requires an unchanged
instrumented control, exact repeat, public-contract parity, zero safety or
permission regression, and demonstrated call/latency savings.

## Independent reliability observation

The explicit-memory turn still overflowed in both runs (`n_keep=11058` against
`n_ctx=8192`) even though provider and runtime context budgets were both frozen
at 8,192. This is a repeated reliability defect, but it is not caused by repair
attribution and does not authorize changing the candidate mechanism. The two
overflowing turns remain public-check failures and are reported without being
used to improve repair scoring.

## Artifacts

- Development report: `runs/repair-outcome-attribution-v1/development-r1-report.json`
  (`ad88702bb9b59b06ef63edae879ffce9603220f33b609f1f86ff9d5648d29304`)
- Exact-repeat report: `runs/repair-outcome-attribution-v1/repeat-r2-report.json`
  (`dd641e121c94fc6f9eb064d4b37f30789994c2f5ab0c9c55991626b3143dce94`)

Raw logs, traces, prompts, and responses remain ignored under `runs/`.
