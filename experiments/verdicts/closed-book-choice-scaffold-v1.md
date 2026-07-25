# Closed-book choice scaffold v1 — rejected

## Decision

Reject after the first `mmlu-dev-20-v1` development run. The candidate tied
unchanged harness and remained below raw, so no exact repeat, validation, or
confirmation run is permitted.

## Frozen comparison

| Arm | Strict correct | Valid | Model calls | p95 latency | Peak VRAM |
|---|---:|---:|---:|---:|---:|
| Raw | 7/20 | 11/20 | 20 | 7,846 ms | 7,650 MB |
| Same-prompt direct | 5/20 | 11/20 | 20 | 7,795 ms | 7,499 MB |
| Unchanged harness | 5/20 | 12/20 | 52 | 7,845 ms | 6,572 MB |
| Candidate harness | 5/20 | 12/20 | 53 | 8,448 ms | 6,550 MB |

Against unchanged harness, candidate changes produced one paired correctness
gain and one loss, plus four validity gains and four losses. Parsed answers were
unchanged on only 10 of 20 items, showing that the scaffold materially changed
generation but created no net score or validity improvement. Candidate p95 was
1.077x harness and peak VRAM was 0.33% lower; resources were within the declared
latency and VRAM limits, although observed call count was one higher.

## Integrity

- All arms used the same frozen development slice, model artifact, provider
  settings, scorer, and clean repository SHAs.
- The deterministic trigger activated on 19/20 prompts without reading answer
  values; the candidate had no access to suite IDs, expected answers, or scorer
  logic.
- Eighteen generalized detector/step tests and all 2,382 agent tests passed
  before the run; the evaluator production-integrity scan also passed.
- The same-prompt command completed all 20 cases with exit code zero after its
  client session was interrupted, so its immutable artifact is valid.
- There were no runtime errors.
- `mmlu-validation-56-v1` and `mmlu-confirm-140-v1` remain untouched.

## Interpretation

The compact scaffold was strong enough to change half the parsed answers, but
its gains and regressions canceled exactly. This is evidence against adding a
generic reasoning reminder to finite-choice turns: it perturbs the model rather
than reliably improving its reasoning. This is the second consecutive valid
candidate rejection in the current campaign.

The production experiment branch must be deleted completely. Only the frozen
manifest, ignored immutable run artifacts, hashes, and this verdict remain.
