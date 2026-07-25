# Current fixed-model answer-blind failure map v1

## Verdict

**Diagnostic complete. Do not build another product router, prompt scaffold, or
response-contract candidate from this slice. A separate, disjoint
knowledge-augmented rationale-distillation smoke is authorized.**

The corrected current-master refresh used the frozen
`liquid/lfm2.5-1.2b` Q4_K_M artifact at 8,192 context and temperature zero.
Ten public development inputs were selected round-robin: two each from five
categories. The answer-blind report emitted no item identifiers, prompts,
answers, parsed values, or response text.

| Arm | Strict | Valid | Calls | Tokens | p50 / p95 |
|---|---:|---:|---:|---:|---:|
| Raw | 7/10 | 9/10 | 10 | 2,872 | 121 / 555 ms |
| Same-prompt direct | 7/10 | 10/10 | 10 | 13,933 | 146 / 451 ms |
| Unchanged Thaddeus | 6/10 | 8/10 | 22 | 16,482 | 1,165 / 4,660 ms |

All ten unchanged-harness rows proved full production composition and recorded
22 provider requests. The first attempted matrix is infrastructure-invalid:
its generated config omitted the opt-in duration trace, so the harness rows
reported zero provider calls and no composition proof. Revision 2 reran every
arm under one matching config hash.

## Attribution

- Only one item was an orchestration loss. This is below the two-item product
  candidate floor.
- Two harness contract failures split across MMLU-Pro and ARC-Challenge. They
  do not form one generalized contract mechanism, and the finite-choice family
  is already closed.
- Three items failed raw, same-prompt direct, and full harness: two MMLU-Pro and
  one ARC-Challenge.
- The frozen 8B semantic ceiling solved two of those three, one in each
  category. None of the three was also a strict shared failure for that
  reference.

This is a model-utilization or capacity signal, not routing headroom. The
materially different next hypothesis is rationale distillation on disjoint
public science examples, with no current suite item entering training. It is
consistent with published evidence that rationale supervision can reduce the
data needed to train small models, while knowledge-augmented distillation can
help knowledge-intensive reasoning. It remains an adapted-model experiment,
not a fixed-base harness claim.

Research basis:

- https://arxiv.org/abs/2305.02301
- https://arxiv.org/abs/2305.18395
- https://arxiv.org/abs/2606.01080

## Integrity and artifacts

- Product SHA: `88e994d6256a18863c1b627f68c88d958bfe5fdf`
- Evaluator execution SHA: `aa6b2d4d7d1798f799791d06b114753a15c8b71c`
- Planned valid case evaluations: 30
- Infrastructure-invalid case evaluations: 30
- Validation and confirmation holdouts consumed: none
- Answer-blind JSON SHA-256:
  `03070619f33c6dbd225e03333f279e9f9ca1bd63bf025adb89d70071bec88025`
- Answer-blind Markdown SHA-256:
  `ac848cef4ac91f1a042eef336ee0bcb6da35fbb171c7d0da0ca615ec58a6e0bb`

No Sir Thaddeus behavior changed. The evaluator branch adds causal tracing to
the frozen general-capability builder and aggregate bucket/ceiling counts to
the answer-blind report. These are measurement improvements only.
