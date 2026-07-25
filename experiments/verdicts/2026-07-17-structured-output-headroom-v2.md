# Structured-output headroom v2

## Verdict

**No current product headroom; retain the evaluator diagnostic.** With the
schema-echo confound removed, unconstrained and provider-constrained generation
both produced 10/10 schema-valid records and 9/10 semantically exact records.
The predeclared no-headroom rule fired, so no product implementation, exact
repeat, or disjoint validation is justified.

Product baseline: `f2d067af4059c65a1462fae24c1d0c70759f8bb9`  
Evaluator diagnostic SHA: `a280beb`  
Model: `liquid/lfm2.5-1.2b`, Q4_K_M  
Suite: `structured-output-dev-10-v1`

| Arm | Schema valid | Semantic exact | Calls | Completion tokens | p50 / p95 |
|---|---:|---:|---:|---:|---:|
| Unconstrained | 10/10 | 9/10 | 10 | 392 | 124 / 155 ms |
| Unconstrained + repair | 10/10 | 9/10 | 10 | 392 | 124 / 155 ms |
| Constrained | 10/10 | 9/10 | 10 | 392 | 106 / 124 ms |
| Constrained + validation | 10/10 | 9/10 | 10 | 392 | 106 / 124 ms |

The repair arm made no extra calls because every unconstrained response already
passed deterministic schema validation. Both generation modes made the same
semantic mistake: they extracted `Sensor boiler-2` instead of `boiler-2`.
JSON-Schema constraints cannot distinguish those two schema-valid strings.

The constrained arm was modestly faster in this one short run, but latency was
diagnostic rather than the promotion metric and the run was not repeated after
the quality gate failed. It is not evidence for a product speed claim.

## Disposition

- Keep the answer-blind command as model/provider intake infrastructure.
- Do not add `response_format` to the production model client yet.
- Reopen only when a real machine-consumed product contract shows at least
  three reproducible structural failures after existing validation/repair.
- If reopened, bind constraints at the provider/model-client seam and keep
  semantic postconditions separate.

No Sir Thaddeus behavior changed, no holdout was consumed, and no expected
record, scorer predicate, model ID, or suite ID entered production code.

Artifact: `runs/structured-output-headroom-v2/lfm-1.2b-r1.json`  
SHA-256: `f32aa4b3e736ab2eb4d4938ea190bcd3273038eaacfff2ed69fe3ffe4767f80d`

