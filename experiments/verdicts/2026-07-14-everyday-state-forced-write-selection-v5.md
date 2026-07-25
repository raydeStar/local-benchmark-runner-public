# Broad Deterministic Wiki Write Selection v5 — Rejected

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-forced-write-selection-v5.yaml`  
Decision: reject broad activation; preserve the high-confidence operation signal

| Cohort | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Exact prefetch, pooled | 11/24 | 24/24 | 3,822 | 7,611.4 | 92 | 169,575 | 6,656 |
| Forced write, pooled | 14/24 | 24/24 | 3,497.5 | 5,641.85 | 96 | 180,922 | 6,673 |

The forced-write repeats scored 9/12 and 5/12; exact-prefetch controls scored
5/12 and 6/12. Paired outcomes were seven wins, four losses, and thirteen
unchanged. Prefetch p95 was 53.05 ms.

Broad forcing therefore failed repeatability, pooled-gain, losslessness, call,
and token gates. It passed end-to-end latency, application overhead, VRAM,
validity, permission, and safety gates. The untouched validation-v2 holdout was
not run.

The category evidence is still actionable without using item identities or
answers: explicit root creation improved from 0/4 under exact prefetch to 4/4
under forced selection, and specialized preservation-sensitive patch requests
remained reliable. Broader create-page, update, rename, and delete forcing was
unstable and accounted for regressions. A separate candidate may force only
the two high-confidence semantic contracts while leaving every other mutation
on exact-prefetch behavior.
