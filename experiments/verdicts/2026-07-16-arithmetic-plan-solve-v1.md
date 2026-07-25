# Arithmetic Plan-and-Solve V1 verdict

**Verdict: rejected.**

The compact, one-pass Plan-and-Solve-style scaffold did not improve strict LFM
1.2B correctness on a fresh ten-item arithmetic slice:

| Arm | Strict | Paired vs unchanged | Model calls | Tokens | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|
| Raw | 0/10 | - | 10 | 1,277 | 62 ms | 170 ms |
| Unchanged | 4/10 | - | 20 | 15,471 | 1,041 ms | 6,084 ms |
| Scaffold | 4/10 | 1-1-8 | 20 | 20,965 | 2,884 ms | 12,193 ms |

The scaffold added no model calls, but induced substantially longer output and
tail latency. It missed both accuracy and resource gates. Do not repeat, run a
Qwen transfer, or touch holdouts. Delete the product branch after preserving
this evaluator ledger.

This result does not invalidate Plan-and-Solve generally; it shows that this
compact prompt composition did not help the fixed LFM/product configuration.
The next and final candidate in the current three-failure window should target
the observed LFM chat-template role mismatch in retained V1 rather than add
another reasoning prompt.
