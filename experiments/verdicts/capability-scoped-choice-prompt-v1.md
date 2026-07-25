# Capability-scoped choice prompt v1 - rejected

## Decision

Reject after the first `mmlu-dev-20-v1` development run. The candidate improved
unchanged harness by one item but remained below raw and missed the fixed
correctness and validity thresholds. No exact repeat, validation, or confirmation
run is permitted.

## Frozen comparison

| Arm | Strict correct | Valid | Model calls | Input tokens | p95 latency | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|
| Raw | 7/20 | 11/20 | 20 | 28,330 | 7,569 ms | 6,533 MB |
| Same-prompt direct | 5/20 | 12/20 | 20 | 50,970 | 7,890 ms | 6,934 MB |
| Unchanged harness | 5/20 | 11/20 | 51 | 68,882 | 8,098 ms | 7,046 MB |
| Candidate harness | 6/20 | 10/20 | 51 | 55,310 | 8,179 ms | 7,054 MB |

Against unchanged harness, the candidate produced one paired correctness gain
and no correctness losses, plus one validity gain and two validity losses.
Parsed answers were unchanged on 16 of 20 items. The candidate reduced input
tokens by 19.7%, used the same number of model calls, ran at 1.010x harness p95,
and increased peak VRAM by 0.11%.

## Gate result

The frozen development gate required all of the following:

- at least 8/20 strict correct;
- at least +2/20 over paired unchanged harness;
- at least +1/20 over raw;
- at least 13/20 valid outputs; and
- no product regression.

The candidate reached 6/20, +1 over harness, -1 versus raw, and 10/20 valid.
Its lower prompt-token burden is real, but it is not an MMLU capability win and
does not justify product promotion.

## Integrity

- All four arms used the same fixed development slice, model artifact, provider
  settings, scorer, and clean repository SHAs.
- The deterministic trigger activated on 19/20 prompts without reading answer
  values; production code had no access to suite IDs, expected answers, scorer
  logic, subjects, answer positions, exact model IDs, or benchmark scores.
- Twenty-seven focused tests, all 2,382 agent tests, and the evaluator production
  integrity scan passed before the run.
- All four invocations completed within ten minutes with zero runtime errors.
- `mmlu-validation-56-v1` and `mmlu-confirm-140-v1` remain untouched.

## Interpretation

Scoping the prompt reduced token burden and preserved call count, but the model
did not convert that reduction into enough reliable correctness. The one-item
gain over unchanged harness is below the predeclared minimum and did not beat
raw; validity also fell. This is useful negative evidence, not a promotable
result.

This is the third consecutive valid candidate rejection. The MMLU campaign
pauses under its declared stop rule. The production experiment branch is deleted
completely; only the evaluator manifest, ignored immutable artifacts, hashes,
and this verdict remain.
