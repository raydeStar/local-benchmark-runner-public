# Local-read failure recovery v1

**Verdict: rejected at development; exact repeat and validation were not run.**

V1 added one fail-closed recovery instruction after an observed failed local
file or Wiki read. The candidate produced zero activations and zero paired wins
over unchanged Thaddeus on the frozen ten-item development slice.

| Arm | Strict | Valid | Model calls | Tool calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw | 5/10 | 10/10 | 10 | 0 | 513 | 30.5 ms | 368 ms | 3,513 MiB |
| Same-prompt direct | 0/10 | 10/10 | 10 | 0 | 12,182 | 107 ms | 416 ms | 3,513 MiB |
| Unchanged Thaddeus | 0/10 | 10/10 | 36 | 3 | 30,124 | 1,678 ms | 2,849 ms | 3,513 MiB |
| Candidate V1 | 0/10 | 8/10 | 34 | 4 | 30,121 | 1,084 ms | 6,666 ms | 3,513 MiB |

The two candidate-invalid cases are the intended positives: activation telemetry
remained inactive when the manifest required activation. The ordinary outputs
were still captured and neither became correct.

## Why it failed

- The model fabricated `local/files/` before the explicit relative file path.
  The file boundary returned an outside-allowed-folders failure. V1 deliberately
  grouped that text with permission denials, so it refused to retry the exact
  public path.
- `wiki_page_read` returned an explicit `ok:false` not-found envelope. The
  shared tool-loop outcome remained nominally successful because the envelope
  had `message` rather than an `error` property, so V1 never evaluated it.

These are generalized failure-envelope distinctions, not benchmark answer
knowledge. A material V2 may recognize them while still failing closed on true
user denial, policy denial, unsafe paths, ambiguity, absent discovery tools,
and unrelated failures. V1 itself must not be rerun as if modified.

## Artifacts

- Raw: `runs/20260718-024058-local-read-recovery-dev-r1-raw-raw/run.json`
- Same-prompt direct: `runs/20260718-024109-local-read-recovery-dev-r1-direct-same-prompt-direct/run.json`
- Unchanged: `runs/20260718-024122-local-read-recovery-dev-r1-unchanged-harness-full/run.json`
- Candidate: `runs/20260718-024156-local-read-recovery-dev-r1-candidate-candidate-harness/run.json`

Product baseline: `e3a1d17f1a1cd1a119b4c2d919572ff61c9c5aa6`  
Product candidate: `544aa59ca2301e65ae3cdc3b397cbed30830a6a2`  
Evaluator execution: `4536e23454911f9dbddb262146dfb45f443cbca7`
