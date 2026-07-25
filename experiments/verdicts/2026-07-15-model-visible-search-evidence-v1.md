# Model-visible search evidence v1

## Verdict

Rejected after the first valid development run. Removing UI-only source JSON from
the model-visible tool result reduced tokens but did not improve correctness and
caused repeated searches and substantially worse latency.

## Frozen comparison

| Arm | Strict | Valid | Model calls | Web calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 1/6 | 6/6 | 24 | 10 | 74,290 | 20,600.5 ms | 26,429.75 ms | 7,064 MB |
| Candidate | 1/6 | 6/6 | 31 | 15 | 46,087 | 27,436 ms | 58,091.5 ms | 7,307 MB |

Paired result: zero wins, zero losses, six unchanged. The candidate cut total
tokens by about 38%, but increased model calls by seven and web searches by five.
One item reached the round-trip cap. No exact repeat or holdout was consumed.

## Interpretation

The UI JSON is not needed to state the answer, but it appears to contain structural
cues that help this small model treat the tool result as successful. Stripping it
without replacing that completion signal made the model search again. This is not
a safe standalone optimization.

## Stop rule

This is the third consecutive rejection in the current search-synthesis sequence:

1. Selective routing: unchanged Thaddeus already searched every case; forced routing did not improve accuracy.
2. Response-contract framing: small accuracy signal, but paired and resource regressions.
3. Model-visible metadata stripping: no accuracy gain and major call/latency regressions.

Pause this sequence rather than tuning another adjacent prompt or payload mutation
against consumed questions. A new campaign should begin with a materially different
causal control, such as supplying a deterministic successful-search completion marker
or testing the model on pre-extracted gold evidence outside the production tool loop.

## Rollback

Delete product experiment commit `9ba7db482d0dd4484bc0adc3a85875fcd387e527`.
Preserve this evaluator record and ignored artifacts.
