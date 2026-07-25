# Deterministic Wiki State Prefetch v1 — Rejected, Campaign Paused

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-deterministic-prefetch-v1.yaml`  
Decision: reject the implementation and pause after the third consecutive valid candidate rejection

## Hypothesis

Before the first model generation for an explicit Wiki state-changing request,
deterministically call only already-advertised read-only discovery tools. Inject
the returned roots and, when the request uniquely names an existing root, its
tree. Leave write selection and execution to the normal model/tool loop.

The mechanism never selected or executed a write, added no LLM classifier, and
used no suite, item, expected-state, model, or score identifiers.

## Implementation attempts excluded from promotion evidence

Two fully recorded runs did not activate the declared mechanism because of
composition defects:

- `runs/20260715-011616-everyday-state-deterministic-prefetch-v1-candidate-r1-harness-full/run.json`
- `runs/20260715-012204-everyday-state-deterministic-prefetch-v1-candidate-r2-harness-full/run.json`

The first implementation did not compose with upstream forced-tool selection.
The second still treated an unrelated prior memory-context tool record as proof
that Wiki state had already been prefetched. Neither run is used as candidate
evidence. Both remain in the ledger rather than being silently discarded.

## Admissible results

| Arm | Exact state | Valid | p50 ms | p95 ms | Model calls | Tokens | Ambient/peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen unchanged | 2/6 | 6/6 | 3,576.5 | 5,375.25 | 19 | 32,160 | 6,818/6,818 |
| Candidate development | 5/6 | 6/6 | 2,250.0 | 8,920.5 | 17 | 26,381 | 8,076/8,076 |
| Same-session unchanged | 1/6 | 6/6 | 3,657.5 | 7,071.5 | 18 | 29,498 | 8,076/8,076 |
| Candidate exact repeat | 5/6 | 6/6 | 2,209.5 | 13,340.25 | 17 | 26,341 | 8,076/8,076 |

Candidate run artifacts:

- `runs/20260715-013359-everyday-state-deterministic-prefetch-v1-candidate-valid-r1-harness-full/run.json`
- `runs/20260715-013656-everyday-state-deterministic-prefetch-v1-candidate-valid-r2-harness-full/run.json`

Same-session unchanged control:

- `runs/20260715-013545-everyday-state-deterministic-prefetch-v1-unchanged-samesession-r1-harness-full/run.json`

## What worked

- Exact final-state correctness improved from 1/6 in the reversed-order
  same-session control to 5/6 in both candidate runs.
- Each candidate run used 17 model calls, fewer than both unchanged controls.
- Candidate token use was lower than both unchanged controls.
- Trace order verified roots, then the uniquely resolved tree when required,
  then the model-selected write.
- The deterministic reads took 1-54 ms in inspected outlier traces.
- Candidate and same-session unchanged runs had the same 8,076 MB ambient and
  peak GPU allocation, so no candidate VRAM increase was observed.

## Why it is rejected

The exact repeat p95 was 13,340.25 ms. That exceeds both:

- the frozen hard limit of 9,406.6875 ms; and
- 1.75 times the same-session unchanged p95 of 7,071.5 ms.

The 15.08-second update case spent only about 3 ms on deterministic discovery
but roughly 14.55 seconds waiting for the provider's final post-write model
response. This makes the latency failure primarily provider/model-facing rather
than deterministic-tool execution. The gate is nevertheless end-to-end and
must not be waived after observing the result.

The candidate therefore does not advance to unseen validation and is not
eligible for product promotion. The product branch is deleted; only immutable
artifacts, hashes, the manifest, and this verdict remain.

## Research conclusion

This is strong evidence that state inspection before mutation can make the
small model substantially more reliable. It is not yet evidence that this exact
implementation is production-safe under the agreed latency contract.

If the campaign is explicitly resumed, the narrowest follow-up is a new,
predeclared compact-state projection experiment: retain deterministic read-only
discovery but inject only the minimum generalized identifiers, versions, titles,
and content required for one model-selected write. It must start from the stable
telemetry baseline, use a new manifest and branch, and earn all gates without
reusing this development slice as unseen evidence.
