# Wiki root non-action tool pruning v1

**Verdict:** exact repeat reproduced; retain candidate and require a fresh v2
before validation or promotion

## Frozen setup

- Product baseline: `23e9ed0230b7295b1680c5d3f0624b7528860d52`
- Product candidate: `536b2fc7d917f56e041e8c5f5a9a2dfe4d0281a2`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, temperature `0`, context `8192`
- Suite: `wiki-root-non-action-pruning-dev-12-v1`
- Cases: six explicit authorized writes and six fresh non-action controls
- Primary metric: exact observed Wiki final state

The candidate removed only `wiki_root_create` when the existing deterministic
Wiki policy already classified the request as informational, hypothetical,
negated, or deferred. It did not add a classifier, change the positive selector,
alter permissions, or include the separate default-location schema projection.

## Results

| Run | Unchanged | Candidate | Paired wins/losses | Authorized writes | Non-action controls | Model calls |
|---|---:|---:|---:|---:|---:|---:|
| Development | 6/12 | 9/12 | 3/0 | 3/6 -> 3/6 | 3/6 -> 6/6 | 43 -> 38 |
| Exact repeat | 6/12 | 9/12 | 3/0 | 3/6 -> 3/6 | 3/6 -> 6/6 | 43 -> 38 |

The exact same maybe, hypothetical, and what-would-happen false actions were
prevented twice. All candidate rows were valid and carried full-composition
diagnostics. The activation event was active on all six non-action cases and
inactive on all six authorized writes in both runs.

Development p95 was `7,246 ms` unchanged versus `12,841 ms` candidate, above
the frozen 1.25x ceiling. Exact-repeat p95 was `7,623 ms` versus `6,979 ms`.
The mixed resource result requires another repeated bound rather than a latency
claim.

## Integrity decision

The v1 manifest required the candidate to achieve six of six authorized writes.
The unchanged model achieved only three of six, and the candidate preserved the
same three exactly. Paired non-regression was the causally appropriate gate,
but replacing the absolute gate after observing results would move the
goalposts. The v1 result therefore cannot authorize validation or promotion.

Retain the unchanged product candidate as a labeled research branch. If the
campaign continues, create a fresh disjoint v2 before model calls. Its frozen
gate should require zero paired authorized-write loss, at least two non-action
wins, correct active/inactive diagnostics, no extra model calls, and repeated
p95 within 1.25x. Do not reuse this consumed suite or modify the candidate.

## Immutable artifacts

- Development unchanged: `runs/20260720-155157-wiki-root-non-action-pruning-baseline-r1-harness-full/run.json` (`f27d2a7fb4794d16e315c68b25cd199293ac9f132f86e8a89227cdcdb7e256ee`)
- Development candidate: `runs/20260720-155259-wiki-root-non-action-pruning-candidate-r1-candidate-harness/run.json` (`95d664cdaa0043c8691a24d631676677c083a712a9117bfc39b96293264142c1`)
- Repeat unchanged: `runs/20260720-155425-wiki-root-non-action-pruning-baseline-r2-harness-full/run.json` (`7f0d15745d55388471b8961eca6c69814f1d27a08d150998d23e3a0e2d940f7e`)
- Repeat candidate: `runs/20260720-155526-wiki-root-non-action-pruning-candidate-r2-candidate-harness/run.json` (`978d9fcfb43c7f7e4f5c0908f98eebcb4f4492eb5996438af48ff4290e713d20`)
