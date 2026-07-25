# Answer-only tool-evidence projection oracle v1

## Verdict

**Product candidate authorized; no product behavior promoted.**

The evaluator-only oracle projected one verbatim answer span only when it was
already present in both the model draft and a successful tool result. It made
no model or tool calls and failed closed for explanations, plural contracts,
failed tools, no-tool turns, and ambiguous shared spans.

| Run | Unchanged | Oracle | Positive wins/losses | Negative activations |
| --- | ---: | ---: | ---: | ---: |
| Development | 5/12 | 10/12 | 5/0 | 0/4 |
| Exact repeat | 5/12 | 10/12 | 5/0 | 0/4 |

Both runs had 12/12 valid outputs. The oracle reused the unchanged trace, so
tokens, tool calls, observed latency, and peak VRAM were identical. Incremental
model and tool calls were zero. The ordinary harness run did not enable causal
diagnostics, so its model-call count was not observable and is not reported as
zero.

## Attribution

- Fixed model: `liquid/lfm2.5-1.2b@q4_k_m`.
- Context: 8,192; temperature: 0; maximum output: 512.
- Product baseline: `672707892c6f7c432bbf757b48e66978bb42d909`.
- Evaluator execution: `073053df4ee1c2f4cf7e18a70d10aa0abf9b5809`.
- Development campaign: 36 hot case evaluations plus 12 offline derivations.
- Repeat campaign: 12 hot case evaluations plus 12 offline derivations.
- Holdout: unassigned and unconsumed.

The result is harness-capability evidence, not MMLU or closed-book model
capacity. Raw and same-prompt direct arms cannot access the local file/Wiki
evidence and scored 2/12 and 0/12 respectively.

## Integrity

- The oracle never received suite IDs, expected answers, or scorer predicates.
- It never generated, inferred, or rewrote an absent answer.
- All five development projections and all five repeat projections used a tool
  call whose parsed success value was true.
- The four negative controls remained unchanged in both runs.
- No Sir Thaddeus production code changed.

## Next gate

Predeclare one product candidate at the shared post-processing or completion
seam. It must prove activation through the full v2 composition, reproduce the
development direction, repeat exactly, and pass a fresh disjoint validation
set with no false projection, permission, safety, personality, or continuity
regression. The older search-oriented deterministic short-answer branch remains
an inconclusive, unmerged predecessor; do not merge it wholesale.
