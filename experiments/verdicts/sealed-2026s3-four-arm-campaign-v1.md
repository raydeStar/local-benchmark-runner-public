# Sealed 2026-S3 four-arm harness campaign

**Verdict:** The unchanged Sir Thaddeus harness produced a repeatable positive
case-level lift for every tested model, including Luna. Gemma 4 26B-A4B also
produced a statistically clear lift on the predeclared strict family metric in
both repeats. The campaign is strong engineering evidence, but the formal
analyzer is not publish-ready because required per-family autopsies and several
evidence fields remain incomplete.

This verdict does not claim that the harness increased closed-book model
capacity. It measures verified task completion with tools, fabricated local
evidence, permission contracts, and independently observed state.

## Frozen design

- Bank: `sealed-2026s3`
- Bank SHA-256: `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Cases: 100 human-reviewed private cases
- Statistical units: 25 semantic families with four mutations each
- Repeats: two complete 100-case runs per model and arm
- Product commit: `3315c6c2ba10e9f05cdaf338d91de8f7cfb54476`
- Accepted local evaluator commit: `c5f65b16b42cc598d0db0e7de4436813039a10aa`
- Accepted Luna evaluator commit: `972455d11ff26a97e55e192a68c29c95ba0a5545`
- Sampling: temperature 0, 8,192-token context, 512 output-token ceiling
- Primary comparison: full harness versus identical production prompt without tools
- Primary metric: strict 4-of-4 family completion
- Secondary metric: strict case completion

The four arms were `raw`, `production_prompt_no_tools`,
`same_prompt_tools_direct`, and `harness_full`. Expected answers, private
canaries, and scorer predicates were not model-visible.

## Results

Each cell shows repeat 1 / repeat 2.

| Model | Raw families; cases | Same prompt, no tools | Tools direct | Full harness | Harness minus no-tools families |
| --- | ---: | ---: | ---: | ---: | ---: |
| LFM 2.5 1.2B Q4_K_M | 2/25; 15/100 both | 0/25; 13/100 both | 2/25; 32/100 both | 2/25; 33/100 both | +2 / +2 |
| LFM 2.5 8B-A1B Q4_K_M | 4/25; 24/100 both | 4/25; 22/100 both | 7/25; 44/100 both | 6/25; 47/100 / 46/100 | +2 / +2 |
| Gemma 4 26B-A4B Q4_K_M | 4/25; 23/100 both | 1/25; 17/100 both | 4/25; 51/100 both | 12/25 / 11/25; 58/100 both | +11 / +10 |
| Luna, high reasoning | 4/25; 22/100 both | 5/25; 23/100 / 22/100 | Inconclusive: two setup failures per repeat | 9/25 / 12/25; 55/100 / 65/100 | +4 / +7 |

### Paired family inference

| Model | Repeat | Family W/L/T | Delta | Bootstrap 95% CI | Exact sign p |
| --- | ---: | ---: | ---: | ---: | ---: |
| LFM 1.2B | 1 | 2/0/23 | +8 points | 0 to +20 | 0.5000 |
| LFM 1.2B | 2 | 2/0/23 | +8 points | 0 to +20 | 0.5000 |
| LFM 8B-A1B | 1 | 3/1/21 | +8 points | -8 to +24 | 0.6250 |
| LFM 8B-A1B | 2 | 3/1/21 | +8 points | -8 to +24 | 0.6250 |
| Gemma 26B-A4B | 1 | 11/0/14 | +44 points | +24 to +64 | 0.00098 |
| Gemma 26B-A4B | 2 | 10/0/15 | +40 points | +20 to +60 | 0.00195 |
| Luna | 1 | 4/0/21 | +16 points | +4 to +32 | 0.1250 |
| Luna | 2 | 7/0/18 | +28 points | +12 to +48 | 0.01563 |

At the predeclared family level, only Gemma is statistically clear in both
repeats. Luna is directionally positive in both but highly variable. The LFM
family deltas are positive and underpowered at 25 families.

The secondary case-level paired sign tests favored the harness in every repeat:

| Model | Repeat | Case W/L/T | Exact sign p |
| --- | ---: | ---: | ---: |
| LFM 1.2B | 1 / 2 | 24/4/72 both | 0.000180 both |
| LFM 8B-A1B | 1 | 28/3/69 | 0.00000465 |
| LFM 8B-A1B | 2 | 27/3/70 | 0.00000843 |
| Gemma 26B-A4B | 1 / 2 | 45/4/51 both | 0.000000000823 both |
| Luna | 1 | 34/2/64 | 0.0000000194 |
| Luna | 2 | 43/0/57 | 0.000000000000227 |

Cases are mutations nested inside families, so these p-values are supporting
evidence and do not replace the family-level primary analysis.

## Repeat stability

| Model | Raw pass agreement | No-tools agreement | Direct-tools agreement | Full-harness agreement | Full strict-family agreement |
| --- | ---: | ---: | ---: | ---: | ---: |
| LFM 1.2B | 100/100 | 100/100 | 100/100 | 100/100 | 25/25 |
| LFM 8B-A1B | 100/100 | 100/100 | 98/100 | 95/100 | 25/25 |
| Gemma 26B-A4B | 100/100 | 100/100 | 100/100 | 96/100 | 24/25 |
| Luna | 100/100 | 99/100 | 89/100 | 84/100 | 20/25 |

Temperature zero did not make hosted Luna deterministic. Luna changed 16 full
harness pass/fail outcomes between repeats. LFM 1.2B was outcome-deterministic;
its tool-capable text and traces still varied on a small number of cases.

## Cost and resource evidence

Each cell shows repeat 1 / repeat 2 for the full harness.

| Model | Sum of case latency | Model calls | Tokens | Peak VRAM |
| --- | ---: | ---: | ---: | ---: |
| LFM 1.2B | 481.5s / 482.1s | 257 / 257 | 217,032 / 216,904 | 2,907 / 2,854 MiB |
| LFM 8B-A1B | 622.3s / 624.8s | 291 / 292 | 362,904 / 362,271 | 7,368 / 7,364 MiB |
| Gemma 26B-A4B | 564.1s / 609.5s | 303 / 305 | 337,037 / 338,286 | 20,797 / 20,776 MiB |
| Luna | 4,013.3s / 3,696.0s | unavailable in adapter | 446,288 / 415,987 | hosted; not applicable |

The two complete four-arm grids took about 24 minutes for LFM 1.2B, 39 minutes
for LFM 8B-A1B, 33 minutes for Gemma 26B-A4B, and 209 minutes for Luna. These
are execution-path measurements on one Windows/RTX 4090 host, not universal
provider benchmarks.

## Exclusions and evidence gaps

Two complete 400-evaluation attempts are preserved but excluded:

1. The first LFM 1.2B grid exposed snake-case state setup at a Python-to-C#
   boundary. Sixteen direct-tools cases failed preflight before model work.
   Commit `c5f65b1` repaired serialization and added bank provenance.
2. The first Luna grid exposed Windows default stdin encoding. Six non-ASCII
   raw prompts failed before Luna saw them. Commit `972455d` forced UTF-8 and
   passed a real non-bank Unicode sentinel before the repaired reruns.

The accepted Luna direct-tools arm is still inconclusive: the same two
ambiguous-delete cases failed Wiki SQLite setup before model evaluation in both
repeats. No direct-tools conclusion is drawn for Luna.

The generated family analyzer reports `publish_ready: false`. It found no bank
hash, run-directory hash, model-identity, sampling, or repository-cleanliness
drift, but it also requires evidence not fully emitted by this campaign:

- 666 lexical failures did not receive a separate semantic fallback judgment;
- 100 full-harness stateful records lacked an explicit initial-state preflight
  trace, although final state was independently observed;
- 28 clarification rows lacked their expected lexical metric;
- eight evidence-contract issues came from the four repeated Luna SQLite
  setup failures; and
- 329 failing model/arm/family cells still need causal autopsy.

These gaps do not erase the deterministic case scores, but they prevent this
from being presented as a hole-proof research proof. It is a transparent,
hash-bound engineering result.

## Practical conclusion

- The harness can help a frontier-class model. Luna's full harness beat the
  same Luna production prompt without tools in both repeats.
- More model is not automatically the best product choice. Gemma achieved
  58/100 full-harness outcomes in both repeats with roughly one-sixth of
  Luna's summed harness latency on this path.
- Tools explain much, but not all, of the lift. Full orchestration added little
  beyond direct tools for LFM 1.2B and LFM 8B-A1B, while it added a large strict
  family gain for Gemma. Luna's direct-tools decomposition is invalid.
- The strongest defensible claim is model-specific: Gemma shows a clear strict
  family lift; all four models show strong paired case-level lift; smaller LFM
  and Luna family-level generalization needs more independent families.

The next confirmation bank should contain more independent semantic families,
not merely more mutations, and should run only after full-harness preflight
telemetry and the Wiki SQLite setup defect are fixed. This consumed bank must
not be tuned and rerun until it passes.

## Audit pointers

- Predeclared protocol: `experiments/manifests/sealed-2026s3-four-arm-campaign-v1.yaml`
- Private run ledger: `runs/sealed-2026s3/run-index.yaml`
- Private family report: `runs/sealed-2026s3/analysis/family-analysis.json`
- Accepted bank hash: `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Selection fingerprint: `15c5b0ba03a8f7d8934184a58619c5e1c7d39c208e3ee05562476457ba8cd98e`
