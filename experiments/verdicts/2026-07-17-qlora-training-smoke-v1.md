# QLoRA Training-Path Smoke v1

**Verdict: Rejected on the predeclared held-in learning gate. The native
checkpoint training, adapter save, and clean reload path are operational, but
this adapter is not a capability improvement and must not be deployed.**

## Frozen scope

- Product baseline: `b72ebb277d7c322d49a3ea5a7d1c68c0a133997a`
- Evaluator execution: `3406edc95d8748d43a9bd7d8a0c2e7175e738a33`
- Model: `LiquidAI/LFM2.5-1.2B-Instruct` at revision
  `868df74dd56ff8a0c2ac5dbf281690c2dbebe4c9`
- Training: 4-bit QLoRA, rank 16, alpha 32, 40 steps, seed 3407
- Data: four deterministic synthetic nonce mappings repeated eight times
- Claim scope: training infrastructure only; no benchmark or user data

The contamination audit passed over 1,392 source files. The generated records
contained no benchmark-family names, evaluator prompts, expected answers, or
exact source collisions. The dataset and repeated-record fingerprints matched
the predeclaration.

## Result

| Measure | Result |
| --- | ---: |
| Wall time | 89.25 s |
| Training time | 13.66 s |
| Initial / final loss | 6.8134 / 2.2826 |
| Pre-training exact | 0/4 |
| Post-training exact | 0/4 |
| Fresh reload exact | 0/4 |
| Trainable parameters | 884,736 (0.1354%) |
| Peak allocated / reserved VRAM | 1,137 / 1,856 MiB |

The adapter changed every generation from an explanatory response to a
code-shaped response, and the fresh reload reproduced all four post-training
outputs. None of those codes matched its declared target. The required gain of
at least two items and final score of at least 3/4 therefore failed.

## Infrastructure attempts

1. Revision 1 was stopped before model load because source auditing traversed
   ignored build and dependency trees over the Docker bind mount.
2. Revision 2 loaded the base and ran four pre-training generations, then
   stopped before training because patched TRL supplied a literal
   `<EOS_TOKEN>` absent from the LFM tokenizer.
3. Revision 3 pruned ignored trees, used the checkpoint EOS/pad tokens, and
   passed attention masks. It completed the frozen smoke and produced this
   valid rejection.

The first two are infrastructure failures, not candidate losses. Neither
changed the dataset, model, hyperparameters, or gates.

## Integrity and disposition

- No product assembly or behavior changed.
- No MMLU, MMLU-Pro, GSM1k, ARC, DROP, IFEval, IFBench, harness fixture, model
  output, expected answer, or user data entered training.
- Raw artifacts and the adapter remain ignored under
  `runs/qlora-training-smoke-v1/`.
- Summary SHA-256:
  `ff589e2a5e82e8503a7b30c0906679109954d0aa344fb1094d9c89a7d49be193`
- Adapter SHA-256:
  `ca52593f73602a135a2a2505edec98a99732d9f38f39201ce5901fa7b755836b`

Do not relax the scorer or reinterpret falling loss as success. Any attempt
with more steps, different data, altered targets, or changed LoRA settings is a
new candidate requiring its own manifest. The reusable evaluator plumbing may
remain because it records provenance and supports future independently
predeclared learning experiments; the rejected adapter is not production code.

## Exact command

```powershell
docker run --rm --name benchrun-qlora-smoke-v1 --gpus all --shm-size 16g `
  --mount "type=volume,source=unsloth-studio_hf-cache,target=/workspace/.cache/huggingface" `
  --mount "type=bind,source=C:\Users\example\Source\Repos\local-benchmark-runner-contract-headroom,target=/workspace/evaluator" `
  --mount "type=bind,source=C:\Users\example\Source\Repos\sir-thaddeus-wiki-prompt-fix,target=/workspace/product,readonly" `
  -e HF_HOME=/workspace/.cache/huggingface `
  -e HUGGINGFACE_HUB_CACHE=/workspace/.cache/huggingface/hub `
  -e PYTHONUNBUFFERED=1 `
  --workdir /workspace/evaluator `
  --entrypoint /opt/venv/bin/python3 `
  unsloth-studio-local:2026.6.6 `
  scripts/run_qlora_training_smoke.py `
  --output-dir /workspace/evaluator/runs/qlora-training-smoke-v1 `
  --product-root /workspace/product `
  --evaluator-root /workspace/evaluator
```
