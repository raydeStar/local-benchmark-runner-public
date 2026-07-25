# Concise-evidence rationale distillation v2

## Verdict

**Rejected. Pause the MMLU candidate loop for recalibration after three
consecutive valid rejections.**

The candidate changed one mechanism from the mixed full-support v1 adapter: a
deterministic, answer-blind selector reduced each SciQ support paragraph to the
single sentence with the highest IDF-weighted lexical overlap with the question
and all visible options. The selector never received the correct answer index.
It changed 55/64 rationales and reduced median rationale characters by 74.65%.

The candidate trained on the same 64 examples, 128 records, QLoRA configuration,
and one-epoch/64-step budget. The development invocation freshly re-scored the
native base, frozen answer-only v1, frozen full-support v1, and concise-evidence
v2 with the same unlabeled option-content likelihood scorer. No generated
answer, response parser, stronger model, LM Studio change, or production code
participated.

## Result

| Metric | Native base | Answer-only v1 | Full-support v1 | Concise v2 |
|---|---:|---:|---:|---:|
| Strict MMLU-Pro science | 8/30 | 8/30 | **10/30** | 9/30 |
| Biology | 3/10 | 3/10 | 4/10 | 4/10 |
| Chemistry | 4/10 | 4/10 | **5/10** | 4/10 |
| Physics | 1/10 | 1/10 | 1/10 | 1/10 |
| Held-in activation | 7/8 | 7/8 | 7/8 | 7/8 |
| Option-rotation invariance | 5/6 | 5/6 | 4/6 | 5/6 |

Versus native base and answer-only, v2 produced two paired wins and one paired
loss for `+1/30`. Versus full-support v1, it produced zero wins and one loss for
`-1/30`. Concision restored the rotation invariance lost by v1, but failed the
predeclared `11/30` capacity gate and triggered the explicit rejection rule for
performing worse than full-support v1.

## Activation and resources

The mechanism did activate. All eight held-in option-score vectors changed,
adapter weights changed and reloaded, and mean loss fell from 1.6242 over the
first eight steps to 0.5402 over the last eight. Held-in strict correctness did
not regress. This means the negative verdict is not a no-op or broken-training
result.

The invocation completed in 132.33 seconds with 3,108 MiB peak reserved VRAM.
It made 176 batched model forwards, zero free-form generations, and zero
stronger-model calls. Candidate p50/p95 scorer latency was 50.13/97.32 ms. This
is evaluator latency, not a production latency claim.

## Integrity and artifacts

- Product baseline: `840c6bf280be2b95c4e39a9a28800ac13cfc2df9`
- Evaluator baseline: `bc0d29d73a126ca98200f9acaad3ac968031944e`
- Frozen runner revision: `3ae37fa`
- Training artifact:
  `runs/concise-evidence-rationale-distillation-v2/training-data.json`
  (`64e121274d7d23496183de3eaaa862fd1f92630f49cd9f753d1b41bacf36c393`)
- Result artifact: `runs/concise-evidence-rationale-distillation-v2/r2/summary.json`
  (`fda23eba03e3deff9544576e330a2e0b91b753a8bfa5be2d89c700dc1b103dae`)
- Model: `LiquidAI/LFM2.5-1.2B-Instruct` revision
  `868df74dd56ff8a0c2ac5dbf281690c2dbebe4c9`, 4-bit, bfloat16
- Public source data: `allenai/sciq` revision
  `2c94ad3e1aafab77146f384e23536f97a4849815`, CC-BY-NC-3.0, local
  noncommercial research only

The first invocation stopped before training because TRL was imported before
Unsloth, leaving a placeholder EOS token. Import order was corrected without
changing data, prompts, weights, scoring, or thresholds. That infrastructure
attempt is recorded but does not count as a model result.

Exact valid command:

```powershell
docker run --rm --name benchrun-concise-evidence-rationale-v2-r2 --gpus all --shm-size 16g --mount "type=volume,source=unsloth-studio_hf-cache,target=/workspace/.cache/huggingface" --mount "type=bind,source=C:\Users\example\Source\Repos\local-benchmark-runner,target=/workspace/evaluator" -e HF_HOME=/workspace/.cache/huggingface -e HUGGINGFACE_HUB_CACHE=/workspace/.cache/huggingface/hub -e PYTHONUNBUFFERED=1 --workdir /workspace/evaluator --entrypoint /opt/venv/bin/python3 benchrun-unsloth-eval:2026.6.6-lm-eval-0.4.12 scripts/run_concise_evidence_rationale_distillation.py --training-data runs/concise-evidence-rationale-distillation-v2/training-data.json --validation runs/selective-science-adapter-cross-benchmark-v1/validation.json --answer-only-adapter runs/support-rationale-distillation-v1/r2/answer_only/adapter --full-support-adapter runs/support-rationale-distillation-v1/r2/support_rationale/adapter --parent-summary runs/support-rationale-distillation-v1/r2/summary.json --output-dir runs/concise-evidence-rationale-distillation-v2/r2
```

## Decision

Do not repeat, validate, deploy, or tune this adapter. Delete its weights and
experimental implementation branch after preserving this manifest and result
hash. The evidence suggests that aggressively compressing the human support
removed useful science content: it improved robustness over v1 but surrendered
one chemistry answer and did not create physics gains.

This is the third consecutive valid candidate rejection under the active
campaign counter. Pause further MMLU candidate launches. Recalibration should
focus on whether the remaining bottleneck is data scale/coverage, model
capacity, or the suitability of the 30-item consumed development slice—not on
another rationale formatting mutation.
