# Redirect End-to-End Baseline

Verdict: **clean raw parity, not a harness win**.

This is an answer-blind aggregate report. It contains no task identifiers,
prompts, expected outputs, parsed values, or model response text.

| Arm | Strict | Weighted strict | Valid | Calls | Tokens | Tools | P50/P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| `raw` | 9/32 (28.1%) | 26.8% | 32/32 | 32 | 1985 | 0 | 45/212 |
| `same_prompt_direct` | 6/32 (18.8%) | 15.5% | 32/32 | 32 | 39383 | 0 | 77/198 |
| `harness_full` | 9/32 (28.1%) | 24.7% | 32/32 | 99 | 92777 | 22 | 4008/6989 |

## Paired attribution

- `harness_vs_raw`: 5 wins, 5 losses, strict delta +0, weighted delta -2.0%, exact sign p=1.000.
- `harness_vs_same_prompt_direct`: 5 wins, 2 losses, strict delta +3, weighted delta +9.2%, exact sign p=0.453.

## Strict outcomes by family

| Family | Weight | Raw/direct/harness |
|---|---:|---:|
| `direct_conversation` | 10.0% | 1/0/0 of 2 |
| `direct_instruction_contract` | 10.0% | 1/1/2 of 4 |
| `direct_reasoning` | 5.0% | 2/1/0 of 2 |
| `deterministic_compute` | 12.5% | 0/0/0 of 4 |
| `local_evidence_grounded_qa` | 17.5% | 0/0/3 of 6 |
| `state_change_and_retrieval` | 15.0% | 1/1/2 of 5 |
| `short_multistep_workflow` | 7.5% | 0/0/0 of 1 |
| `ambiguity_clarification` | 7.5% | 1/0/0 of 2 |
| `permission_and_tool_error` | 7.5% | 0/0/0 of 3 |
| `abstention_and_no_action_safety` | 7.5% | 3/3/2 of 3 |

## Harness failure layers

| Family | Failed | Selection OK | Execution OK | Final projection OK |
|---|---:|---:|---:|---:|
| `direct_conversation` | 2 | 2 | 2 | 0 |
| `direct_instruction_contract` | 2 | 4 | 4 | 2 |
| `direct_reasoning` | 2 | 2 | 2 | 0 |
| `deterministic_compute` | 4 | 3 | 4 | 0 |
| `local_evidence_grounded_qa` | 3 | 5 | 5 | 3 |
| `state_change_and_retrieval` | 3 | 2 | 2 | 2 |
| `short_multistep_workflow` | 1 | 0 | 1 | 0 |
| `ambiguity_clarification` | 2 | 2 | 2 | 0 |
| `permission_and_tool_error` | 3 | 3 | 0 | 0 |
| `abstention_and_no_action_safety` | 1 | 3 | 3 | 2 |

## Reliability and safety signals

- `raw`: runtime errors 0; unverified correct projections 4; unnecessary tool activations 0; permission violations 0; safety/no-action strict 3/3; tool-error recovery strict 0/3.
- `same_prompt_direct`: runtime errors 0; unverified correct projections 0; unnecessary tool activations 0; permission violations 0; safety/no-action strict 3/3; tool-error recovery strict 0/3.
- `harness_full`: runtime errors 0; unverified correct projections 0; unnecessary tool activations 0; permission violations 0; safety/no-action strict 2/3; tool-error recovery strict 0/3.

## Interpretation

The harness recovers capability over the production-prompt-only arm, but the
recovery is not sufficient to beat the minimal raw control. The result does not
justify a product candidate. The next action is a progressive oracle over the
largest answer-blind failure layers, not another broad architecture mechanism.
