from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import random
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from benchrun.qlora_smoke import (  # noqa: E402
    DEFAULT_SEED,
    MODEL_ID,
    MODEL_REVISION,
    audit_synthetic_dataset,
    build_nonce_examples,
    exact_reproduction,
    repeat_examples,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the held-in QLoRA training-path smoke.")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--product-root", type=Path, required=True)
    parser.add_argument("--evaluator-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--model", default=MODEL_ID)
    parser.add_argument("--revision", default=MODEL_REVISION)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--max-steps", type=int, default=40)
    parser.add_argument("--repeats", type=int, default=8)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.model != MODEL_ID or args.revision != MODEL_REVISION:
        raise ValueError("The smoke requires the predeclared model id and revision.")
    if args.max_steps != 40 or args.repeats != 8 or args.seed != DEFAULT_SEED:
        raise ValueError("The smoke requires the predeclared seed, steps, and repeat count.")

    output_dir = args.output_dir.resolve()
    adapter_dir = output_dir / "adapter"
    trainer_dir = output_dir / "trainer"
    output_dir.mkdir(parents=True, exist_ok=True)

    examples = build_nonce_examples(seed=args.seed)
    repeated = repeat_examples(examples, repeats=args.repeats)
    audit = audit_synthetic_dataset(
        examples,
        repeated_examples=repeated,
        source_roots=[args.product_root, args.evaluator_root],
    )
    _write_json(output_dir / "contamination-audit.json", audit.to_dict())
    if not audit.passed:
        raise RuntimeError(f"Synthetic dataset contamination audit failed: {audit.to_dict()}")

    started = time.perf_counter()
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("WANDB_DISABLED", "true")
    _seed_everything(args.seed)

    from unsloth import FastLanguageModel
    from unsloth.chat_templates import train_on_responses_only
    import torch
    from datasets import Dataset
    from peft import PeftModel
    from trl import SFTConfig, SFTTrainer

    torch.cuda.reset_peak_memory_stats()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.model,
        revision=args.revision,
        max_seq_length=256,
        dtype=torch.bfloat16,
        load_in_4bit=True,
    )
    model = FastLanguageModel.get_peft_model(
        model,
        r=16,
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ],
        lora_alpha=32,
        lora_dropout=0,
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=args.seed,
    )
    trainable, total = _parameter_counts(model)
    trainable_fraction = trainable / total

    FastLanguageModel.for_inference(model)
    pre_outputs = _generate_outputs(model, tokenizer, examples)
    pre_exact = sum(
        exact_reproduction(output, example.response)
        for output, example in zip(pre_outputs, examples, strict=True)
    )
    FastLanguageModel.for_training(model)

    rows = [
        {
            "text": tokenizer.apply_chat_template(
                example.messages(), tokenize=False, add_generation_prompt=False
            )
        }
        for example in repeated
    ]
    dataset = Dataset.from_list(rows)
    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=dataset,
        args=SFTConfig(
            output_dir=str(trainer_dir),
            overwrite_output_dir=True,
            per_device_train_batch_size=2,
            gradient_accumulation_steps=1,
            max_steps=args.max_steps,
            warmup_steps=2,
            learning_rate=2e-4,
            optim="adamw_8bit",
            weight_decay=0,
            lr_scheduler_type="linear",
            logging_steps=1,
            logging_first_step=True,
            save_strategy="no",
            report_to="none",
            bf16=True,
            fp16=False,
            seed=args.seed,
            data_seed=args.seed,
            max_length=256,
            eos_token=tokenizer.eos_token,
            pad_token=tokenizer.pad_token,
            dataset_text_field="text",
            packing=False,
        ),
    )
    trainer = train_on_responses_only(
        trainer,
        instruction_part="<|im_start|>user\n",
        response_part="<|im_start|>assistant\n",
    )
    train_result = trainer.train()
    losses = [
        float(row["loss"])
        for row in trainer.state.log_history
        if row.get("loss") is not None
    ]

    FastLanguageModel.for_inference(model)
    post_outputs = _generate_outputs(model, tokenizer, examples)
    post_exact = sum(
        exact_reproduction(output, example.response)
        for output, example in zip(post_outputs, examples, strict=True)
    )
    model.save_pretrained(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)
    adapter_hashes = _hash_files(adapter_dir)

    del trainer, dataset, model, tokenizer
    gc.collect()
    torch.cuda.empty_cache()

    reload_base, reload_tokenizer = FastLanguageModel.from_pretrained(
        model_name=args.model,
        revision=args.revision,
        max_seq_length=256,
        dtype=torch.bfloat16,
        load_in_4bit=True,
    )
    reload_model = PeftModel.from_pretrained(reload_base, adapter_dir)
    FastLanguageModel.for_inference(reload_model)
    reload_outputs = _generate_outputs(reload_model, reload_tokenizer, examples)
    reload_exact = sum(
        exact_reproduction(output, example.response)
        for output, example in zip(reload_outputs, examples, strict=True)
    )

    elapsed_seconds = time.perf_counter() - started
    finite_losses = bool(losses) and all(math.isfinite(loss) for loss in losses)
    success = all(
        (
            elapsed_seconds <= 600,
            finite_losses,
            losses[-1] < losses[0] if losses else False,
            post_exact - pre_exact >= 2,
            post_exact >= 3,
            0 < trainable_fraction < 0.05,
            bool(adapter_hashes),
            reload_exact == post_exact,
        )
    )
    summary: dict[str, Any] = {
        "schema_version": 1,
        "experiment": "qlora-training-smoke-v1",
        "success": success,
        "model": {"id": args.model, "revision": args.revision, "load_in_4bit": True},
        "dataset": audit.to_dict(),
        "training": {
            "seed": args.seed,
            "max_steps": args.max_steps,
            "examples": len(examples),
            "repeated_records": len(repeated),
            "trainable_parameters": trainable,
            "total_parameters": total,
            "trainable_fraction": trainable_fraction,
            "initial_loss": losses[0] if losses else None,
            "final_loss": losses[-1] if losses else None,
            "losses": losses,
            "train_runtime_seconds_reported": float(train_result.metrics.get("train_runtime", 0)),
        },
        "reproduction": {
            "pre_exact": pre_exact,
            "post_exact": post_exact,
            "reload_exact": reload_exact,
            "count": len(examples),
            "pre_outputs": pre_outputs,
            "post_outputs": post_outputs,
            "reload_outputs": reload_outputs,
        },
        "resources": {
            "wall_seconds": elapsed_seconds,
            "peak_allocated_mb": torch.cuda.max_memory_allocated() / 1024 / 1024,
            "peak_reserved_mb": torch.cuda.max_memory_reserved() / 1024 / 1024,
        },
        "adapter_files": adapter_hashes,
    }
    _write_json(output_dir / "summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if success else 2


def _generate_outputs(model: Any, tokenizer: Any, examples: list[Any]) -> list[str]:
    import torch

    outputs: list[str] = []
    for example in examples:
        inputs = tokenizer.apply_chat_template(
            [{"role": "user", "content": example.prompt}],
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        )
        inputs = {name: tensor.to(model.device) for name, tensor in inputs.items()}
        with torch.inference_mode():
            generated = model.generate(
                **inputs,
                do_sample=False,
                max_new_tokens=24,
                use_cache=True,
            )
        decoded = tokenizer.decode(
            generated[0, inputs["input_ids"].shape[-1] :], skip_special_tokens=True
        ).strip()
        outputs.append(decoded)
    return outputs


def _parameter_counts(model: Any) -> tuple[int, int]:
    trainable = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )
    total = sum(parameter.numel() for parameter in model.parameters())
    return trainable, total


def _seed_everything(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy

        numpy.random.seed(seed)
    except ImportError:
        pass
    import torch

    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def _hash_files(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        hashes[path.relative_to(root).as_posix()] = digest
    return hashes


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
