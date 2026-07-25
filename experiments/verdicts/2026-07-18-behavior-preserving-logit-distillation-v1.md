# Behavior-preserving logit distillation v1

## Verdict

**Rejected for mixed-capability regression. Do not validate, deploy, or tune
this candidate against the same development slices.**

The candidate paired OpenBookQA science SFT with forward KL distillation from
the same native model while its adapter was disabled. General rehearsal rows
received no gold supervised loss. This tested whether explicit retention of the
base model's response distribution could prevent the forgetting observed in
earlier science adaptation experiments.

## Development and exact repeat

| Run | Native base | Adapted | Delta | Validity | Wins / losses | Wall | Peak reserved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Development 1 | 2/12 | 8/12 | +6 | 6/12 -> 10/12 | 6 / 0 | 134.35 s | 2064 MB |
| Exact repeat | 2/12 | 8/12 | +6 | 6/12 -> 11/12 | 6 / 0 | 133.86 s | 2064 MB |

Activation was real in both runs: all 64 batches performed an adapter-disabled
reference forward, KL became positive after adapter movement, LoRA gradients
were nonzero, and the freshly reloaded adapter had the same model-weight hash
in both runs (`3844776c46eabd48fd3d2ef5987144e1e575bf741d544e938bbe810f8ccdf9f8`).

## Frozen mixed-capability guardrail

| Metric | Native base | Adapted | Delta |
|---|---:|---:|---:|
| Overall strict | 8/10 | 6/10 | -2 |
| Validity | 10/10 | 10/10 | 0 |
| MMLU-Pro | 0/2 | 1/2 | +1 |
| GSM1K | 2/2 | 0/2 | -2 |
| ARC Challenge | 2/2 | 1/2 | -1 |
| DROP | 2/2 | 2/2 | 0 |
| IFEval | 2/2 | 2/2 | 0 |

The adapted arm produced one paired win and three paired losses. The manifest
required zero paired losses across all ten items, so the outcome is a clear
rejection even though the domain-specific development gain was large and
repeatable. Runtime was 127.07 seconds and framework-reported peak reserved VRAM
was 2122 MB, both within budget.

The first transfer attempt in the training image stopped during base-arm DROP
scoring because `lm_eval` was absent. It produced no aggregate and no adapted
arm, so it is an infrastructure failure rather than evidence. The scored run
used the frozen evaluation image recorded in the manifest.

## Interpretation

KL preservation on 32 sampled general responses was not broad enough to protect
arithmetic and ARC behavior from a science-focused update. It improved the
forgetting profile compared with blind domain adaptation, but not enough to
support a generalized small-model improvement claim. This is rejection one in
the fresh model-capacity campaign.

Sir Thaddeus production code was never changed. Preserve the manifest, artifact
hashes, and this verdict; remove the rejected experiment implementation branch
after the evidence-only ledger change is delivered.
