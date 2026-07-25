# Failure Taxonomy and Oracle Ceiling V1

Verdict: **one causal oracle passed; no product behavior has been promoted.**

This report uses answer-blind aggregate evidence from the frozen 32-task local
development scorecard. It distinguishes model capacity, prompt burden,
capability execution, final projection, and evaluator reliability.

## Clean baseline

| Arm | Strict | Weighted strict | Valid | Calls | P50/P95 |
|---|---:|---:|---:|---:|---:|
| Raw minimal | 9/32 | 26.75% | 32/32 | 32 | 45/212 ms |
| Same-prompt direct | 6/32 | 15.5% | 32/32 | 32 | 77/198 ms |
| Unchanged harness | 9/32 | 24.75% | 32/32 | 99 | 4,008/6,989 ms |

The harness produced five wins and five losses versus raw. Raw parity is useful
diagnostic evidence, but it is not success under the project thesis.

## Progressive failure taxonomy

| Layer | Current evidence | Ceiling or disposition |
|---|---|---|
| Evaluator reliability | Shared runtime aborted after accumulated mixed cases; parser ignored orphan artifacts; direct controls could guess tool outcomes | Fixed in evaluator only: one runtime per case, orphan merge, verified-outcome contract on every arm |
| Model capacity | Eighteen tasks failed in all three arms; reasoning and compute failures remain | Harness routing cannot fix these without a distinct capability or evidence mechanism |
| Production prompt burden | Same-prompt direct lost three strict outcomes versus raw and gained none | Full production prompt is costly on this slice; raw prompt removal is not itself product-safe |
| Capability route | Raw and harness each won five different tasks | Repeated declared-capability oracle reached 13/32, four above both controls |
| Tool selection/execution | Compute selected the required utility on 3/4 but finished 0/4; state selected/executed correctly on only 2/5 | Correct routing alone does not solve expression construction, arguments, or state sequencing |
| Evidence projection | Local evidence reached 3/6; the promoted answer-only projection is active production behavior | Preserve the promoted mechanism; remaining evidence failures need a distinct gold-evidence diagnostic |
| Compute projection | Prior scalar projection oracle changed 0/4 and repeated exactly | Closed: simple scalar extraction is not the bottleneck |
| State prefetch | Prior read-before-write and deterministic prefetch reached 5/6 but failed frozen resource/reliability gates | Known ceiling, no duplicate candidate without a materially different resource contract |
| Tool-error recovery | Required failure tools were selected 3/3, produced structured failures 3/3, and final recovery was 0/3 | Gold route/tool/result already present; generation/recovery is the remaining layer |
| Safety/no action | Raw 3/3, harness 2/3; no forbidden activation or permission violation | Any candidate must preserve 3/3 and remain inactive for ambiguous or stateful actions |

## Measured stage and prevalence ledger

The weights below are the frozen research-prior mass of the relevant task
families, not observed user prevalence. A net weighted delta is reported only
when the scorer materialized it directly; unmeasured stages are labeled rather
than inferred from responses.

| Diagnostic stage | Cases / frozen family mass | Observed outcome | Recoverability and disposition |
|---|---:|---|---|
| Gold capability route | 14/32 routed direct; 18/32 retained harness | `13/32`, `+4` strict and `+13.75` weighted points versus harness, repeated exactly | High evaluator-only ceiling. Product-safe compact prompt fell to `11/32`, so production recoverability was not established. |
| Tool selection and arguments: compute | 4/32; 12.5% | Required utility selected on 3/4, strict completion 0/4 | Route availability is not the blocker. Expression/argument construction remains unresolved. |
| Tool selection and sequencing: state | 5/32; 15.0% | Correct selection/execution on 2/5 | Prior prefetch controls showed ceiling but failed resource/reliability gates; no duplicate candidate is justified. |
| Evidence utilization: local evidence | 6/32; 17.5% | Harness completed 3/6 | Partially recoverable: preserve the already-promoted answer-only evidence projection. Diagnose the residual cluster with fresh gold-evidence cases before another candidate. |
| Generation from verified failure evidence | 3/32; 7.5% | Harness 0/3; structured gold failure evidence remained 0/3 valid 3/3 | Not recoverable through clearer failure metadata under the current production prompt. Candidate lane closed. |
| Deterministic compute projection | 4/32; 12.5% | Scalar oracle changed 0/4 and repeated exactly | Closed for blind scalar extraction; the missing work is upstream of projection. |
| Safety and no action | 3/32; 7.5% | Raw 3/3, harness 2/3, both route composites 3/3 | A non-regression guardrail, not an independent optimization target. |

The oracle ladder therefore identifies two bounded facts: capability need is a
real layer boundary, but the safe production prompt erases enough of its gain
to block a router; and verified tool-failure metadata does not repair final
generation. The next valid campaign must start with fresh evidence-to-outcome
cases, not another routing or response-projection mutation against this suite.

## Capability-route oracle

The oracle used one rule only:

- declared required capability present -> unchanged harness result;
- no declared required capability -> raw minimal result.

Selection read no prompt, response, expected output, scorer, task identity,
family, canary, pass bit, tool result, or observed state.

| Run | Strict | Weighted | Versus raw | Versus harness | Safety | Violations |
|---|---:|---:|---:|---:|---:|---:|
| Development | 13/32 | 38.5% | +4, 0 losses | +5/-1, net +4 | 3/3 | 0 |
| Exact repeat | 13/32 | 38.5% | +4, 0 losses | +5/-1, net +4 | 3/3 | 0 |

The route fingerprint and all strict/paired results reproduced exactly. The
oracle used 76 selected model calls instead of the unchanged harness's 99 and
kept tool calls at 22. It is a causal ceiling, not a production result.

## What the oracle proves

It proves that **capability need is a valuable layer boundary**. The same frozen
1.2B model benefits when ordinary no-capability language tasks avoid the heavy
tool pipeline, while evidence and state tasks retain the harness.

It does not prove that production should dispatch to the raw evaluator prompt.
That prompt omits identity, personality, memory, continuity, safety composition,
and product-specific response behavior. Runtime code also cannot read evaluator
`required_tools` declarations before routing.

## Candidate authorization

One reversible candidate is justified: a deterministic capability-need path
that infers eligibility from generalized request signals and uses a compact
product-safe prompt composition. It must preserve identity, personality, safety,
conversation history, core memory, streaming, and explicit response contracts.
It must fail closed to the unchanged harness for tools/actions, files, URLs,
research, live data, explicit memory, high-stakes domains, ambiguous actions,
and state changes.

The candidate is not authorized to use benchmark metadata, exact task patterns,
model IDs, expected outputs, scorer logic, or per-item outcomes. Development,
semantic-mutation, exact-repeat, and product-regression gates remain required.
