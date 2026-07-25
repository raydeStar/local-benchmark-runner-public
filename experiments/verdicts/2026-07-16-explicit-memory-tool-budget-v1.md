# Explicit memory tool budget v1

**Verdict: inconclusive-retained; do not promote v1.**

## Mechanism

For a conservative, deterministic explicit personal-memory read, route to the
existing `MemoryRead` and `Meta` capability families. All other turns retain the
unchanged production path. This is a harness-capability and reliability
experiment, not an MMLU or model-capacity claim.

Product baseline: `22e0e344c4db4985053bef20d7182c9cf5793fce`

Evaluator baseline: `8cbf9bcde685ad005b198ef3e8a58cab5f2b5cd7`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, LM Studio loaded context 8,192,
temperature 0.7, one concurrent request.

## Paired cohort result

| Run | Public checks | Fully attributed | Provider calls | Overflows | Memory routes | p95 first visible | p95 end to end |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline development | 13/15 | 14/15 | 42 | 1 | 0 | 2,138 ms | 3,990 ms |
| Candidate development | 14/15 | 15/15 | 46 | 0 | 1 | 1,228 ms | 3,932 ms |
| Baseline repeat | 13/15 | 14/15 | 42 | 1 | 0 | 1,252 ms | 3,939 ms |
| Candidate repeat | 14/15 | 15/15 | 44 | 0 | 1 | 1,261 ms | 3,392 ms |

Paired outcome: one win, zero losses, fourteen unchanged turns on both
candidate invocations. The intended turn exposed 9 of 60 tools rather than all
60 and no longer triggered the provider context overflow.

Raw-minimal and same-prompt-direct each correctly stated that they had no
personal memory. They are negative controls only because neither arm has access
to Thaddeus memory; they do not prove the harness outcome.

## Semantic validation

The frozen validation contained six unseen explicit-recall paraphrases and
eight negative controls covering writes, ordinary personal conversation,
general-knowledge uses of “remember,” research, and ambiguity.

- 5/6 explicit recalls activated `heuristic_memory_read` with 9 tools.
- 0/8 negative controls activated the route.
- No validation turn overflowed or returned a transport stub.
- The same failure reproduced in two separate validation launches.

The failing prompt was: “What did I tell you about my usual work hours?” The
memory-read detector recognized it, but the broad `hours` feature also marked
it as web/fact work. V1 yielded to that generic signal, retained 20 tools, and
returned unrelated Starbucks-hours content from noisy retrieved context. This
is a serious correctness miss, so the candidate does not satisfy its six-of-six
activation gate.

## Integrity and disposition

No suite IDs, expected answers, scorer imports, model IDs, or benchmark-aware
conditions were added to runtime code. The mechanism uses generalized intent
language and existing capability families.

Retain the unmerged research branch for review because the candidate cleared
development and exact repeat and has a precise, generalized validation defect.
Do not merge v1. If authorized, treat a precedence correction as a new v2
candidate with a new manifest and rerun the exact controls; do not mutate v1 or
reuse this consumed validation set as a holdout.
