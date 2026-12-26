"""Evaluate base model or QLoRA adapter on val/test splits.

Supports three modes:
  1. --mode base                  (zero-shot base model, GPU recommended)
  2. --mode adapter --adapter-path adapters/v1
  3. --predictions-file path.jsonl (offline scoring only, zero GPU needed!)

Saves:
  - results/<run_name>/metrics.json
  - results/<run_name>/predictions.jsonl
  - results/<run_name>/report.md

Optionally logs metrics and artifacts to MLflow with --log-mlflow.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from metrics import evaluate_predictions, format_metrics_markdown
from prompt_utils import (
    build_category_retry_prompt,
    build_messages,
    extract_json_object,
    validate_output_schema,
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_model_and_tokenizer(
    model_name: str,
    adapter_path: str | None,
    use_4bit: bool,
):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    use_bf16 = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    compute_dtype = torch.bfloat16 if use_bf16 else (torch.float16 if torch.cuda.is_available() else torch.float32)

    tokenizer = AutoTokenizer.from_pretrained(adapter_path or model_name)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    model_kwargs: dict[str, Any] = {}
    if torch.cuda.is_available():
        model_kwargs["device_map"] = "auto"
        if use_4bit:
            model_kwargs["quantization_config"] = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=compute_dtype,
            )
        else:
            model_kwargs["torch_dtype"] = compute_dtype
    else:
        model_kwargs["torch_dtype"] = torch.float32

    model = AutoModelForCausalLM.from_pretrained(model_name, **model_kwargs)
    if adapter_path:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter_path)

    model.eval()
    return model, tokenizer


def generate_one(
    model: Any,
    tokenizer: Any,
    log_text: str,
    max_new_tokens: int,
    user_override: str | None = None,
) -> tuple[str, float]:
    import torch

    messages = (
        [
            {"role": "system", "content": build_messages(log_text, record=None)[0]["content"]},
            {"role": "user", "content": user_override},
        ]
        if user_override is not None
        else build_messages(log_text, record=None)
    )
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(prompt, return_tensors="pt")
    device = next(model.parameters()).device
    inputs = {k: v.to(device) for k, v in inputs.items()}

    if torch.cuda.is_available():
        torch.cuda.synchronize()
    t0 = time.perf_counter()
    with torch.no_grad():
        output_ids = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    prompt_len = inputs["input_ids"].shape[1]
    generated_ids = output_ids[0][prompt_len:]
    raw_text = tokenizer.decode(generated_ids, skip_special_tokens=True).strip()
    return raw_text, round(elapsed_ms, 2)


def generate_with_optional_retry(
    model: Any,
    tokenizer: Any,
    log_text: str,
    max_new_tokens: int,
    retry_invalid_schema: bool = False,
) -> tuple[str, float, bool]:
    raw_out, latency_ms = generate_one(model, tokenizer, log_text, max_new_tokens=max_new_tokens)
    if not retry_invalid_schema:
        return raw_out, latency_ms, False

    parsed, parse_err = extract_json_object(raw_out)
    if parsed is not None:
        ok, schema_errs = validate_output_schema(parsed)
        if ok:
            return raw_out, latency_ms, False
        errs = schema_errs
    else:
        errs = [parse_err or "parse_error"]

    retry_prompt = build_category_retry_prompt(log_text, raw_out, errs)
    retry_out, retry_ms = generate_one(
        model, tokenizer, log_text, max_new_tokens=max_new_tokens, user_override=retry_prompt
    )
    return retry_out, round(latency_ms + retry_ms, 2), True


def log_to_mlflow(
    tracking_uri: str,
    experiment_name: str,
    run_name: str,
    params: dict[str, Any],
    metrics: dict[str, Any],
    out_dir: Path,
) -> None:
    import mlflow

    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)
    with mlflow.start_run(run_name=f"eval-{run_name}"):
        mlflow.log_params(params)
        flat_metrics = {
            "accuracy": metrics["overall"]["accuracy"],
            "macro_f1": metrics["overall"]["macro_f1"],
            "weighted_f1": metrics["overall"]["weighted_f1"],
            "standard_accuracy": metrics["standard"]["accuracy"],
            "ambiguous_accuracy": metrics["ambiguous"]["accuracy"],
        }
        so = metrics["structured_output"]
        for key in ("json_valid_rate", "schema_valid_rate", "verbatim_quote_rate", "all_evidence_verbatim_rate"):
            if so[key] is not None:
                flat_metrics[key] = so[key]
        lat = metrics["latency_ms"]
        if lat:
            flat_metrics["latency_mean_ms"] = lat["mean_ms"]
            flat_metrics["latency_p50_ms"] = lat["p50_ms"]
            flat_metrics["latency_p95_ms"] = lat["p95_ms"]
        mlflow.log_metrics(flat_metrics)
        mlflow.log_artifacts(str(out_dir), artifact_path=f"eval_{run_name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate base or QLoRA model on incident splits.")
    parser.add_argument("--mode", choices=("base", "adapter"), default="base")
    parser.add_argument("--model-name", type=str, default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--adapter-path", type=str, default=None)
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument("--run-name", type=str, default=None)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--limit", type=int, default=None, help="Optional cap for quick smoke tests")
    parser.add_argument("--no-4bit", action="store_true", help="Disable 4-bit quantization during eval")
    parser.add_argument(
        "--retry-invalid-schema",
        action="store_true",
        help="Retry once with explicit schema/category guidance when output fails validation",
    )
    parser.add_argument("--predictions-file", type=str, default=None, help="Score pre-generated JSONL offline (no GPU)")
    parser.add_argument("--log-mlflow", action="store_true")
    parser.add_argument("--mlflow-tracking-uri", type=str, default="sqlite:///mlflow.db")
    parser.add_argument("--experiment-name", type=str, default="network-incident-diagnosis")
    args = parser.parse_args()

    split_path = DATA_DIR / f"{args.split}.json"
    if not split_path.exists():
        raise FileNotFoundError(f"Missing split file: {split_path}")
    gold_rows = json.loads(split_path.read_text(encoding="utf-8"))
    if args.limit is not None:
        gold_rows = gold_rows[: args.limit]

    run_name = args.run_name or (f"qlora_{Path(args.adapter_path).name}" if args.mode == "adapter" and args.adapter_path else args.mode)
    out_dir = RESULTS_DIR / run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    predictions: list[dict[str, Any]] = []

    if args.predictions_file:
        pred_path = Path(args.predictions_file)
        print(f"Scoring offline predictions from {pred_path}...")
        with pred_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    predictions.append(json.loads(line))
    else:
        if args.mode == "adapter" and not args.adapter_path:
            raise ValueError("--adapter-path is required when --mode adapter")
        adapter_dir = str((ROOT_DIR / args.adapter_path).resolve()) if (args.adapter_path and not Path(args.adapter_path).is_absolute()) else args.adapter_path
        print(f"Loading model={args.model_name} mode={args.mode} adapter={adapter_dir or 'none'}...")
        model, tokenizer = load_model_and_tokenizer(
            args.model_name,
            adapter_dir if args.mode == "adapter" else None,
            use_4bit=not args.no_4bit,
        )

        # Warm up once before timing latency
        print("Running 1 warmup generation before timing...")
        _ = generate_one(model, tokenizer, gold_rows[0]["log"], max_new_tokens=64)

        print(f"Evaluating {len(gold_rows)} rows from {args.split}.json...")
        for idx, row in enumerate(gold_rows, start=1):
            raw_out, latency_ms, retried = generate_with_optional_retry(
                model,
                tokenizer,
                row["log"],
                max_new_tokens=args.max_new_tokens,
                retry_invalid_schema=args.retry_invalid_schema,
            )
            predictions.append({
                "id": row["id"],
                "split": args.split,
                "log": row["log"],
                "gold_category": row["category"],
                "is_ambiguous": bool(row.get("is_ambiguous", False)),
                "raw_output": raw_out,
                "latency_ms": latency_ms,
                "retried": retried,
            })
            if idx % 10 == 0 or idx == len(gold_rows):
                print(f"  Completed {idx}/{len(gold_rows)} (last latency={latency_ms:.0f}ms)")

    preds_out = out_dir / "predictions.jsonl"
    with preds_out.open("w", encoding="utf-8") as f:
        for rec in predictions:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    metrics = evaluate_predictions(predictions)
    metrics["run_name"] = run_name
    metrics["mode"] = "offline" if args.predictions_file else args.mode
    metrics["model_name"] = args.model_name if not args.predictions_file else "offline"
    metrics["adapter_path"] = args.adapter_path
    metrics["split"] = args.split
    metrics["split_sha256"] = sha256_file(split_path)

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    report_md = format_metrics_markdown(run_name, metrics)
    report_path = out_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8")

    print("\n" + report_md)
    print(f"Saved: {metrics_path}, {preds_out}, {report_path}")

    if args.log_mlflow:
        log_to_mlflow(
            tracking_uri=args.mlflow_tracking_uri,
            experiment_name=args.experiment_name,
            run_name=run_name,
            params={
                "mode": metrics["mode"],
                "model_name": metrics["model_name"],
                "adapter_path": args.adapter_path or "none",
                "split": args.split,
                "split_sha256": metrics["split_sha256"][:16],
                "max_new_tokens": args.max_new_tokens,
                "num_examples": len(predictions),
            },
            metrics=metrics,
            out_dir=out_dir,
        )
        print(f"Logged evaluation run 'eval-{run_name}' to MLflow ({args.mlflow_tracking_uri}).")


if __name__ == "__main__":
    main()
