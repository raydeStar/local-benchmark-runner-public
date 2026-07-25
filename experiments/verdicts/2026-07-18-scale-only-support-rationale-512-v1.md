# Scale-only support-rationale 512 v1

## Verdict

**Rejected at the pre-training gold-evidence gate. No adapter was trained.**

Phase B first tested whether the unchanged `LiquidAI/LFM2.5-1.2B-Instruct`
student could use sufficient human SciQ support under the same answer-content
likelihood scorer planned for development. The diagnostic made no generation
call, exposed no option label, and did not use a stronger model.

The result was directionally useful but below every frozen advancement
threshold:

| Metric | Question only | Gold support | Change |
| --- | ---: | ---: | ---: |
| Strict option-content selection | 13/30 | 17/30 | +4 |
| Correct option in top three | 27/30 | 28/30 | +1 |
| Mean correct-option rank | 1.967 | 1.700 | -0.267 |
| Mean correct-option margin | -0.889 | +0.255 | +1.144 |

The paired result was four wins, zero losses, and 26 unchanged items. The exact
two-sided sign-test probability was `0.125`. The frozen gate required at least
`18/30`, a `+6/30` strict gain, eight wins, no more than two losses, and
nondecreasing top-three coverage. The observed result passed only the loss and
top-three guardrails.

This is a near miss, not permission to lower the threshold after seeing the
outcome. The supplied support did help, but the model converted only four of 30
questions. That is insufficient evidence that scaling rationale supervision is
the next best use of compute.

## Costs and integrity

- Product baseline: `6b4119cbcfd85c4667fa7976d1f92593a6ca7b62`
- Evaluator baseline: `44563986dcfbcbd4e1de0c580b0a328a6ac4e0d5`
- Model: `LiquidAI/LFM2.5-1.2B-Instruct` revision
  `868df74dd56ff8a0c2ac5dbf281690c2dbebe4c9`, 4-bit, bfloat16
- Prepared-data hash:
  `f203d0e6bd98044ff54ed4b748b28f7ae059abff5de8fcee8bd190065b0a710a`
- Result hash:
  `f0e1858d19093bc1bcf49bdb858cc96e68706d6dbc8d00af67d72298131e4f52`
- Wall time: `47.604` seconds
- Peak reserved VRAM: `1,164 MiB`
- Model forwards: `60`
- Generation calls: `0`
- Stronger-model forwards: `0`
- Development, mutations, validation, and transfer consumed: `0`

The first attempted invocation loaded the student but stopped before scoring
because the container could not import the shared scorer. The corrected runner
changed only its import path; data, model, prompts, scoring, order, and gates
were unchanged. That infrastructure attempt is not a model result.

Preparation also exposed that the Phase A SciQ selector had not required a
nonempty human support passage. Before any model call, Phase A revision 2
deterministically excluded incomplete-support rows and refroze only the
unconsumed training and gold-evidence selections. Two independent prepared-data
builds were byte-identical, and the evaluator suite passed before this run.

## Decision

Do not run the stronger-teacher ceiling, train the matched 512-example adapters,
score the fresh 120-item development suite, or consume validation. Preserve
this aggregate evidence and delete the experiment implementation and adapters.

The 512-example scale hypothesis itself remains untested because training never
started. Reopen it only after a materially different, answer-blind evidence-
utilization mechanism demonstrates that the 1.2B model can reliably convert
sufficient support into correct option-content ranking. Until then, product
work should favor externally verifiable evidence packaging and deterministic
postconditions rather than more closed-book rationale training.
