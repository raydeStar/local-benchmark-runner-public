# Current Behavior Outcome Census v1

## Verdict

**Completed with no open mechanism cluster.** The census reused 57 already-paid
fixed-model outcomes without making a model call. It found recurring numeric
failure buckets, but manual answer-blind attribution did not identify a coherent
new mechanism that is both open and supported by at least three aligned failures.

This is a rejection of new candidate work from this evidence, not a rejection
of the supported harness. The same census records strong positive boundaries
for verified computation (6/6 strict) and verified state change (5/6 strict).

## Frozen provenance

- Evaluator implementation SHA: `383584aa83bca99c1d80e299bbaa2bffca1bd54f`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- Context: `8192`
- Product SHA strata: three, with no assistant-behavior change between them
- Frozen input runs: five disjoint `harness_full` artifacts listed in the manifest
- New model calls: `0`
- New case evaluations: `0`
- Observed historical outcomes: `57`

## Aggregate result

| Metric | Result |
|---|---:|
| Strict correct | 29/57 |
| Valid | 50/57 |
| Runtime errors | 1/57 |
| Historical model calls represented | 137 |
| Historical tokens represented | 142,657 |
| End-to-end latency p50 / p95 | 1,726 / 6,556 ms |
| First-token latency p50 / p95 | 394 / 1,821 ms |
| Peak VRAM | 3,099 MB |

The one runtime error is the previously documented v2 empty-state evaluator
issue. It is retained as provenance and is not treated as product failure.

## Failure-cluster attribution

The numeric census threshold identified six buckets with at least three strict
failures:

| Bucket | Attribution | Decision |
|---|---|---|
| Attached Wiki extraction | Two literal response-contract misses and one semantic counting miss | Heterogeneous; no new mechanism |
| File inventory extraction | Wrong path binding or failure to commit to the required read | Closed mechanism families |
| Instruction contract | Exact/literal contract adherence | Closed by prior literal-response oracle evidence |
| Local file extraction | Read-path recovery, tool commitment, or response validity | Closed mechanism families |
| Multi-source evidence synthesis | Evidence framing and response contract | Closed by prior oracle evidence |
| Wiki inventory extraction | Root-ID binding and multi-step tool sequencing | Closed typed-interface/sequence families |

The attached-Wiki cluster was the only plausible new lead numerically. Manual
inspection showed two answers contained the correct fact but added a label or
sentence when an exact value was requested. The remaining case returned `2`
for three listed findings. One semantic miss is not a recurring failure region
and does not justify candidate code.

The Wiki context was confirmed to flow through the real thread-message API.
The harness diagnostic `input.json` intentionally serializes a narrower test
projection and does not include the Wiki attachment field; that omission did
not change model-visible evidence and is not an integrity problem.

## Integrity and limits

- The census command consumed each artifact through the existing answer-blind allowlist.
- It emitted no prompts, expected answers, parsed answers, model responses,
  scorer predicates, tool arguments/results, paths, commands, or URLs.
- It rejected incompatible provider/prompt strata, dirty provenance, and
  overlapping opaque case references.
- The report hash is
  `d4b3836bf3a9abead3f5af425c07b64f6b34d7f3a8423d9975fb1ae07faacaee`.
- The 57 outcomes are neither a prevalence estimate nor evidence for the final
  80-percent claim. The planned 300-outcome complementarity gate remains unmet.

## Recommendation

Do not implement another prompt, router, retrieval, literal-contract, path
binding, or generic verification candidate from these results. The next paid
cohort should target an under-sampled, independently verifiable product seam
that is not already closed by oracle evidence. Predeclare that cohort and its
stop rule before making model calls.
