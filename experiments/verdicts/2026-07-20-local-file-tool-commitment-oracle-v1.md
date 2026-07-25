# Local File Tool Commitment Oracle V1

**Verdict: rejected at the capacity control. No harness arm was run and no
product candidate is authorized.**

## Result

The first arm supplied compact, scorer-blind file evidence directly to the
fixed model. It was intentionally run before either tool-exposure arm.

| Arm | Strict | Valid | Calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Gold evidence direct | 2/4 | 4/4 | 4 | 419 | 68.5 / 293 ms | 2,839 MB |
| Harness, `file_read` only | not run | — | 0 | 0 | — | — |
| Harness, full menu | not run | — | 0 | 0 | — | — |

The predeclared capacity floor was 3/4. The experiment therefore stopped after
4 of the planned 20 case evaluations.

## Failure interpretation

- The model extracted the check-in time correctly.
- It produced the required order classification JSON correctly.
- It selected an in-progress project instead of the explicitly blocked one.
- It recovered the correct departure gate, time, and timezone but prefixed the
  answer with `Gate`, violating the requested exact response shape.

The third failure is a content-selection error. The fourth is an explicit
response-contract error. Neither can be fixed by exposing `file_read` more
aggressively because the relevant evidence was already in the prompt.

Running the file-only and full-menu arms after this result would not isolate
tool-menu competition cleanly. They were skipped rather than used to search for
a favorable narrative.

## Integrity and cost

- The tasks were newly authored synthetic fixtures inspired by audited Dolly
  and OASST capability categories; no source records were downloaded or copied.
- Expected answers and scorers were unavailable to the evidence compiler and
  model.
- Product and evaluator worktrees were clean at the recorded SHAs.
- No stronger model, judge, network retrieval, training, or product change was
  used.

## Decision

Reject this oracle task mix under its frozen contract. Do not weaken its
threshold, accept semantically close output retroactively, or rewrite these
consumed fixtures and rerun them. The public-source registry and representative
suite remain useful evaluation infrastructure; this individual mechanism is a
cheap negative result.

## Provenance

- Product: `e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`
- Evaluator execution: `40e3e4a97b39a378164f4ec5486389d2cc0be1ee`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Artifact SHA-256: `296984f6f54723b752e7f1ecc21810da0999523f0b3b67658bfa7cb49157886c`
- Network during inference: local only
