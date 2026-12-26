"""QLoRA instruction-tuning script (PyTorch, Transformers, PEFT, TRL, MLflow).

Run on an NVIDIA GPU machine (e.g., Google Colab or Kaggle T4).
Usage:
    python scripts/train_qlora.py --config configs/qlora_v1.yaml
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import platform
import random
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent


def set_seed(seed: int) -> None:
    import numpy as np
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_git_commit() -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT_DIR,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or None
    except Exception:
        return None


def verify_manifest(manifest_path: Path, train_path: Path, val_path: Path) -> dict[str, Any]:
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"Missing {manifest_path}. Run `python scripts/prepare_sft.py` first."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for split, path in (("train", train_path), ("val", val_path)):
        expected = manifest["splits"][split]["sft_sha256"]
        actual = sha256_file(path)
        if actual != expected:
            raise ValueError(
                f"SHA-256 mismatch for {split}: expected {expected[:12]}, got {actual[:12]}. "
                "Re-run prepare_sft.py if data changed intentionally."
            )
    return manifest


def load_jsonl_dataset(path: Path, tokenizer: Any):
    from datasets import Dataset

    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            text = tokenizer.apply_chat_template(
                item["messages"],
                tokenize=False,
                add_generation_prompt=False,
            )
            rows.append({"id": item["id"], "text": text})
    return Dataset.from_list(rows)


def build_sft_config(cfg: dict[str, Any], output_dir: Path, use_bf16: bool, use_fp16: bool):
    from trl import SFTConfig

    tr = cfg["training"]
    sig_params = set(inspect.signature(SFTConfig.__init__).parameters.keys())
    kwargs: dict[str, Any] = {
        "output_dir": str(output_dir),
        "num_train_epochs": tr["num_train_epochs"],
        "per_device_train_batch_size": tr["per_device_train_batch_size"],
        "per_device_eval_batch_size": tr["per_device_eval_batch_size"],
        "gradient_accumulation_steps": tr["gradient_accumulation_steps"],
        "learning_rate": float(tr["learning_rate"]),
        "lr_scheduler_type": tr["lr_scheduler_type"],
        "weight_decay": float(tr["weight_decay"]),
        "optim": tr["optim"],
        "logging_steps": tr["logging_steps"],
        "save_strategy": tr["save_strategy"],
        "load_best_model_at_end": bool(tr["load_best_model_at_end"]),
        "metric_for_best_model": tr["metric_for_best_model"],
        "greater_is_better": bool(tr["greater_is_better"]),
        "gradient_checkpointing": bool(tr["gradient_checkpointing"]),
        "max_grad_norm": float(tr["max_grad_norm"]),
        "bf16": use_bf16,
        "fp16": use_fp16,
        "seed": int(cfg["seed"]),
        "data_seed": int(cfg["seed"]),
        "report_to": "none",  # We log explicitly with MLflow for clean reproducibility
        "save_total_limit": 2,
    }

    # Handle TRL/Transformers API differences across releases cleanly
    if "warmup_ratio" in sig_params:
        kwargs["warmup_ratio"] = float(tr["warmup_ratio"])
    elif "warmup_steps" in sig_params:
        kwargs["warmup_steps"] = 5

    eval_val = tr["eval_strategy"]
    if "eval_strategy" in sig_params:
        kwargs["eval_strategy"] = eval_val
    elif "evaluation_strategy" in sig_params:
        kwargs["evaluation_strategy"] = eval_val

    if "eval_steps" in tr and "eval_steps" in sig_params:
        kwargs["eval_steps"] = int(tr["eval_steps"])
    if "save_steps" in tr and "save_steps" in sig_params:
        kwargs["save_steps"] = int(tr["save_steps"])

    max_len = int(cfg["model"]["max_seq_length"])
    if "max_length" in sig_params:
        kwargs["max_length"] = max_len
    elif "max_seq_length" in sig_params:
        kwargs["max_seq_length"] = max_len

    if "dataset_text_field" in sig_params:
        kwargs["dataset_text_field"] = "text"
    if "packing" in sig_params:
        kwargs["packing"] = False

    return SFTConfig(**kwargs)


def flatten_dict(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for k, v in d.items():
        key = f"{prefix}{k}" if not prefix else f"{prefix}.{k}"
        if isinstance(v, dict):
            flat.update(flatten_dict(v, key))
        elif isinstance(v, list):
            flat[key] = ",".join(str(x) for x in v)
        else:
            flat[key] = v
    return flat


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune an LLM with QLoRA + MLflow.")
    parser.add_argument("--config", type=str, default="configs/qlora_v1.yaml")
    parser.add_argument("--epochs", type=float, default=None, help="Override num_train_epochs")
    args = parser.parse_args()

    import mlflow
    import peft
    import torch
    import transformers
    import trl
    import yaml
    from peft import LoraConfig, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTTrainer

    cfg_path = (ROOT_DIR / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config)
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    if args.epochs is not None:
        cfg["training"]["num_train_epochs"] = args.epochs

    if not torch.cuda.is_available():
        raise RuntimeError(
            "No CUDA GPU detected. Run this script on a GPU environment "
            "(e.g., Google Colab or Kaggle T4) using notebooks/train_and_eval_colab.ipynb."
        )

    set_seed(int(cfg["seed"]))

    paths = cfg["paths"]
    train_path = ROOT_DIR / paths["sft_train"]
    val_path = ROOT_DIR / paths["sft_val"]
    manifest_path = ROOT_DIR / paths["manifest"]
    manifest = verify_manifest(manifest_path, train_path, val_path)

    version = str(cfg["version"])
    adapter_dir = ROOT_DIR / paths["adapter_root"] / version
    ckpt_dir = ROOT_DIR / "outputs" / f"checkpoints_{version}"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    # Turing GPUs (like T4, sm_75) lack native bf16 tensor cores; use fp16 there
    major_cc = torch.cuda.get_device_capability(0)[0]
    use_bf16 = bool(major_cc >= 8 and torch.cuda.is_bf16_supported())
    use_fp16 = not use_bf16
    compute_dtype = torch.bfloat16 if use_bf16 else torch.float16
    gpu_name = torch.cuda.get_device_name(0)

    print(f"=== QLoRA Training ({version}) ===")
    print(f"Model      : {cfg['model']['name']}")
    print(f"GPU        : {gpu_name} (dtype={compute_dtype})")
    print(f"Adapter out: {adapter_dir}")

    tokenizer = AutoTokenizer.from_pretrained(
        cfg["model"]["name"],
        trust_remote_code=bool(cfg["model"].get("trust_remote_code", False)),
    )
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    train_ds = load_jsonl_dataset(train_path, tokenizer)
    val_ds = load_jsonl_dataset(val_path, tokenizer)
    print(f"Train rows : {len(train_ds)} | Val rows: {len(val_ds)}")

    q_cfg = cfg["quantization"]
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=bool(q_cfg["load_in_4bit"]),
        bnb_4bit_quant_type=q_cfg["bnb_4bit_quant_type"],
        bnb_4bit_use_double_quant=bool(q_cfg["bnb_4bit_use_double_quant"]),
        bnb_4bit_compute_dtype=compute_dtype,
    )

    model = AutoModelForCausalLM.from_pretrained(
        cfg["model"]["name"],
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=bool(cfg["model"].get("trust_remote_code", False)),
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model)

    l_cfg = cfg["lora"]
    peft_config = LoraConfig(
        r=int(l_cfg["r"]),
        lora_alpha=int(l_cfg["lora_alpha"]),
        lora_dropout=float(l_cfg["lora_dropout"]),
        bias=l_cfg["bias"],
        task_type="CAUSAL_LM",
        target_modules=list(l_cfg["target_modules"]),
    )

    sft_config = build_sft_config(cfg, ckpt_dir, use_bf16=use_bf16, use_fp16=use_fp16)

    trainer_sig = set(inspect.signature(SFTTrainer.__init__).parameters.keys())
    trainer_kwargs: dict[str, Any] = {
        "model": model,
        "args": sft_config,
        "train_dataset": train_ds,
        "eval_dataset": val_ds,
        "peft_config": peft_config,
    }
    if "processing_class" in trainer_sig:
        trainer_kwargs["processing_class"] = tokenizer
    elif "tokenizer" in trainer_sig:
        trainer_kwargs["tokenizer"] = tokenizer

    mlflow.set_tracking_uri(paths["mlflow_tracking_uri"])
    mlflow.set_experiment(cfg["experiment_name"])

    start_time = time.perf_counter()
    with mlflow.start_run(run_name=cfg["run_name"]) as run:
        mlflow.log_params(flatten_dict(cfg))
        mlflow.log_params({
            "gpu_name": gpu_name,
            "compute_dtype": str(compute_dtype),
            "python_version": platform.python_version(),
            "torch_version": torch.__version__,
            "transformers_version": transformers.__version__,
            "peft_version": peft.__version__,
            "trl_version": trl.__version__,
            "train_sha256": manifest["splits"]["train"]["sft_sha256"][:16],
            "val_sha256": manifest["splits"]["val"]["sft_sha256"][:16],
            "system_prompt_sha256": manifest["system_prompt_sha256"][:16],
            "git_commit": get_git_commit() or "none",
        })
        mlflow.log_artifact(str(cfg_path), artifact_path="config")
        mlflow.log_artifact(str(manifest_path), artifact_path="data_manifest")

        trainer = SFTTrainer(**trainer_kwargs)
        trainable = sum(p.numel() for p in trainer.model.parameters() if p.requires_grad)
        total = sum(p.numel() for p in trainer.model.parameters())
        print(f"Trainable params: {trainable:,} / {total:,} ({trainable / total * 100:.2f}%)")
        mlflow.log_params({
            "trainable_params": trainable,
            "total_params": total,
            "trainable_pct": round(trainable / total * 100, 3),
        })

        train_result = trainer.train()
        eval_metrics = trainer.evaluate()
        elapsed_sec = round(time.perf_counter() - start_time, 2)

        log_metrics = {
            "train_loss": float(train_result.training_loss),
            "eval_loss": float(eval_metrics.get("eval_loss", 0.0)),
            "train_runtime_sec": elapsed_sec,
        }
        mlflow.log_metrics(log_metrics)

        # Save versioned LoRA adapter + tokenizer + reproducibility metadata
        trainer.model.save_pretrained(str(adapter_dir))
        tokenizer.save_pretrained(str(adapter_dir))

        metadata = {
            "version": version,
            "mlflow_run_id": run.info.run_id,
            "experiment_name": cfg["experiment_name"],
            "run_name": cfg["run_name"],
            "base_model": cfg["model"]["name"],
            "seed": int(cfg["seed"]),
            "gpu_name": gpu_name,
            "compute_dtype": str(compute_dtype),
            "metrics": log_metrics,
            "trainable_params": trainable,
            "total_params": total,
            "dataset_manifest_sha256": {
                "train": manifest["splits"]["train"]["sft_sha256"],
                "val": manifest["splits"]["val"]["sft_sha256"],
                "system_prompt": manifest["system_prompt_sha256"],
            },
            "packages": {
                "torch": torch.__version__,
                "transformers": transformers.__version__,
                "peft": peft.__version__,
                "trl": trl.__version__,
                "mlflow": mlflow.__version__,
            },
            "git_commit": get_git_commit(),
        }
        meta_path = adapter_dir / "run_metadata.json"
        meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        mlflow.log_artifacts(str(adapter_dir), artifact_path=f"adapter_{version}")

        print("\n=== Training Complete ===")
        print(f"MLflow run ID : {run.info.run_id}")
        print(f"Train loss    : {log_metrics['train_loss']:.4f}")
        print(f"Val eval loss : {log_metrics['eval_loss']:.4f}")
        print(f"Elapsed       : {elapsed_sec:.1f}s")
        print(f"Saved adapter : {adapter_dir}")


if __name__ == "__main__":
    main()
