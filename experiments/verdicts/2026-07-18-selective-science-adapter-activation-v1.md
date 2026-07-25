# Selective science adapter activation v1

## Verdict

**Rejected by the frozen promotion gate, but retained unmerged for review as a
credible specialist-capability signal.**

This experiment did not retrain or alter the adapter rejected by the preceding
global-model experiment. It tested a different harness claim: keep the LoRA
modular, activate it only when an explicit science-specialist mode is selected,
and leave the default model path unchanged.

## Fresh disjoint science validation

The 40 OpenBookQA validation items were frozen before generation and excluded
the adapter's 32 training questions and 12 previously used development items.

| Metric | Native base | Specialist | Delta |
|---|---:|---:|---:|
| Strict | 15/40 | 19/40 | +4 |
| Valid | 18/40 | 32/40 | +14 |
| Paired wins / losses | - | 9 / 5 | - |

This is a ten-percentage-point directional gain, but the manifest required at
least +6/40 and no more than two paired losses. Both conditions failed, so this
is not a promotion.

## Generalization and default-path controls

Eight validation questions received a deterministic option-order rotation with
the expected label changed to follow the same answer text. The specialist arm
improved from 1/8 to 4/8, increased validity from 2/8 to 8/8, and had three wins
with zero losses. That argues against a simple memorized answer-position effect.

On the frozen ten-item mixed sentinel, native-base generation was compared with
the same loaded model while the adapter was explicitly disabled. All decoded
outputs, strict results, validity results, and parsed answers were exactly equal:
zero field mismatches. This proves the modular default-off seam for this runtime
without claiming automatic routing or production integration.

The invocation used 116 generation calls, completed in 230.60 seconds, and
reported 1172 MB peak reserved VRAM. It used no stronger model and no classifier.

## Interpretation and stop rule

Selective activation successfully prevents the cross-domain regression because
the rejected adapter is absent from the default path. The specialist itself is
directionally better on unseen science and robust to the option-order mutation,
but it is not uniformly better within science: five previously correct answers
became wrong. That tradeoff is too large for the frozen gate.

Do not tune against this consumed suite. Under the user's standing policy for
promising below-threshold candidates, preserve the research branch for review
rather than deleting it automatically. A cross-benchmark science test would
require a new predeclared manifest and explicit authorization; it would evaluate
generality, not retroactively change this failed verdict. No Sir Thaddeus or LM
Studio behavior changed.
