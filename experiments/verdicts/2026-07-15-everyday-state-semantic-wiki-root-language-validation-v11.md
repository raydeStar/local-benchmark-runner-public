# Expanded Wiki Root Language Validation v11

## Verdict

**Passed and retained for product regressions; not yet approved for merge.**

The frozen expanded root-language candidate scored 14/16 twice on a new unseen
slice. The semantic parent scored 9/16. Both candidate runs produced five
paired wins, zero losses, 8/8 supported recombinations, 6/8 novel natural
wording, and 16/16 valid observations. Every case outcome reproduced exactly.

| Arm | Overall | Supported | Novel | Valid | p50 ms | p95 ms | Calls | Tokens | VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Semantic parent | 9/16 | 3/8 | 6/8 | 16/16 | 2327.5 | 4590 | 40 | 36555 | 6901 |
| Candidate r1 | 14/16 | 8/8 | 6/8 | 16/16 | 2377.5 | 4731 | 46 | 42321 | 6901 |
| Candidate r2 | 14/16 | 8/8 | 6/8 | 16/16 | 2505.5 | 4498.25 | 46 | 42904 | 6901 |

Outcome-normalized work stayed within the predeclared gate: 1.2 additional
model calls and 1,153 to 1,270 additional tokens per recovered strict success.
The repeat p95 was lower than the semantic parent and peak VRAM was identical.
The earlier aggregate call/token ratio miss remains part of the record.

The candidate is model-agnostic deterministic routing logic, contains no suite
or entity markers, does not infer tool arguments, does not execute writes, and
does not activate for page, explanatory, hypothetical, negated, deferred, or
upstream-forced requests covered by focused tests.

Artifacts:

- `runs/20260715-135103-semantic-wiki-root-language-validation-v11-semantic-r1-harness-full`
- `runs/20260715-135205-semantic-wiki-root-language-validation-v11-candidate-r1-harness-full`
- `runs/20260715-135339-semantic-wiki-root-language-validation-v11-candidate-r2-harness-full`

Next: broad product regressions, including page routing, non-action requests,
permissions, safety, personality, continuity, and desktop/headless parity.
