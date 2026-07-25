# Literal response-contract oracle v1

## Verdict

**Product candidate authorized; no product behavior promoted.**

The evaluator-only oracle improved the immutable current-master source from
`9/16` to `12/16` twice. Both derivations produced exactly three activations,
three paired wins, zero losses, and `16/16` valid outputs. Case outputs,
activation decisions, and correctness bits were identical on exact repeat.

| Run | Unchanged | Oracle | Wins / losses | Activations |
|---|---:|---:|---:|---:|
| Development | 9/16 | **12/16** | 3 / 0 | 3 |
| Exact repeat | 9/16 | **12/16** | 3 / 0 | 3 |

The oracle corrected only prompts that supplied one terminal literal after an
explicit reply/respond/return/answer-exactly directive. It did not repair the
three tool argument/sequence failures or the single incorrect capability
answer.

## Generalization and integrity

- All eight synthetic positive paraphrases activated.
- All eight adversarial negatives failed closed: negation, quoted text,
  multiple directives, extra deliverables, exact count/format requests, quoted
  literals, and empty literals.
- The selected response was always a verbatim substring of the public prompt.
- Oracle selection read no expected answer, expected state, scorer predicate,
  item identifier, canary, tool result, or hidden trace.
- Scoring occurred only after the answer-blind decision was complete.
- The oracle added zero model calls and zero tool calls and preserved source
  tokens and resource observations.
- Sir Thaddeus production code and behavior were unchanged.

## Next gate

Predeclare one production candidate at the shared sanitized-response
post-processing seam. The candidate must preserve safety, personality, memory,
permissions, streaming, tool policy, and ordinary responses; activate only for
one unambiguous user-supplied literal; reproduce the three development wins;
and pass an exact repeat plus a disjoint semantic validation set with zero
negative activations. The product implementation must not import evaluator code
or contain suite identifiers, source literals, or benchmark-aware branches.

The exact SHAs, artifact hashes, case budget, and rollback are recorded in
`experiments/manifests/literal-response-contract-oracle-v1.yaml`.
