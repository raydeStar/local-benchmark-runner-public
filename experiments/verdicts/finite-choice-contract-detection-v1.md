# Finite-choice contract detection v1 — rejected

## Decision

Reject after the first `mmlu-dev-20-v1` development run. The candidate did not
meet any score or validity promotion gate, so no exact repeat, validation, or
confirmation run is permitted.

## Frozen comparison

| Arm | Strict correct | Valid | Model calls | p95 latency | Peak VRAM |
|---|---:|---:|---:|---:|---:|
| Raw | 7/20 | 11/20 | 20 | 7,600 ms | 7,225 MB |
| Same-prompt direct | 6/20 | 13/20 | 20 | 7,873 ms | 7,398 MB |
| Unchanged harness | 6/20 | 13/20 | 53 | 7,972 ms | 7,369 MB |
| Candidate harness | 5/20 | 12/20 | 52 | 8,050 ms | 7,399 MB |

Against unchanged harness, the candidate had zero paired correctness gains and
one loss, plus zero validity gains and one loss. Parsed answers were unchanged
on 19 of 20 items. Candidate p95 latency was 1.010x harness and peak VRAM was
0.41% higher, so the rejection is behavioral rather than resource-driven.

## Integrity

- All four invocations used the same frozen development slice, model artifact,
  provider settings, prompt assembly, and scorer.
- Both repositories and both product worktrees were clean; run records captured
  exact SHAs.
- The candidate changed only generalized finite-choice contract recognition and
  had no access to item IDs, suite IDs, expected answers, or scorer logic.
- There were no runtime errors.
- `mmlu-validation-56-v1` and `mmlu-confirm-140-v1` remain untouched.

## Interpretation

The proposed detector did not convert ambiguous responses into useful strict
answers. Because the controls reproduced their historical aggregate scores and
the candidate moved the only changed paired outcome in the wrong direction,
there is no evidence that this mechanism improves the harness. This is the first
consecutive valid candidate rejection in the current campaign.

The production experiment branch must be deleted completely. Only the frozen
manifest, ignored immutable run artifacts, hashes, and this verdict remain.
