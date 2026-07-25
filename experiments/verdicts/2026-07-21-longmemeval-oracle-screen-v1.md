# LongMemEval Oracle Screen v1

## Verdict

**Rejected reader prerequisite.** The frozen LFM 1.2B model did not demonstrate
enough ability to use exact oracle conversation evidence to justify building a
memory-ingestion or retrieval experiment. The predeclared deterministic token-F1
result was `0/7`; an intentionally optimistic post-hoc short-answer containment
sensitivity reached only `3/7`, below the frozen `5/7` gate.

No production behavior changed, no paid or stronger model was used, and no
second model run was needed.

## Frozen setup

- Evaluator SHA: `e971c22924b689adf79237b5c28fe0957879c155`
- Product SHA: `bc4447f8e2250963ca2151b9bbb6e026eb88de3f`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio context: `8192`, parallel `1`, Flash Attention on
- Dataset: `xiaowu0162/longmemeval-cleaned` at
  `98d7416c24c778c2fee6e6f3006e7a073259d48f`
- Source: `longmemeval_oracle.json`
- Seven buckets: single-session user, single-session assistant,
  single-session preference, multi-session, knowledge update, temporal
  reasoning, and abstention
- Answer-location labels removed before prompt construction
- New case evaluations/model calls: `7/7`

The official benchmark uses an LLM judge. This prerequisite instead used a
deterministic normalized token-F1 rule and was never leaderboard-comparable.

## Result

| Metric | Result |
|---|---:|
| Predeclared strict correct | 0/7 |
| Valid | 7/7 |
| Runtime errors | 0 |
| QA F1 range on scored rows | 0.00-0.25 |
| Optimistic short-answer containment ceiling | 3/7 |
| Model calls | 7 |
| Input / output / total tokens | 32,352 / 293 / 32,645 |
| Latency p50 / p95 | 219 / 422 ms |
| Wall clock | 1.77 s |
| Peak VRAM | 3,075 MB |

Artifact:
`runs/20260721-012246-longmemeval-oracle-screen-v1-r1-raw/run.json`

SHA-256:
`e380cb3a431bce7686d04e921fb78928f7e2ecb65d9d82aa221e953daac2f187`

## Scorer sensitivity

The predeclared F1 rule was too punitive for three concise answers: each
contained all normalized tokens of a short expected answer, but ordinary
sentence framing reduced precision and therefore F1. This does not rescue the
hypothesis. Without changing any model output, a deliberately permissive
post-hoc rule that accepts complete short-answer containment marks at most three
rows correct. The other four have missing answer-token overlap, a long generic
response that exhausted the output budget, or low overlap with a longer
reference answer.

The `3/7` sensitivity is an upper-bound diagnostic, not a replacement primary
score and not a revised promotion threshold. Reusing these seven consumed cases
to tune another reader prompt would violate the experiment contract.

## Interpretation

This result does not show that Sir Thaddeus memory is poor; the product memory
system was never exercised. It shows that, on this small frozen reader, exact
oracle evidence alone did not clear the prerequisite for spending engineering
time on LongMemEval ingestion and retrieval. Better retrieval cannot repair a
reader that still misses most answers after receiving the correct sessions.

The source builder remains useful evaluator intake infrastructure because it is
pinned, answer-blind, strips answer-location labels, and costs seven calls. It
does not authorize production memory work or an official benchmark claim.

## Recommendation

Close this lane for the current fixed model and consumed cases. Return to fresh,
independently verifiable ordinary-work outcomes at a materially open seam. A
future LongMemEval run requires a different reader hypothesis, not a prompt
wording tweak or relaxed scorer.
