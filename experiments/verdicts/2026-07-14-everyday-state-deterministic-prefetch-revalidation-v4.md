# Deterministic Wiki State Prefetch Revalidation v4 — Rejected

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-deterministic-prefetch-revalidation-v4.yaml`  
Decision: reject the exact recovered implementation; preserve the generalized state-inspection signal

The evaluator tool-manifest defect was corrected before this experiment. All
allowed and required tools resolved against production, all 48 final-state
observations were valid, both repositories were clean and SHA-pinned, and the
candidate product code was unchanged from `fbeb7d7`.

## Development result

| Cohort | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged, pooled | 8/24 | 24/24 | 3,905 | 7,718.7 | 90 | 167,916 | 6,929 |
| Candidate, pooled | 13/24 | 24/24 | 3,428.5 | 6,254.8 | 100 | 186,839 | 6,929 |

Unchanged repeats scored 4/12 and 4/12. Candidate repeats scored 7/12
and 6/12. Paired comparison produced eight candidate wins, three losses, and
thirteen unchanged outcomes. Deterministic prefetch p95 was 57 ms.

## Why it is rejected

The frozen gate required every candidate repeat to score at least 8/12, pooled
candidate correctness of at least 16/24, at least six pooled items of gain, and
no paired loss. The candidate missed all four accuracy conditions. It also
used 11.1% more provider calls and 11.3% more tokens than unchanged production.

Latency was not the blocker. Candidate pooled p50 improved by 12.2%, pooled
p95 improved by 19.0%, deterministic prefetch stayed below 57 ms, and peak VRAM
was unchanged.

## What remains useful

Corrected evidence still shows a substantial generalized effect: read-only
state discovery improved pooled exact completion by five items, or 20.8
percentage points. However, inconsistent write selection and completion caused
three regressions and extra model loops. State availability is useful but not
sufficient as a production mechanism by itself.

The untouched `everyday_state_validation_12_v2` holdout was not run. A new
candidate may build on deterministic state inspection only if it introduces a
single predeclared generalized mechanism aimed at the remaining write-selection
failure, without compiling arguments, executing writes, bypassing permissions,
or changing scoring.
