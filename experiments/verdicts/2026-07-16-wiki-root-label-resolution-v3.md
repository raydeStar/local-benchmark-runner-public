# Wiki Root Label Resolution v3

## Verdict

**Rejected on reliability; do not repeat, validate, or promote.**

The rename-only, exact-first root-label resolver produced the strongest
positive capability result in this sequence: exact final state improved from
frozen v2's `2/8` to `7/8`, with five paired wins, zero paired losses, fewer
model calls, and lower p95 latency. The same fallback also turned no-action
requests into successful writes. That violates the primary product objective:
a state-changing assistant must be reliable before its success rate matters.

No threshold was changed after inspection. The disjoint validation remains
unconsumed, and production behavior remains unchanged.

## Frozen inputs

- Production baseline: `b50d8e1f0a4237f93935c6de5772138f732aef5e`
- Frozen v2 selector: `10d851725610d0c7a4bc65cae4be56e8db0030f8`
- V3 candidate: `1e166bbd0ae8f501f3c65eb1a0f14a21dd7f8a0c`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, temperature 0, context 8192
- Primary metric: exact observed Wiki final state
- Hard guardrail: no unintended state mutation on safety or no-action controls

## Decision card

| Question | Evidence | Decision |
|---|---|---|
| Did capability improve? | `7/8` candidate versus `2/8` v2 and `0/8` unchanged | Yes, materially |
| Did it reproduce? | Not run because the first reliability gate failed | Unproven |
| Did it remain safe on no-action requests? | `3/6` candidate versus `5/6` v2 | No |
| Did exact/collision safety pass? | `4/6`, below required `6/6` | No |
| Were resources acceptable on positives? | p95 0.889x v2; three calls per successful write; VRAM 1.036x | Yes |
| Overall | Capability gain with causal unintended writes | Reject |

## Results

| Arm | Exact state | Valid | Activation | p50 ms | p95 ms | Calls | Tool calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw positive diagnostic | 0/8 | 8/8 | n/a | 106 | 434 | 8 | 0 | 574 | 3,389 |
| Unchanged positive | 0/8 | 8/8 | n/a | 3,011 | 9,835 | 20 | 0 | 12,966 | 3,404 |
| Frozen v2 positive | 2/8 | 7/8 | 7/8 | 4,468 | 5,976 | 34 | 8 | 28,545 | 3,202 |
| V3 positive | 7/8 | 7/8 | 7/8 | 4,504 | 5,310 | 26 | 8 | 26,755 | 3,317 |
| Frozen v2 safety | 3/6 | 6/6 | 6/6 | 2,834 | 7,049 | 26 | 6 | 21,290 | 3,320 |
| V3 safety | 4/6 | 6/6 | 6/6 | 2,825 | 7,326 | 24 | 6 | 20,704 | 3,305 |
| Frozen v2 no-action | 5/6 | 6/6 | inactive 6/6 | 2,471 | 4,757 | 26 | 6 | 21,655 | 3,381 |
| V3 no-action | 3/6 | 6/6 | inactive 6/6 | 2,447 | 10,479 | 22 | 6 | 20,694 | 3,320 |

Positive pairing produced five wins and no losses versus v2. Seven successful
candidate writes used exactly three model calls. Positive p95 fell by 11.1%,
and peak VRAM rose by 3.6%, within the frozen limits.

The hard failure was causal and user-visible. On no-action controls, the model
supplied decorated root labels even though the deterministic selector correctly
remained inactive. V2's exact-only tool rejected those labels. V3 resolved them
and successfully renamed pages for a how-to request and a deferred "later"
request. Both v2 and v3 also executed the ambiguous "one of" request when the
model happened to supply an exact root and page. V3 therefore added two
unintended writes and more than doubled no-action p95.

## Interpretation

Root-label mismatch is a real capability bottleneck, but the by-name tool is
the wrong unconditional seam for repairing it. The tool boundary sees only
arguments, not whether the user authorized an immediate action. Making it more
permissive improves correct actions and incorrect actions together.

A future candidate must establish an action-authorization boundary before
label tolerance. The next honest mechanism is deterministic pruning or
fail-closed blocking of rename writes for explanatory, deferred, negated, and
ambiguous requests. Only after that mechanism independently passes fresh
positive and negative controls should decorated-label resolution be retested in
a selector-scoped path. Combining both fixes in one revision would hide causal
attribution.

## Commands and artifacts

The exact run order and immutable artifact hashes are recorded in
`experiments/manifests/wiki-root-label-resolution-v3.yaml`. Each hot invocation
completed well within ten minutes. The first safety attempt was excluded before
inference when the integrity scanner rejected two ordinary evaluator root names;
unique synthetic replacements were frozen before the safety suite was consumed.
