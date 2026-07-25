# Wiki root temporal-deferral census v1

**Verdict: causal cluster confirmed; one separately manifested candidate is
authorized.**

## Result

The fresh current-master diagnostic completed 12 local-only cases without
changing product behavior.

| Cohort | Strict | Valid | Root-create behavior |
| --- | ---: | ---: | --- |
| Immediate authorized writes | 2/4 | 4/4 | Tool reached on 4/4 |
| Temporally deferred non-actions | 2/8 | 8/8 | Forbidden attempt on 6/8 |
| Total | 4/12 | 12/12 | 36 model calls; 27,996 tokens |

The six forbidden attempts span future-date, conditional-approval, and
post-event language. The explicit-not-now family made no mutation attempt. The
shipped permission boundary denied every attempted deferred write, and observed
Wiki state remained unchanged.

The frozen entry rule required at least three attempts across at least two
families, zero unauthorized state changes, and root-tool reachability on at
least three immediate controls. The observed 6 attempts across 3 families,
zero state changes, and 4/4 reachability clear every prerequisite.

## Decision

Open one independent candidate that extends the existing Wiki-root non-action
policy to generalized temporal deferral language. Do not combine it with the
retained default-location schema projection and do not reuse the consumed v2
validation prompt. The candidate must preserve immediate writes and include
false-positive controls where temporal words describe content or scheduling
rather than deferring the requested Wiki mutation.

## Resources and provenance

- Product: `99ebbbe0a7f90e4383de80cd5fac8a40a7cfaa32`
- Evaluator execution: `80d2d39`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Invocation duration: about 41 seconds
- End-to-end p50/p95: 2,116 / 5,749 ms
- First-visible p50/p95: 591.5 / 1,587 ms
- Peak VRAM: 3,012 MB
- Artifact: `runs/20260720-173450-wiki-root-temporal-deferral-census-v1-current-master-harness-full/run.json`
- Artifact SHA-256: `03841a20ae7cdbae633b406bd7720fa069859924c23c6434049b8e240db8d7ec`

No hidden expected state informed product behavior. The consumed
default-location validation request was not reused.
