# Local-read failure recovery v2

**Verdict: rejected at development; routing was correct but recovery execution
did not improve either target outcome.**

V2 distinguished path-scope mismatch and explicit Wiki not-found envelopes
from genuine permission denial. It activated on exactly the two predeclared
positives, stayed inactive on the other eight cases, and preserved 10/10 valid
diagnostics. That was necessary but not sufficient.

| Arm | Strict | Valid | Activations | Model calls | Tool calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 0/10 | 10/10 | n/a | 36 | 3 | 30,124 | 1,678 ms | 2,849 ms | 3,513 MiB |
| Candidate V2 | 0/10 | 10/10 | 2 positive, 0 negative | 38 | 5 | 31,554 | 1,465.5 ms | 4,832 ms | 3,512 MiB |

## Why it failed

- After the file activation, forcing `file_read` and adding guidance did not
  bind the arguments. The model repeated `local/files/velora-brief.txt` rather
  than using the explicit `records/velora-brief.txt` path.
- After the Wiki activation, the model emitted no `wiki_search` call and the
  turn ended with an empty response.

This isolates the next bottleneck: the route is now observable and safe, but a
1.2B model is not a dependable argument constructor for the corrective call.
Any successor must be a new candidate. The most direct generalized test is to
execute the already-authorized, deterministic recovery call through the same
permission, audit, tool, and sanitization boundary, then return its tool result
to the normal model synthesis loop.

Artifact:
`runs/20260718-024759-local-read-recovery-v2-dev-r1-candidate-candidate-harness/run.json`

Product baseline: `e3a1d17f1a1cd1a119b4c2d919572ff61c9c5aa6`  
Product candidate: `1f4bf8ca2f9b76f64011cefd346660da840cbc4d`  
Evaluator execution: `edb6222`
