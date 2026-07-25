# MMLU campaign stop - 2026-07-14

## Decision

Pause generalized MMLU candidate work after three consecutive valid development
rejections. Do not consume validation or confirmation holdouts and do not merge
any candidate production behavior.

## Candidate outcomes

| Candidate | Mechanism | Raw | Harness | Candidate | Result |
|---|---|---:|---:|---:|---|
| Finite-choice contract detection | Existing repair activation | 7/20 | 6/20 | 5/20 | Rejected |
| Closed-book choice scaffold | Compact single-pass reasoning instruction | 7/20 | 5/20 | 5/20 | Rejected |
| Capability-scoped choice prompt | Remove unrelated production prompt burden | 7/20 | 5/20 | 6/20 | Rejected |

All three mechanisms were generalized, answer-blind, independently frozen, and
tested against paired raw and unchanged-product controls. None beat raw or met
the predeclared development gate. The final candidate did reduce input tokens,
but its one-item harness gain came with lower validity and remained one item
below raw.

## What the evidence supports

- The practical model's raw score reproduced at 7/20 in all three candidate
  rounds.
- Production prompt and orchestration can change individual answers and add
  calls, but the tested generalized interventions did not create a repeatable
  capability gain.
- The unchanged harness is not consistently better than raw on this small MMLU
  slice, so no claim of strict MMLU uplift is supported for this model.
- No candidate behavior belongs in the product on current evidence.

## What remains protected

- Production stays at baseline SHA `860aa14dfe7739548251673b91d7fade404a115e`.
- `mmlu-validation-56-v1` and `mmlu-confirm-140-v1` remain untouched.
- Failed candidate code and branches are deleted; evidence remains in the
  evaluator ledger and ignored run artifacts.
- No suite IDs, expected answers, subject branches, scorer imports, or exact
  model score gates were added to production.

## Recommended next decision

Do not keep tuning this 20-item development slice. Choose a genuinely different
program before restarting the rejection counter: either evaluate learning-based
adaptation such as a small answer-blind adapter on separate training data, or
move to the everyday-task capability scorecard where tools, memory, verification,
and stateful orchestration can express the harness's intended value. Any future
MMLU campaign needs a new predeclared mechanism and must continue to protect the
untouched holdouts.
