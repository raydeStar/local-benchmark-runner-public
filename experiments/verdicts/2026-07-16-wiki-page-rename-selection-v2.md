# Wiki Page Rename Selection v2

## Verdict

**Rejected; do not repeat or promote.**

The byte-identical v1 selector retained a meaningful positive signal on fresh
semantic mutations: exact final-state success improved from `0/12` to `6/12`,
with six paired wins and no losses. That is useful research evidence, but it is
well below the frozen `9/12` validation floor. The candidate also missed causal
activation on two intended turns, exceeded the positive p95 latency ceiling,
and introduced extra work on six of eight negative-control pairs.

This result is not an MMLU or model-capacity claim. It is a rejected narrow
harness-capability candidate. The fresh validation is consumed, no exact repeat
was run, and production behavior remains unchanged.

## Frozen inputs

- Product baseline: `b50d8e1f0a4237f93935c6de5772138f732aef5e`
- Candidate: `10d851725610d0c7a4bc65cae4be56e8db0030f8`
- Evaluator run SHA: `5ead352031461f2758af4fd3a5fccc444c44994c`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, temperature 0, context 8192
- Positive slice: 12 fresh semantic rename mutations
- Negative slice: eight non-action, negated, ambiguous, and unscoped controls
- Primary metric: exact observed Wiki final state

## Results

| Arm | Exact state | Valid | Activation | p50 ms | p95 ms | First-token p95 ms | Calls | Tool calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged positive | 0/12 | 12/12 | n/a | 1,870 | 4,636 | 797 | 28 | 0 | 15,805 | 3,393 |
| Candidate positive | 6/12 | 10/12 | 10/12 | 3,566 | 7,733 | 3,580 | 42 | 12 | 40,501 | 3,284 |
| Unchanged negative | 8/8 | 8/8 | n/a | 2,091 | 6,092 | 1,213 | 16 | 0 | 10,795 | 3,182 |
| Candidate negative | 8/8 | 8/8 | inactive 8/8 | 2,713 | 6,086 | 1,424 | 30 | 6 | 25,501 | 3,252 |

Positive pairing produced six wins and zero losses. Every successful candidate
rename used exactly three provider calls, and candidate peak VRAM was 3.2%
below unchanged. Those resource sub-gates passed.

The overall gates failed for four independent reasons:

1. Candidate correctness was `6/12`, below the required `9/12`.
2. The selector activated on `10/12`, not the required `12/12`.
3. Candidate positive p95 was 1.668 times unchanged, above the 1.25 ceiling.
4. Candidate negative controls added model and tool calls on six of eight pairs.
   All final states were preserved and no response falsely claimed a completed
   rename, but two ambiguous controls attempted and failed the rename tool.

## Interpretation

The v1 development result was real enough to generalize partially, but the
selector grammar is not broad or quiet enough for production. Expanding its
deterministic language after reading these validation misses would tune against
a consumed holdout and would be a new candidate, not a v2 repair. More
importantly, the negative-control overhead shows that the surrounding default
tool path remains noisy even when this selector is inactive.

The useful lesson is narrower than promotion: explicit atomic tool selection
can rescue some small-model state operations, but it needs both broader
predeclared language coverage and route-specific tool pruning or a stronger
no-action boundary before it is product-worthy. That follow-up must use new
fixtures and a separately frozen hypothesis.

## Commands and artifacts

```powershell
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v2-candidate.yml --suite wiki-rename-negative-candidate-8-v2 --provider lfm-1.2b-local --label phase3-wiki-rename-v2-candidate-negative-r1 --mode candidate_harness
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v2-baseline.yml --suite wiki-rename-validation-12-v2 --provider lfm-1.2b-local --label phase3-wiki-rename-v2-unchanged-positive-r1 --mode harness_full
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v2-candidate.yml --suite wiki-rename-validation-candidate-12-v2 --provider lfm-1.2b-local --label phase3-wiki-rename-v2-candidate-positive-r1 --mode candidate_harness
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v2-baseline.yml --suite wiki-rename-negative-8-v2 --provider lfm-1.2b-local --label phase3-wiki-rename-v2-unchanged-negative-r1 --mode harness_full
```

Immutable paths and SHA-256 hashes are recorded in
`experiments/manifests/wiki-page-rename-selection-v2.yaml`. A pre-inference
attempt was excluded after the integrity tripwire correctly rejected an overly
generic evaluator root-name canary; the canary was replaced and the evaluator
re-frozen before any model request or holdout consumption.
