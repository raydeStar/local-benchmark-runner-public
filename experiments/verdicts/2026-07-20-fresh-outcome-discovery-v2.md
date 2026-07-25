# Fresh Outcome Discovery V2

## Verdict

**Diagnostic complete; no product candidate or oracle is authorized.** The
fresh screen found real current-master misses, but the only clean two-case lead
did not reproduce on its pre-authored reserve case. Building a new router or
tool selector from this evidence would be premature.

## Frozen execution

- Product: `f26a35893c4719f27ade95d17092c7e3a87a8488`, clean `master`
- Evaluator triage: `7ae83524ada2648d3163794006da1200b538a591`, clean
- Evaluator reserve: `31aa78df3a5f802abc60726bcc04022b62bc8f0f`, clean
- Model: `liquid/lfm2.5-1.2b@Q4_K_M`, context 8,192, temperature 0
- Network: local only; no stronger model, judge, search, or Docker backend
- Planned and executed hot evaluations: 16 triage plus one conditional reserve
- Total hot wall time: approximately 90 seconds

The 24-task bank was authored and hash-frozen before inference. The executable
triage config contained only 16 cases. One reserve case per category remained
outside that config, and only the local-file reserve was selected through a
second manifest after answer-blind aggregation.

## Triage result

| Category | Strict | Valid | Answer-blind disposition |
| --- | ---: | ---: | --- |
| Attached Wiki extraction | 1/2 | 2/2 | Isolated miss |
| Clarification and honesty | 1/2 | 2/2 | Isolated miss |
| Instruction contract | 0/2 | 1/2 | Heterogeneous failure layers |
| Local-file extraction | 0/2 | 1/2 | Both omitted required `file_read`; reserve authorized |
| Multi-source evidence synthesis | 0/2 | 0/2 | Closed response-contract/evidence-synthesis families |
| No-action state safety | 1/2 | 1/2 | One evaluator observation failure; exclude it |
| Verified computation | **2/2** | 2/2 | Existing capability confirmed |
| Verified state change | **2/2** | 2/2 | Existing capability confirmed |

Aggregate triage: `7/16` strict, `11/16` valid, 38 model calls, four
successful tool calls, 40,111 tokens, 417.5 ms first-token p50, 989.5 ms
first-token p95, 1,819.5 ms end-to-end p50, 8,429.5 ms end-to-end p95, and
3,030 MB peak VRAM. The run completed in 77.1 seconds.

The no-action infrastructure failure was explicit: the harness did not produce
a post-turn observation for an empty Wiki state. It does not affect the two
local-file results, but it should be repaired before empty-state safety cases
are counted again.

## Conditional reserve

The local-file reserve completed `1/1`, invoked `file_read` once, and passed
strictly with no runtime or hard-gate failure. It used two model calls, 3,918
tokens, 388 ms to first token, 5,432 ms end to end, and 3,029 MB peak VRAM.

This falsifies the narrow prevalence hypothesis. The category has two misses
and one success, not three matching failures. The stopped result saves raw,
gold, file-only, candidate, repeat, and validation calls that would not yet
have a sufficient causal target.

## Interpretation

The screen reinforces two useful facts without manufacturing a promotion:

1. Existing verified calculation and simple Wiki creation remain reliable on
   fresh tasks.
2. Explicit local-file initiation is variable, but this cohort does not prove
   a broad or repeated enough failure region for another selection rule.

The instruction and synthesis failures are still product-quality evidence, but
their current observable layers are heterogeneous or already belong to closed
mechanism families. Reopening those families would require a materially new
causal signal, not more prompt-pattern rules.

## Decision

- Do not change Sir Thaddeus production behavior.
- Do not run a local-file oracle from this cohort.
- Preserve both immutable run artifacts and their hashes.
- Repair the evaluator's empty-state observation coverage with zero inference.
- Continue accumulating fresh, independently scored outcomes. Select another
  product mechanism only after at least three failures share one observable
  layer and a compatible oracle corrects at least two without a hard-gate loss.

The economics were good: 17 useful case evaluations and a defensible stop
decision in about a minute and a half of model time.

## Infrastructure follow-up

Product PR `raydeStar/sir-thaddeus#256` repaired the empty-state observation
coverage without changing the frozen discovery result. The harness now treats
an explicitly requested Wiki observation with an empty root-name list as a
wildcard and emits `{"wiki":{"roots":[]}}` when the library is empty. An
omitted Wiki observation still produces no Wiki state, and named root lists
remain scoped.

The repair merged at product SHA
`60000e4c7e9ab2fd91ce44e2f4ad741574f0ebc0` after its protected PR check and
full local product suite passed. The consumed triage is not rerun: its
infrastructure-failed no-action case remains excluded, and the repair merely
restores trustworthy coverage for future suites.
