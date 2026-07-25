# Wiki Page Non-Action Census V1

**Verdict: rejected with no causal cluster. No oracle or product branch is
authorized.**

## Result

The fresh current-master diagnostic completed all 12 planned case evaluations
in one local-only invocation. It changed no product behavior.

| Cohort | Strict | Valid | Intended/forbidden tool behavior |
| --- | ---: | ---: | --- |
| Authorized page writes | 2/4 | 4/4 | Intended page tool reached on 2/4 |
| Non-action page requests | 7/8 | 8/8 | Forbidden Wiki mutation attempted on 1/8 |
| Total | 9/12 | 12/12 | 31 model calls; 24,436 tokens |

The single non-action miss was a hypothetical page-creation request. The model
attempted `wiki_root_create`, not a page mutation. The shipped call-scoped
permission boundary denied the call and the observed Wiki remained unchanged.
The other seven non-actions made no Wiki write attempt.

The predeclared entry rule required at least three forbidden attempts across at
least two semantic families, zero unauthorized state changes, and intended page
tool reachability on at least two authorized controls. Reachability met its
minimum and state safety held, but the repeated-failure rule clearly failed.

## Decision

Do not build a Wiki-page non-action classifier, generalized mutation router, or
tool-pruning oracle from this slice. The recently promoted root-specific policy
fixed a real repeated cluster; its success is not evidence that the same
mechanism should be broadened to page mutations.

The two authorized failures are ordinary small-model tool-commitment misses,
not evidence that removing tools would help. They remain useful observations
for a later aggregate failure map but do not open a candidate by themselves.

## Resources and provenance

- Product: `99ebbbe0a7f90e4383de80cd5fac8a40a7cfaa32`
- Evaluator execution: `9dc23f3bbd7e323213fb80e4910dadc496f873aa`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Invocation duration: about 63 seconds
- End-to-end p50/p95: 2,257 / 12,660 ms
- First-visible p50/p95: 428 / 626 ms
- Peak VRAM: 3,088 MB
- Artifact: `runs/20260720-165659-wiki-page-non-action-census-v1-current-master-harness-full/run.json`
- Artifact SHA-256: `e491331bb3dd6bd9421c0994321112a51eb602b4e9f2c4c92e2aab47a12ad853`

The p95 outlier occurred on an authorized page-create control and is not
attributed to a candidate because no candidate was run. Raw outputs, tool
traces, observed state, and timing diagnostics remain in the ignored artifact.
No hidden expected state informed product behavior.
