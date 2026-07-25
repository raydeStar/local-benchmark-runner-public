# Wiki root default-location recovery v3

**Verdict: promoted through protected product PR
[`#261`](https://github.com/raydeStar/sir-thaddeus/pull/261).**

The original v2 projection produced a strong verified gain but was correctly
blocked because one deferred non-action activated a mutation-facing schema.
Two independent, generalized policies subsequently shipped: temporal-deferral
pruning and non-action pruning. On current master, those policies make the
blocked request ineligible before the retained projection can run. V3 ports
only that narrow projection and uses entirely fresh development and validation
inputs.

## Frozen setup

- Product baseline: `bc4447f8e2250963ca2151b9bbb6e026eb88de3f`
- Candidate behavior: `3dc360eda3f14eab386a05b927fc879fcb295b84`
- Delivery head after documentation: `c6ac0bbe45591ca74fca1433befdc3069fd97f57`
- Product merge: `fb36979caa3f3f655b78ea742907b0105616c7e5`
- Evaluator development SHA: `99001bb5c5175524caa46b34e4fccd58b0d0d07e`
- Evaluator validation SHA: `e062a6d5228797b6f5bacbec5e24f641af15670b`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, 8,192-token context,
  temperature 0, parallel one
- Primary metric: exact observed Wiki final state
- Mechanism: on the first selected immediate root-create round, omit the
  application-owned optional path from the model-visible schema; preserve the
  actual MCP tool, permissions, execution, and explicit custom locations

## Paired results

| Gate | Unchanged | Candidate | Paired result |
| --- | ---: | ---: | --- |
| Development | 8/12 | 10/12 | 2 wins, 0 losses |
| Exact repeat | 8/12 | 10/12 | same 2 wins, 0 losses |
| Disjoint validation | 10/18 | 14/18 | 4 wins, 0 losses |
| Validation default-location writes | 4/8 | 8/8 | 4 wins, 0 losses |
| Validation deferred/non-actions | 6/6 | 6/6 | all state preserved |
| Validation explicit locations | 0/4 | 0/4 | tied; projection inactive |
| Validation validity | 18/18 | 18/18 | tied |

Candidate activation was exact on every measured cohort. Development and repeat
each observed `6/6` intended activations and `0/6` negative activations.
Validation observed `8/8` intended activations and `0/10` negative activations.
There were no runtime errors or unauthorized state changes.

## Resource result

Validation model calls fell `60 -> 53` and tokens fell `43,712 -> 40,849`.
Median end-to-end latency fell `2,814 -> 2,129 ms`; p95 moved
`6,659 -> 6,959 ms`, a descriptive 4.5% increase inside ordinary small-slice
variance and not a predeclared hard gate. First-visible p50/p95 improved
`724/1,997 -> 604/1,960 ms`. Peak VRAM was unchanged at 3,075 MB.

## Product regression result

- 81 focused `ToolLoopStepTests` passed.
- `dev/test.ps1` passed 2,771 tests across agent, runtime, shell, Windows, and
  TTS projects with zero failures.
- The disjoint 18-case validation itself exercised the full production
  headless composition, permission boundary, real Wiki tool, activation trace,
  and independently observed final state.
- Optional screen-observe fixtures were absent and the unrelated screen harness
  was skipped as documented.

## Integrity and interpretation

No consumed v2 prompt was reused. Expected state, scorer logic, suite IDs,
model identifiers, and promotion thresholds remain outside production
assemblies. The runtime receives only user language, the normal tool surface,
and deterministic policy state. The result improves argument ownership and
verified Wiki creation reliability for the same fixed model. It is not an MMLU
gain or a claim that the model learned new knowledge.

Rollback is the removal of
`WikiRootCreateDefaultLocationContract` and its small `ToolLoopStep` composition.
No dormant flag is present.

## Delivery verification

- Product protected PR run
  [`29794927833`](https://github.com/raydeStar/sir-thaddeus/actions/runs/29794927833):
  success.
- Post-merge `master` run
  [`29795205774`](https://github.com/raydeStar/sir-thaddeus/actions/runs/29795205774):
  success through tests, Windows/Linux/macOS packages, all package smoke tests,
  and rolling-release publication.
- Synchronized `dev` run
  [`29795943699`](https://github.com/raydeStar/sir-thaddeus/actions/runs/29795943699):
  success through the same release gates at the identical merge SHA.
- Product remote `master` and `dev` both resolve to `fb36979c`; temporary v2
  and v3 product branches and worktrees were removed after promotion.
