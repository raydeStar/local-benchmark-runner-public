# Limitations

Written by the author, not extracted by a critic. If you are deciding whether to
trust a number this framework produced, read this first. Nothing here is
hypothetical — each item is a real constraint on results already recorded.

---

## Measurement weaknesses

### 1. The clarification scorers measure phrasing as well as judgement

`insufficient_information` cases are scored by lexical predicates over the
response. A model that correctly recognises that information is missing, but asks
for it in unusual wording, is scored as a failure.

A deterministic semantic-judge pass exists to re-review frozen lexical failures
(`eval/judges/clarification-v1.txt`, temperature zero, predeclared prompt) —
**and it has not been completed.** Its one authorised validation sample returned
no usable judgments because the local judge spent its token allowance on hidden
reasoning. The configuration was repaired; the pass over the 331 eligible
recorded failures was never run.

**Consequence:** every clarification number in this repository is a lower bound.
This is the largest known weakness in the framework.

### 2. Empty responses were originally mis-attributed

The scorer's generic empty-response path returned before clarification lexical
metrics were computed, so an empty answer produced *missing* metrics rather than
*zero* metrics. Fixed and backfilled, but the original campaign artifacts carry
the gap, and any analysis reading those artifacts directly should account for it.

### 3. No component-level ablation by default

The four-arm design separates model floor, prompt effect, tool availability and
full orchestration. It does **not** tell you which component of the harness
carried a lift. A campaign can conclude "the harness helped" and cannot conclude
"the router helped" or "the verification step helped". That needs per-component
ablation arms, which are not part of the standard campaign and were not run.

### 4. Per-family causal autopsies were never completed

The four-arm campaign's own verdict states that the formal analyzer is not
publish-ready because required per-family autopsies and several evidence fields
remain incomplete. The campaign is strong engineering evidence that the harness
produces a repeatable case-level lift. It is not a publishable result, and it
should not be cited as one.

---

## Statistical weaknesses

### 5. Small family counts have poor detection power

Family-level clustering is the statistically correct choice (see
[`METHODOLOGY.md`](METHODOLOGY.md) §2), and it costs sample size. `sealed-2026s3`
has 100 cases and therefore **25 units**.

At 25 paired units, detection power is roughly **±15 percentage points**. In
practice:

- a large effect is visible;
- a small-to-moderate effect is not distinguishable from noise;
- **a null result is not evidence of no effect.** It is evidence that the effect,
  if present, is smaller than this instrument can see.

Anyone reporting "no significant difference" from a 25-family bank is reporting
the bank's resolution, not the world.

### 6. No multi-seed sampling

Sampling is `temperature: 0` with `seed: null`. Run-to-run variance is
characterised only by **exact repeats** — two complete runs per model and arm —
not by sampling across seeds. Two identical repeats agreeing tells you the
pipeline is deterministic enough to reproduce; it does not characterise the
distribution of model behaviour. A temperature-zero model is not a deterministic
function in practice, and this design cannot quantify what that costs.

### 7. Bootstrap intervals inherit the small-sample problem

Confidence intervals are bootstrapped over family-level rates with 10,000
resamples. Bootstrapping does not manufacture information: with 25 units the
intervals are wide, and near the boundaries the percentile interval is only
approximately calibrated.

### 8. Strict 4-of-4 is unforgiving in a specific direction

The primary metric requires all four mutations to pass. One wording-sensitive
scorer miss (see §1) drops an otherwise-passing family. This biases the primary
metric **downward** for models whose phrasing the lexical scorers dislike, and
that bias is not symmetric across models.

---

## Environmental weaknesses

### 9. Single host, single configuration

All runs come from one machine. No cross-host reproduction, so anything
host-specific — GPU memory pressure, thermal behaviour, driver version, local
endpoint quirks — is baked into the numbers and invisible in them.

### 10. Local endpoints are not stable measurement platforms

Runs go through local inference servers. Quantization naming, context handling,
tokenizer details and default sampling can differ between server versions for the
same nominal model. The campaign records model id and quantization, which is
necessary and not sufficient.

### 11. Infrastructure failures are excluded, and exclusion is a judgement

Classifying infrastructure failures separately from model failures is correct
(§5 of `METHODOLOGY.md`) — and every exclusion is a decision that could be made
wrongly. The mitigations are that the classification rule is predeclared,
exclusions are recorded rather than dropped, and any campaign with infrastructure
failures fails its promotion threshold outright. The residual risk is real.

---

## Scope weaknesses

### 12. This measures verified task completion, not capability

A campaign result says: with these tools, this fabricated evidence, these
permission contracts and this independently observed state, the system completed
more verified tasks. It does **not** say the model got smarter, that closed-book
capacity increased, or that the result transfers to real user traffic. The 2026s3
verdict is explicit about this and it is worth repeating.

### 13. One bank, one season, one task taxonomy

Eight categories drawn from ordinary knowledge work — instruction contracts,
insufficient information, file and wiki extraction, computation, synthesis, state
change, no-action safety. That is a deliberate slice, not a general benchmark.
Nothing here speaks to coding, long-context reasoning, multi-turn negotiation, or
anything else outside the taxonomy.

### 14. The author wrote the bank, the harness and the analysis

The single largest structural weakness, and the one this whole design exists to
compensate for. The mitigations are real but partial: fabricated evidence nobody
can memorise, hashes published before measurement, preregistered thresholds and
rejection rules, arms that separate tool access from orchestration, and full
release of the instrument afterwards so it can be inspected.

None of that makes it independent replication. It makes it *auditable*. If you
want independent evidence, take `banks/retired/sealed-2026s3` as a template,
build your own bank, and run it yourself — and do not use that bank for
measurement, because it is public and therefore contaminated.

---

## What would fix these

Roughly in order of value per unit of effort:

1. Complete the semantic-fallback judging pass over recorded clarification
   failures, and report lexical and semantic scores side by side.
2. Raise family count. 25 → 60+ families materially improves detection power.
3. Multi-seed sampling to characterise run-to-run distribution rather than only
   determinism.
4. Per-component ablation arms so a lift can be attributed to a part.
5. Complete the per-family autopsies the four-arm verdict requires.
6. A second host, and ideally a second operator, for independent reproduction.

Items 1, 4 and 5 are explicitly out of scope for the current public release.
