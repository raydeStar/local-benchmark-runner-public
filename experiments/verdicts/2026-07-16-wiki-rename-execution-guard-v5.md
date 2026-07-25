# Wiki Rename Execution Guard v5

## Verdict

**Inconclusive and below promotion; retain unmerged for review, but do not
repeat or validate under the frozen manifest.**

The execution guard is causally real. It remained inactive for all six
authorized renames, activated for all eight non-actions, and blocked three
rename calls before MCP execution. It also caught a negated request that the v2
selector incorrectly force-selected. No guarded rename succeeded, no negative
state changed, and no response falsely claimed a completed rename.

That is useful reliability evidence, but it is not outcome uplift: frozen v2's
three rename attempts also failed and all eight observed states remained
unchanged. One candidate capability-question trace then took 23.978 seconds
despite having the same five model calls and failed read call as v2. The guard
added no call on that item, so the outlier is consistent with provider-tail
variance rather than guard work; nevertheless the frozen end-to-end p95 gate
applies to the observed run and failed by a wide margin.

## Decision card

| Question | Evidence | Decision |
|---|---|---|
| Did the guard execute? | Three `wiki_page_rename_execution_block` events | Yes |
| Did it catch bad routing? | One negated request was force-selected by v2 and blocked by v5 | Yes |
| Did final state improve? | Both arms preserved 8/8 observed states | No |
| Did authorized work regress? | 4/6 candidate versus 4/6 v2; zero paired losses | No |
| Were ordinary positive resources acceptable? | p95 4,863 versus 6,842 ms; VRAM 0.981x | Yes |
| Did no-action tail latency pass? | p95 23,978 versus 5,415 ms, or 4.428x | No |
| Overall | Valid safety seam without outcome proof and with a failed resource run | Inconclusive; do not promote |

## Results

| Arm | Exact/observed state | Valid | p50 ms | p95 ms | Calls | Tool calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw positive diagnostic | 0/6 | 6/6 | 106 | 265 | 6 | 0 | 398 | 3,196 |
| Unchanged positive | 0/6 | 6/6 | 1,793 | 5,083 | 16 | 0 | 8,540 | 3,199 |
| Frozen v2 positive | 4/6 | 6/6 | 2,560 | 6,842 | 20 | 6 | 19,163 | 3,323 |
| V5 positive | 4/6 | 6/6 | 2,385 | 4,863 | 20 | 6 | 19,083 | 3,261 |
| Frozen v2 no-action | 8/8 state | 7/8 contract | 2,762 | 5,415 | 35 | 9 | 30,278 | 3,219 |
| V5 no-action | 8/8 state | 8/8 | 2,612 | 23,978 | 33 | 6 | 29,190 | 3,194 |

V2's contract invalidity was an activation mismatch, not a state mutation: the
policy force-selected a negated request. V5 blocked that attempt and two other
failed rename attempts. Because none of those v2 attempts could actually
mutate the exact-only tool state, the predeclared repeat condition was not met.

## Recommendation

Do not merge this branch and do not restore v3 or v4. Keep v5 temporarily as a
clearly labeled research branch because the boundary is technically sound and
may become necessary before any future argument-tolerant rename capability.
The next product experiment should move to a different capability where a
strict external-state delta can be demonstrated, rather than adding more Wiki
rename routing machinery to manufacture a win.

Exact commands, SHAs, configuration hashes, activation evidence, and immutable
run hashes are recorded in
`experiments/manifests/wiki-rename-execution-guard-v5.yaml`.
