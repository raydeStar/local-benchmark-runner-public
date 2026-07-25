# Literal response-contract candidate v1

## Verdict

**Rejected before repeat; the implementation never activated.**

Candidate v1 tied unchanged Sir Thaddeus at `9/16` with `16/16` valid outputs,
zero paired wins, zero paired losses, and zero activations. The frozen gate
required `12/16`, three wins, and three activations. Exact repeat and disjoint
validation were not run.

| Arm | Strict | Model calls | Tokens | p50 / p95 ms |
|---|---:|---:|---:|---:|
| Raw minimal | 3/16 | 16 | 872 | 58 / 409 |
| Same-prompt direct | 1/16 | 16 | 19,435 | 94 / 402 |
| Unchanged harness | **9/16** | 44 | 67,704 | 797 / 8,903 |
| Candidate v1 | **9/16** | 44 | 67,457 | 1,235 / 7,398 |

The candidate's lower p95 and token count are descriptive noise because the
mechanism did not run. They cannot support a latency or quality claim.

## Attribution

The v2 production composition executed and emitted the expected activation
event, but that event was inactive on all sixteen items. The product receives a
composed user string in which the public request can be followed by internal
context blocks. Candidate v1 required its literal to terminate that full
string, so the otherwise valid public contracts failed closed.

This is a real implementation miss rather than an evaluator failure. The
existing evidence-backed projection handles the same composition boundary by
extracting the public request lead before matching. Reusing that established
request-lead seam is the smallest materially different v2 mechanism; changing
v1 after this scored run would violate the experiment contract.

## Disposition

- Delete the v1 product implementation and branch.
- Preserve the manifest and raw artifact hashes.
- Leave the disjoint validation set unconsumed.
- If work continues, predeclare v2 before code and change only request-lead
  extraction. Keep the grammar, safety checks, tool-evidence exclusion, gates,
  and rollback unchanged.
