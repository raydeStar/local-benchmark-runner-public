# High-Confidence Wiki Write Selection v6 — Rejected

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-high-confidence-write-v6.yaml`  
Decision: reject and pause after the third consecutive valid candidate miss

| Cohort | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Exact prefetch, pooled | 12/24 | 24/24 | 3,501.5 | 8,092.05 | 91 | 166,907 | 6,659 |
| High-confidence candidate, pooled | 15/24 | 24/24 | 3,526 | 6,605.85 | 93 | 176,810 | 6,678 |

Candidate repeats scored 8/12 and 7/12; controls scored 6/12 and 6/12.
Paired outcomes were six wins, three losses, and fifteen unchanged. Prefetch
p95 was 55.05 ms.

The quality-first resource contract passed: p50 increased 0.7%, p95 decreased
18.4%, calls increased 2.2%, tokens increased 5.9%, and peak VRAM increased
0.3%. The rejection is entirely about quality and repeatability. The second
repeat missed the absolute floor, pooled gain was 3/24 rather than 4/24, and
three paired losses occurred.

Root creation was the clearest positive result: both root tasks passed in both
candidate repeats and failed in both paired controls, a 0/4 to 4/4 shift.
Preservation-sensitive patching was not perfectly repeatable, and unforced
operations still varied enough to prevent a lossless result.

The untouched `everyday_state_validation_12_v2` holdout was never run. Product
candidate code must be deleted. The campaign pauses after three valid
rejections: exact prefetch revalidation v4, broad forced selection v5, and
high-confidence selection v6. A future program should first improve inference
stability or adopt a statistical promotion design that distinguishes
out-of-activation model variance from causal regressions without weakening the
strict final-state objective.
