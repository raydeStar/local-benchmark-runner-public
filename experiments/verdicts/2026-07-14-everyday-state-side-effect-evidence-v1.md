# Everyday State Side-Effect Evidence Repair v1

## Verdict

Rejected. The bounded side-effect evidence repair produced a promising first
development result but did not reproduce, and its latency exceeded the frozen
hard limit. It was not promoted, published, or evaluated on the unseen
validation suite.

## Frozen comparison

| Arm | Exact state | Valid | Calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frozen unchanged baseline | 2/6 | 6/6 | 19 | 32,160 | 3,576.5 ms | 5,375.25 ms | 6,818 MB |
| Candidate development | 4/6 | 6/6 | 33 | 53,066 | 5,537 ms | 9,984 ms | 6,818 MB |
| Reversed-order unchanged repeat | 1/6 | 6/6 | 18 | 29,813 | 3,572.5 ms | 7,628 ms | 6,818 MB |
| Exact candidate repeat | 2/6 | 6/6 | 35 | 55,067 | 5,875 ms | 10,329 ms | 6,818 MB |

The first candidate run met the frozen development accuracy gate exactly:
4/6 and +2/6 over the frozen unchanged baseline. It failed the resource gate
because p95 was 1.86 times baseline, above the 1.75 times hard ceiling.

The exact candidate repeat then missed both repeat requirements. It scored
2/6 instead of at least 4/6 and beat the reversed-order unchanged repeat by
only 1/6 instead of at least 2/6. This is not reproducible evidence of an
improvement.

## Attribution

The mechanism reliably increased model work but not exact correctness. It
added 14 to 17 primary model calls and roughly 21,000 to 25,000 tokens over
the unchanged arms. Successful writes improved on some creation cases, but
identifier resolution and multi-step update, rename, patch, and deletion paths
remained unstable. A generic retry is therefore too blunt: it can make the
model try again without reliably improving how it inspects and resolves state.

This result does not disprove failure-triggered repair in general. It rejects
this specific trigger-and-nudge mechanism under the frozen model, suite, and
resource gates.

## Integrity and rollback

- Expected state and scorer data were not exposed to the product runtime.
- Production logic used only generalized action wording, advertised capability
  classes, and current-turn tool outcomes.
- All six observations were valid in every recorded arm.
- Peak VRAM did not increase.
- No unseen validation item was consumed.
- Product branch `codex/experiment-side-effect-evidence-repair` was deleted at
  commit `eb3a11098163fcdd02d4df7f6a175f45b25d9242` without merge or push.
- The reusable state scorer, provenance checks, final-state observations, and
  model/tool telemetry remain; candidate behavior does not.

## Immutable evidence

- Development candidate: `runs/20260715-005835-everyday-state-v1-candidate-r1-harness-full/run.json`
  (`29f2a3e52d03a64c2f8b6e84ed2e3957c28b29eb7d8436b16b0caa60da82418d`)
- Reversed-order unchanged: `runs/20260715-010006-everyday-state-v1-unchanged-repeat-r1-harness-full/run.json`
  (`d8fe2d9ec05120a1854b9798f9c94d50dda4cbc6cfe5f645fc17db8858117934`)
- Exact candidate repeat: `runs/20260715-010055-everyday-state-v1-candidate-r2-harness-full/run.json`
  (`12adedd890a7f7e820f3d023c3edfd85493977f403192e0e223d2a0c5895bd4c`)

These artifacts are ignored locally; their hashes and paths are tracked here.
