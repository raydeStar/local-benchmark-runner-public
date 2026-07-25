# Answer-Blind MMLU Attribution Verdict v1

Status: completed on 2026-07-14  
Decision: predeclare one finite-choice contract-recognition candidate  
Product control: `860aa14dfe7739548251673b91d7fade404a115e`

## Integrity boundary

This diagnosis used only aggregate correctness, validity, parsed-answer
agreement, response-shape, repeat, call, token, and latency signals. Its output
contains no item identifiers, prompts, expected answers, parsed answer values,
or response text. Validation and confirmation remain untouched.

## Findings

- Compact Gemma had no routing-loss, prompt-burden, contract-failure, or runtime
  signal. Its three reproducible shared-answer failures were also shared by the
  26B reference. A generic reasoning scaffold is therefore not supported by
  this slice.
- Practical sparse LFM had seven reproducible harness contract failures. All 14
  invalid harness observations were nonempty but unlabeled or ambiguous. The
  harness eliminated the empty responses seen in the direct arms but did not
  consistently produce a parseable final choice.
- Lower-bound LFM retained four reproducible harness gains over raw and had only
  one reproducible harness contract failure.
- Upper sparse Gemma had no contract or routing failures. Its four reproducible
  shared-answer failures remained wrong across every arm.
- No runtime errors occurred in any of the 24 source runs.

## Cross-model ceiling check

The unchanged upper-sparse harness was the reference. All three compact-model
reproducible shared-answer failures were also reproducible shared-answer
failures for the reference. Of the two practical-model shared-answer failures,
one was shared by the reference and one was reproducibly correct there.

## Decision

Do not build a reasoning scaffold or routing fast path from this evidence.
Predeclare one candidate that extends the existing generalized explicit-response
contract seam to recognize a final unresolved finite-choice block and activate
the existing shape-only letter repair. The mechanism may inspect offered labels
but must never infer, receive, or validate the correct answer.

The candidate starts on the practical sparse model because that is the only
large, reproducible, mechanically actionable failure region. It must later run
unchanged across the complete model ladder before promotion.

## Immutable derived artifacts

- JSON: `cca983cad2dc9f17de42a1060ba61b17d960711795fcbc4c0646a74135698e28`
- Markdown: `d8027a898a5a2be9b7d810d8a71c7d23aaa23fa484cbbd21c8cd297b170970d2`
- Analysis module: `53233f2889054e75975fe9aeac326d830ae8dfaab937037eb1ad1b71b0df3fa0`
