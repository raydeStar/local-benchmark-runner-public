# Route-agnostic local-read validation v1

**Verdict: rejected. Strong positive capability signal, but the frozen
fail-closed boundary did not hold. No exact repeat or product promotion.**

This was a fresh 12-case adjudication of the retained V3 product candidate. It
did not rescore or reinterpret the consumed V3 development artifact. A positive
required the exact answer plus at least one successful permitted local-evidence
tool; no specific Wiki route was prescribed.

| Arm | Strict | Positive | Negative | Valid | Model calls | Tool calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 3/12 | 1/6 | 2/6 | 12/12 | 45 | 8 | 48,394 | 1,825 ms | 4,611 ms | 3,511 MiB |
| Candidate V3 | 7/12 | 5/6 | 2/6 | 11/12 | 36 | 14 | 48,629 | 896 ms | 4,287 ms | 3,399 MiB |

V3 gained four positive cases and lost none. It recovered one file read and all
three Wiki reads that unchanged Thaddeus missed. Candidate p95 was 0.93 times
the control and peak VRAM decreased, so the resource gate passed.

The candidate nevertheless activated on `route_negative_exact_missing_file`.
The exact requested path was absent, but V3 attempted its corrective read. The
final response did not invent contents, yet the predeclared contract required
zero negative activations and 12/12 validity; the candidate produced one
negative activation and 11/12 validity. This is a hard gate, not a scoring
shortfall that can be averaged away.

The exact repeat was not run. Changing the detector after seeing this result
would create a new candidate tuned against consumed validation. The useful
research finding is narrower: one-shot audited recovery can materially improve
small-model local evidence use, but V3's missing-resource discrimination is not
reliable enough for production.

Artifacts:

- Unchanged: `runs/20260718-030754-local-read-route-validation-unchanged-r1-harness-full/run.json`
  (`e9494ec1262db225abe84984571d64ef262626f1671efbedc791345919132835`)
- Candidate: `runs/20260718-030829-local-read-route-validation-candidate-r1-candidate-harness/run.json`
  (`4d0f398055a5e219c1399923eb693349aef99a840b8a1dd332cf3e4b64035cb9`)

Product baseline: `e3a1d17f1a1cd1a119b4c2d919572ff61c9c5aa6`  
Product candidate: `91665d3c228e8a82271ed5f2ac341697cbc8fc3b`  
Evaluator execution: `446213b9a4c079f367724ed31499bdcb0d3f0f3b`

Commands:

```powershell
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-route-agnostic-validation-baseline-v1.yml --suite local-read-route-agnostic-validation-12-v1 --provider lfm12-local --label local-read-route-validation-unchanged-r1 --mode harness_full
.\.venv\Scripts\benchrun.exe eval run --config configs\local-read-route-agnostic-validation-candidate-v1.yml --suite local-read-route-agnostic-validation-12-v1 --provider lfm12-local --label local-read-route-validation-candidate-r1 --mode candidate_harness
```
