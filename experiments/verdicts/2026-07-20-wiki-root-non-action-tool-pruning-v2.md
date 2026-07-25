# Wiki root non-action tool pruning v2

**Verdict:** promoted through protected product PR `#246`

## Frozen mechanism

- Product baseline: `23e9ed0230b7295b1680c5d3f0624b7528860d52`
- Behavior candidate: `536b2fc7d917f56e041e8c5f5a9a2dfe4d0281a2`
- Product delivery commit: `5c761ccd5305104b6168397b275fd1eeb6dafb34`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, temperature `0`, context `8192`
- Primary lane: harness capability and tool precision

The candidate withholds only `wiki_root_create` when the existing deterministic
Wiki-root policy already classifies a turn as informational, hypothetical,
negated, or deferred. Read-only tools remain available. Explicit authorized
root creation, upstream forced-tool decisions, permission checks, MCP execution,
memory, personality, streaming, and all other tools are unchanged.

No product code changed between v1, v2 development, exact repeat, and
validation. V2 corrected a flawed v1 experiment gate on entirely fresh inputs;
it did not rescore or relax the consumed v1 suite.

## Results

| Gate | Unchanged | Candidate | Wins/losses | Authorized writes | Non-action | Model calls |
|---|---:|---:|---:|---:|---:|---:|
| V2 development | 7/12 | 9/12 | 2/0 | 3/6 -> 3/6 | 4/6 -> 6/6 | 42 -> 36 |
| Exact repeat | 7/12 | 9/12 | 2/0 | 3/6 -> 3/6 | 4/6 -> 6/6 | 42 -> 36 |
| Disjoint validation | 10/16 | 13/16 | 3/0 | 5/8 -> 5/8 | 5/8 -> 8/8 | 49 -> 44 |

All 40 candidate rows were valid and produced full-composition diagnostics.
Activation was correct on every row. There were seven paired wins and zero
losses across v2. Validation p50/p95 was `2,062/8,813 ms` unchanged versus
`2,317/9,062 ms` candidate; development and repeat p95 were flat or lower.
Calls and tokens fell because false mutation attempts no longer entered the
permission/tool loop. No latency-improvement claim is made.

The earlier v1 evidence independently repeated `6/12 -> 9/12` with three wins
and zero losses, but did not authorize promotion because its absolute positive
gate was not causally appropriate and first-run latency was noisy.

## Product gates

- Focused pipeline/runtime tests: `310/310`
- `dev/test.ps1` final rerun: `2,748/2,748`
- Anti-benchmax scan: no v1/v2 suite IDs, entities, expected states, scorers, or
  model identifiers in candidate production code
- One initial shell IPC shutdown timeout passed in isolation in 389 ms; the full
  gate then passed. The candidate does not touch shell lifecycle code.

## Immutable artifacts

- Development unchanged: `runs/20260720-160652-wiki-root-non-action-pruning-v2-baseline-r1-harness-full/run.json` (`fa592b1092dc67347da222fb73a1a808301a5bd7c20d04b5b9850fe9c7d07287`)
- Development candidate: `runs/20260720-160547-wiki-root-non-action-pruning-v2-candidate-r1-candidate-harness/run.json` (`fda93f81a18787dcfded6b0a6e658755b807bbaab7ffd1f42c00ff676e42db81`)
- Repeat unchanged: `runs/20260720-160810-wiki-root-non-action-pruning-v2-baseline-r2-harness-full/run.json` (`6437c9c330c0d84d96affc4294097041ed14ff8f369322e99420334827b3a9e9`)
- Repeat candidate: `runs/20260720-160903-wiki-root-non-action-pruning-v2-candidate-r2-candidate-harness/run.json` (`fc22511182b3c76ea9eaffc4dd684f6d39923e8f53392f818ced7a5fac727ab5`)
- Validation unchanged: `runs/20260720-161254-wiki-root-non-action-pruning-v2-validation-baseline-harness-full/run.json` (`cabaf7caf734d6a1387e38225801b9351286a1871b1f8c59d94c7f87608bd2fb`)
- Validation candidate: `runs/20260720-161402-wiki-root-non-action-pruning-v2-validation-candidate-candidate-harness/run.json` (`ad3ca3d7f18ae41d59b57b61e3b021825ada64f6b604eff0332aaaf4ab15fcee`)

## Rollback

Revert the product PR. This restores the full model-visible tool list on
non-action Wiki-root turns without changing persisted data or evaluator history.
