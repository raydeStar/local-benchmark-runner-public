# Everyday State Read-Before-Write v1

## Verdict

Rejected on the frozen resource gate. The mechanism produced the strongest
exact-state development score in this campaign so far, but it did so with too
many sequential model generations.

## Result

| Arm | Exact state | Valid | Calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen unchanged | 2/6 | 6/6 | 19 | 32,160 | 3,576.5 ms | 5,375.25 ms | 6,818 MB |
| Read-before-write | 5/6 | 6/6 | 32 | 51,102 | 6,089.5 ms | 13,371 ms | 6,818 MB |

The candidate passed the accuracy gate by scoring 5/6 and improving by 3/6.
It failed the hard latency gate: p95 was 2.49 times the frozen unchanged arm,
above the predeclared 1.75 times maximum. The large accuracy gain waived only
the conditional 1.25 times limit, not the hard ceiling.

Create-page, update, rename, patch-selection, and delete all reached the exact
expected final state without collateral changes. Create-root had no prior
state to inspect, received no intervention, and failed without a write.

## Research interpretation

This is useful directional evidence. Ordering roots and tree discovery before
a nested write reduced identifier-resolution failures, but forcing each read
through a separate model round is too expensive. The next distinct hypothesis
should preserve returned state evidence while reducing generations, such as a
deterministic inspection prefetch that performs only read-only advertised
calls and injects their results before the first write-selection generation.

That follow-up must be predeclared separately. This result cannot be promoted
or silently edited into a different mechanism.

## Integrity and rollback

- Production code contained no suite ids, expected states, dev entity names,
  model ids, or scorer imports.
- The policy used only generic action/object language, advertised tool names,
  and successful current-turn results.
- All six final-state observations were valid and peak VRAM was unchanged.
- No exact repeat or unseen validation was consumed after the hard gate failed.
- Product branch `codex/experiment-wiki-read-before-write` was deleted at
  commit `d385c3d4c16b646268a1dca05da015dc12e8e474` without merge or push.
- Measurement infrastructure remains; candidate behavior does not.

Immutable local evidence:
`runs/20260715-010853-everyday-state-read-before-write-v1-candidate-r1-harness-full/run.json`
with SHA-256
`693977189de09ae62a9e16b817557d1408b95edea38e3dc00526959ac0f3d837`.
