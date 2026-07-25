# Selective science answer-selection attribution v1

## Verdict

**Knowledge-gain interpretation rejected; the observed cross-benchmark signal
is format-dominant.**

The unchanged native base and science adapter were compared on the same
already-consumed 30-item MMLU-Pro natural-science diagnostic. This control did
not generate responses, expose option letters, or parse final-answer syntax.
Instead, it ranked every exact option text by its mean conditional token log
probability under an identical unlabeled prompt.

## Result

| Metric | Native base | Science adapter | Delta |
|---|---:|---:|---:|
| Strict option-content ranking | 8/30 | 8/30 | 0 |
| Biology | 3/10 | 3/10 | 0 |
| Chemistry | 4/10 | 4/10 | 0 |
| Physics | 1/10 | 1/10 | 0 |
| Option-order invariance | 5/6 | 5/6 | 0 |

There were zero paired correct wins and zero paired losses. The adapter changed
four of thirty science argmax selections, but every changed selection remained
incorrect. It changed one of six mutation selections; both arms retained five
of six answer-text selections after option rotation.

The run used 72 batched model forwards over 690 candidate option sequences,
zero free-form generations, zero response-parser decisions, and zero stronger-
model calls. It completed in 50.76 seconds with 3,004 MB peak reserved VRAM.
The optional Triton routing-kernel import warning was non-blocking; both arms
completed and the frozen resource gate passed.

## Interpretation

The previous generated control improved from 0/30 parse-correct for native base
to 4/30 for the adapter. Once answer formatting was removed, both arms selected
8/30 correct option texts. The adapter therefore helped expose some already
correct selections in the required final-answer format, but this slice provides
no evidence that it increased semantic answer accuracy.

This does not prove that the adapter changed no scientific representations, nor
does a 30-item consumed diagnostic establish a universal null effect. It does
close the specific knowledge-gain interpretation that justified retaining this
adapter for attribution. No new holdout was consumed, and no item-level result
was used to alter the prompt, scorer, threshold, or weights.

## Decision

Do not repeat, validate, deploy, or tune this adapter. The positive generation
signal is useful evidence that small-model response-contract reliability can be
trained, but it is not a model-capacity win. The parent adapter remains rejected
for mixed-capability regression, and Sir Thaddeus production remains unchanged.

Preserve the manifest, summary hash, and this verdict in the evaluator ledger.
Remove the short-lived attribution implementation after the evidence-only PR is
green. This attribution diagnostic is not a third candidate rejection, so the
fresh candidate failure counter remains at two.
