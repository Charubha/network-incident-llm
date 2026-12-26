"""Merge a versioned QLoRA adapter into the base model and benchmark latency/quality.

Compares merged fp16/bf16 inference against the unmerged 4-bit PEFT baseline run.
Run on an NVIDIA GPU machine (e.g., Google Colab or Kaggle T4).

Usage:
    python scripts/benchmark_merged.py \
      --adapter-path adapters/v1 \
      --run-name qlora_v1_merged \
      --compare-to qlora_v1 \
      --log-mlflow
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from evaluate import generate_with_optional_retry, log_to_mlflow
from metrics import evaluate_predictions, format_metrics_markdown


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_merged_model(
    model_name: str,
    adapter_path: str,
    save_merged_dir: str | None = None,
) -> tuple[Any, Any, str]:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError(
            "No CUDA GPU detected. Run this benchmark on a GPU environment "
            "(e.g., Google Colab or Kaggle T4) using notebooks/train_and_eval_colab.ipynb."
        )

    major_cc = torch.cuda.get_device_capability(0)[0]
    compute_dtype = torch.bfloat16 if (major_cc >= 8 and torch.cuda.is_bf16_supported()) else torch.float16

    tokenizer = AutoTokenizer.from_pretrained(adapter_path)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    base_model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=compute_dtype,
        device_map="auto",
    )
    peft_model = PeftModel.from_pretrained(base_model, adapter_path)
    merged_model = peft_model.merge_and_unload()
    merged_model.eval()

    if save_merged_dir:
        out_dir = Path(save_merged_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        merged_model.save_pretrained(str(out_dir))
        tokenizer.save_pretrained(str(out_dir))
        print(f"Saved merged model to {out_dir}")

    return merged_model, tokenizer, str(compute_dtype)


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge QLoRA adapter and benchmark latency/metrics.")
    parser.add_argument("--model-name", type=str, default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--adapter-path", type=str, required=True)
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument("--run-name", type=str, default=None)
    parser.add_argument("--compare-to", type=str, default=None, help="Existing results/<run> name to compare latency against")
    parser.add_argument("--save-merged-dir", type=str, default=None, help="Optional directory to save merged weights")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--retry-invalid-schema", action="store_true")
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

    adapter_dir = (
        str((ROOT_DIR / args.adapter_path).resolve())
        if not Path(args.adapter_path).is_absolute()
        else args.adapter_path
    )
    run_name = args.run_name or f"qlora_{Path(args.adapter_path).name}_merged"
    out_dir = RESULTS_DIR / run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Merging adapter={adapter_dir} into base={args.model_name}...")
    model, tokenizer, compute_dtype = load_merged_model(
        args.model_name, adapter_dir, save_merged_dir=args.save_merged_dir
    )

    print("Running 1 warmup generation before timing...")
    _ = generate_with_optional_retry(model, tokenizer, gold_rows[0]["log"], max_new_tokens=64)

    predictions: list[dict[str, Any]] = []
    print(f"Benchmarking {len(gold_rows)} rows from {args.split}.json (merged {compute_dtype})...")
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
    with preds_out.open("w", encoding="utf-8", newline="\n") as f:
        for rec in predictions:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    metrics = evaluate_predictions(predictions)
    metrics["run_name"] = run_name
    metrics["mode"] = f"merged_{compute_dtype}"
    metrics["model_name"] = args.model_name
    metrics["adapter_path"] = args.adapter_path
    metrics["split"] = args.split
    metrics["split_sha256"] = sha256_file(split_path)

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8", newline="\n")

    report_md = format_metrics_markdown(run_name, metrics)
    if args.compare_to:
        ref_path = RESULTS_DIR / args.compare_to / "metrics.json"
        if ref_path.exists():
            ref = json.loads(ref_path.read_text(encoding="utf-8"))
            ref_lat = ref.get("latency_ms") or {}
            cur_lat = metrics.get("latency_ms") or {}
            if ref_lat.get("p50_ms") and cur_lat.get("p50_ms"):
                p50_speedup = ref_lat["p50_ms"] / cur_lat["p50_ms"]
                p95_speedup = ref_lat["p95_ms"] / cur_lat["p95_ms"]
                report_md += (
                    f"\n## Speedup vs `{args.compare_to}` (unmerged)\n\n"
                    f"- **P50 latency:** {ref_lat['p50_ms']:.0f} ms -> {cur_lat['p50_ms']:.0f} ms (**{p50_speedup:.2f}x**)\n"
                    f"- **P95 latency:** {ref_lat['p95_ms']:.0f} ms -> {cur_lat['p95_ms']:.0f} ms (**{p95_speedup:.2f}x**)\n"
                    f"- **Macro F1 delta:** {metrics['overall']['macro_f1'] - ref['overall']['macro_f1']:+.4f}\n"
                )

    report_path = out_dir / "report.md"
    report_path.write_text(report_md, encoding="utf-8", newline="\n")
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
                "adapter_path": args.adapter_path,
                "split": args.split,
                "split_sha256": metrics["split_sha256"][:16],
                "max_new_tokens": args.max_new_tokens,
                "retry_invalid_schema": args.retry_invalid_schema,
                "num_examples": len(predictions),
            },
            metrics=metrics,
            out_dir=out_dir,
        )
        print(f"Logged merged benchmark run 'eval-{run_name}' to MLflow.")


if __name__ == "__main__":
    main()
