# Deterministic Wiki State Prefetch v2 — Inconclusive After Evaluator Correction

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-deterministic-prefetch-v2.yaml`  
Current decision: inconclusive; the original rejection below is superseded

## Superseding correction

The validation fixture used `wiki_page_patch_unique` in two of twelve cases,
but production exposes `wiki_page_patch_selection`. Those cases therefore ran
without their required patch tool even though the final-state observer marked
the records valid. The 5/12 measurements remain immutable evidence, but the
validation cohort is not promotion-admissible and cannot support rejection.

The original six-case development cohort used the correct production tool and
remains valid: 13/18 candidate versus 4/18 unchanged. The exact candidate must
be revalidated prospectively using corrected fixtures and the new evaluator
tool-manifest preflight.

The remainder of this document records the original decision as made before
the infrastructure defect was discovered.

## Development

The prospectively repeated development cohort passed every frozen gate:

| Cohort | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged, pooled | 4/18 | 18/18 | 3,720 | 8,267.4 | 55 | 93,840 | 8,212 |
| Candidate, pooled | 13/18 | 18/18 | 2,396 | 8,776.75 | 51 | 79,190 | 8,210 |

Candidate runs scored 4/6, 4/6, and 5/6. Unchanged runs scored 1/6, 1/6,
and 2/6. Paired comparison was nine candidate wins, zero losses, and nine
unchanged outcomes. Deterministic prefetch p95 was 59.3 ms.

Historical v1 results were not counted toward these numbers.

## Untouched validation

`everyday_state_validation_12_v1` was frozen before the candidate was
reconstructed and was not run until the complete development gate passed.

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 0/12 | 12/12 | 2,823.5 | 6,783.95 | 38 | 66,512 | 8,198 |
| Candidate repeat 1 | 5/12 | 12/12 | 3,646.5 | 6,833.45 | 44 | 80,712 | 8,201 |
| Candidate repeat 2 | 5/12 | 12/12 | 3,807.5 | 6,275.5 | 48 | 89,588 | 8,198 |

Across both candidate repeats, paired comparison was ten wins, zero losses,
and fourteen unchanged outcomes. Prefetch p95 was 56.05 ms and maximum was 57
ms. No timeout, invalid observation, paired loss, or meaningful VRAM increase
occurred.

## Why it is rejected

The frozen validation gate required each candidate run to reach at least 8/12
and improve by at least 3/12 over unchanged. Both repeats improved by 5/12 but
reached only 5/12. Pooled candidate median latency was 1.31 times unchanged,
above the 1.25 limit. Candidate calls and tokens per case also increased.

Those gates were declared before the validation suite was run and are not
weakened after observing a favorable relative gain.

## What the result establishes

Read-only state discovery before mutation is a real generalized harness gain:
the same model went from zero validated completions to five on two untouched
runs, without sacrificing any task the unchanged harness completed. The
failure is that raw roots/tree payloads do not reliably guide the model to the
write in harder patch/delete cases and can provoke additional loops.

The next defensible mechanism is compact state projection: preserve the same
deterministic discovery and permission boundary, but inject a minimal typed
view containing only the identifiers, titles, versions, and content required
for a model-selected write. That is a new candidate. Validation v1 is consumed
and must not be used as its promotion holdout.
