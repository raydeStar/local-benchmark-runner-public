# Harness experiment redirect verdict v1

**Decision: close the routing candidate without product code. Keep the verified
outcome benchmark and oracle bounds.**

The redirect campaign replaced the historical mixed-prompt MMLU comparison with
a frozen 32-item everyday-task scorecard that requires verified tools and final
state where appropriate. Sir Thaddeus production remained unchanged at
`5d8b50ae7850378ef03240a69a2311c1a3abda3d` throughout the campaign.

## Current fixed-model baseline

Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, temperature `0`, context `8192`, output
budget `512`.

| Arm | Strict | Weighted strict | Calls | Tokens | Tools | p50 / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Raw minimal | 9/32 | 26.75% | 32 | 1,985 | 0 | 45 / 212 ms |
| Same production prompt, direct | 6/32 | 15.50% | 32 | 39,383 | 0 | 77 / 198 ms |
| Unchanged harness | 9/32 | 24.75% | 99 | 92,777 | 22 | 4,008 / 6,989 ms |

The harness tied raw strict completion. It added three grounded local-evidence
outcomes and preserved useful state/action capability, but lost ordinary
conversation and reasoning outcomes. The exact production prompt also trailed
raw, which establishes prompt burden independently of tool orchestration.

## Oracle results

| Oracle | Result | Verdict |
|---|---:|---|
| Declared capability route, raw for no-capability tasks | 13/32, +4 vs raw and harness; exact repeat identical | Passed as a ceiling only |
| Same route with compact identity/safety prompt | 11/32, +2 vs raw and harness, safety 3/3 | Rejected below frozen 12/32 and +3 gate |
| Production prompt plus verified structured tool-failure evidence | 0/3, valid 3/3 | Rejected; error metadata was not the missing mechanism |

The passing route oracle reads evaluator-owned capability declarations and uses
the raw minimal prompt. Runtime code cannot use either shortcut. Adding even a
compact benchmark-agnostic Sir Thaddeus invariant prompt reduced the composite
below its predeclared gate. That is enough to reject the proposed direct path
without spending a product candidate.

## What this means

- Capability need is a real causal split, but the current evidence does not
  justify a production fast path.
- The default production prompt imposes measurable small-model burden.
- Tools create genuine verified wins, especially for local evidence, but the
  harness is not yet consistently converting correct selection/execution into
  correct final responses.
- Supplying clearer structured failure evidence alone does not repair the
  production-prompt output problem.
- No MMLU or model-capacity improvement is claimed by this campaign.

## Disposition

No Sir Thaddeus branch was created and no runtime behavior changed. Do not tune
the compact prompt against these consumed 32 items, revive the closed literal
response-projection family, or implement evaluator-contract routing.

The next campaign should start from a new predeclared mechanism and fresh
semantic mutations. Prefer a narrow capability whose success can be verified
independently of model prose. The strongest retained product signal remains
grounded local evidence and verified state/action outcomes, not a general
conversation router.

## Evidence

- `FROZEN_END_TO_END_BENCHMARK_V1.yaml`
- `CURRENT_BASELINE_V1.yaml`
- `CAPABILITY_ROUTE_ORACLE_V1.yaml`
- `COMPACT_INVARIANT_PROMPT_ORACLE_V1.yaml`
- `STRUCTURED_TOOL_FAILURE_EVIDENCE_ORACLE_V1.yaml`
- `findings/FAILURE_TAXONOMY_ORACLE_CEILING_V1.md`

All raw prompts, responses, and traces remain ignored under `runs/`. Tracked
manifests contain immutable locations and hashes only.
