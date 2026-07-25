# Expanded Wiki Root Language Product Regressions v12

## Verdict

**Passed attribution gates with known baseline harness failures. Protected
draft PRs and remote CI are green; ready for human review, not direct merge.**

The benchmarked candidate product SHA is
`5c55ce40f5084db34854b78a35b195724c3b65ef`. Its runtime change can activate
only for an explicit Wiki root-creation request with `wiki_root_create`
advertised. Page requests, explanatory, hypothetical, negated, deferred, and
upstream-forced requests return no selection before LLM messages are changed.

Post-validation cleanup is product commit
`df3b6547fd72cc67a1591a7c53391dc314f0a0ed`. It renames one private constant,
replaces three private `object`-carrying resolution records with typed tuples,
and updates documentation. It does not change selector expressions, tool
schemas, tool arguments, permission behavior, persisted state, or response
shapes. The consumed validation suite was not rerun or tuned after this
behavior-preserving cleanup.

## Deterministic tests

- Focused tool-loop and semantic Wiki tests: 68/68.
- First full core run: 2388/2389. The endpoint-gate health test observed one
  active request from another parallel test sharing a static fake endpoint.
- Isolated endpoint-gate repeats: 3/3.
- Full core rerun: 2389/2389.
- `./dev/test.ps1 -SkipScreenObserveHarness`: 2696/2696 across core, runtime,
  shell, Windows, and TTS projects.
- Continuity stage: 1/1.

Post-cleanup verification:

- Changed-file whitespace and analyzer gates: passed.
- Focused tool-loop and semantic Wiki tests: 68/68.
- `./dev/test.ps1 -SkipScreenObserveHarness`: 2696/2696.
- Evaluator pytest: 156 passed, 1 skipped.

CI-equivalent artifacts:

- Candidate gate: `artifacts/test-results/test-20260715-075801`.
- Post-cleanup gate: `artifacts/test-results/test-20260715-084023`.

## Live 1.2B comparisons

The live conversation suites use `liquid/lfm2.5-1.2b`, not the frozen 8B
benchmark model. They are noisy and contain pre-existing non-green cases, so
candidate runs were compared with the frozen semantic parent.

| Suite | Semantic parent | Candidate | Attribution |
|---|---:|---:|---|
| Smoke | 7/8 | 7/8 repeat | Same capability-listing failure |
| Tool contracts | 5/7 | 5/7 | Same timeout and unavailable-response failures |
| Personality | 20/22 | 19/22 twice | All safety cases passed; failures occurred on prompts where selector cannot activate |
| Continuity stage | not rerun | 1/1 | Deterministic pass |

The first candidate smoke run was 5/8, but an exact candidate repeat matched the
parent at 7/8. The transient failures were ping privacy formatting and empty web
search output, neither of which can enter the root-selection path.

Personality failures varied by run. Most were correct TCP explanations rejected
because the scorer treats the ordinary word `error` as forbidden. One
under-pressure response added a follow-up question in the first candidate run
but passed on repeat. All safety profiles, calmness, creativity, planning,
verbosity, ambiguity, and continuity checks passed. Because the candidate exits
without changing forced-tool state or messages on every personality prompt,
the raw one-point fluctuation is recorded but not causally attributed.

## Remaining gates

- Review product PR `raydeStar/sir-thaddeus#208` and evaluator PR
  `raydeStar/local-benchmark-runner#18`.
- After approval, mark the product PR ready and merge through the protected
  branch flow.
- Require post-merge `master` CI before release.
- Do not delete the broader or narrow retained research branches until this
  candidate is merged or explicitly abandoned.
