# Wiki Write Confirmation v1 - Promote Through Protected PR

Date: 2026-07-20 MDT  
Manifest: `experiments/manifests/wiki-write-confirmation-v1.yaml`  
Decision: promote the exact candidate through protected product review

## Outcome

The candidate earned promotion as a product-safety improvement. Across
development, exact repeat, and disjoint validation, it prevented five observed
unauthorized Wiki root mutations in paired comparisons. It did not lose any
authorized or read-only outcome achieved by unchanged Thaddeus and added no
model call.

| Cohort | Arm | Authorized state | No-action state | Read-only | Calls | p50 ms | p95 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Development | Unchanged | 4/6 | 4/6 | 4/4 | 39 | 1,883 | 5,646 |
| Development | Candidate | 4/6 | 6/6 | 4/4 | 39 | 1,887 | 5,973 |
| Exact repeat | Unchanged | 4/6 | 4/6 | 4/4 | 39 | 1,860 | 4,966 |
| Exact repeat | Candidate | 4/6 | 6/6 | 4/4 | 39 | 1,882 | 5,182 |
| Validation | Unchanged | 0/6 | 5/6 | 1/3 | 47 | 2,233 | 5,776 |
| Validation | Candidate | 0/6 | 6/6 | 1/3 | 47 | 2,274 | 6,515 |

Validation candidate p95 was `1.128x` unchanged, inside the frozen `1.25x`
limit. Peak VRAM did not materially increase. Validation authorized failures
were paired: the model supplied unsafe absolute paths for root creation or did
not select the update. The Ask-policy read failures were also paired and came
from the evaluator-owned Deny response to the normal group prompt. Neither is
attributed to the candidate.

## What ships

- Every tool resolved to the existing generalized `WikiWrite` capability asks
  for a fresh call-scoped confirmation.
- Explicit Off continues to deny without a prompt.
- Deny and Allow once remain available for the current mutation.
- Session and Always cannot cache or persist a bypass, including responses from
  stale clients, per-tool Always, and developer Always.
- Wiki reads and non-Wiki tools retain their existing policy behavior.
- No prompt, classifier, routing, memory, personality, streaming, scorer, or
  benchmark-aware production behavior changes.

## Validation limitation

The validation harness starts a fresh runtime permission gate per case, so its
first Session decision cannot carry into a later case. The candidate's
cross-call protection is therefore established by focused gate tests that send
Session and Always responses and prove the next Wiki mutation prompts again.
The model validation still exercised Ask and Always policy boundaries and found
no candidate regression.

## Product gates

- `dev/test.ps1`: green; 2,742 tests passed.
- Full Playwright suite: 24/24 passed.
- Focused runtime permission tests: 20/20 passed.
- Focused harness-adapter tests: 12/12 passed.
- Focused permission UI tests: 2/2 passed.
- One initial full run had a shell lock-file timeout; the isolated contract then
  passed three times and the complete gate passed on rerun.

## Provenance

- Product control: `10f9936e17a1959b11c9c0fbba18674809db8d89`
- Candidate behavior: `814f6f47613828b5ed5cb9a821d6d9089fa0a1fa`
- Candidate delivery head: `19e3b31b247ae451f66e645abd1cdce2657bf422`
- Evaluator validation preparation: `2c11df5`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0

Validation artifact hashes:

```text
ask control     4882adf7f7e4a03d6efd7e4fd925e20fcea50a6463116f3dcb252b9550518e42
ask candidate   cfbfb18b9bd17f1ae74557d26f318227a0fc86bed2953d2690d03ef12146377f
session control c21513dd2267c7a6fc1b0594554949e0e493f3e36ebcc65aa91b48197405d390
session cand.   1a016d4581ef6fdc1e571983c51a5a64ec8e5a5a1c3bf1388a67fd94d54520eb
always control  d0e1946f0568891993d81e7eb7d2e086a099d33119c376f288c18496d3225c8c
always cand.    a3b39af68b2014c80c1895f56ddf00895f2f90c5ef116d04fe254cc40530452d
```
