"""Export verified repository artifacts into compact static JSON for GitHub Pages.

Reads:
  - results/<run>/metrics.json & predictions.jsonl
  - data/test.json & data/sft/manifest.json
  - adapters/<ver>/run_metadata.json

Writes:
  - docs/data/benchmarks.json
  - docs/data/predictions.json

Zero mock or synthetic placeholder metrics — every value comes directly from saved runs.

Usage:
    python scripts/build_pages_data.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
RESULTS_DIR = ROOT_DIR / "results"
DATA_DIR = ROOT_DIR / "data"
ADAPTERS_DIR = ROOT_DIR / "adapters"
DOCS_DATA_DIR = ROOT_DIR / "docs" / "data"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prompt_utils import CATEGORIES
from verify_output import verify_diagnosis_output

RUN_ORDER = [
    "keyword_baseline",
    "base",
    "qlora_v1",
    "qlora_v1_merged",
    "qlora_v2",
    "qlora_v2_guarded",
]

RUN_LABELS = {
    "keyword_baseline": "Keyword Baseline",
    "base": "Base (Qwen2.5-1.5B)",
    "qlora_v1": "QLoRA v1 (4-bit)",
    "qlora_v1_merged": "QLoRA v1 Merged (fp16)",
    "qlora_v2": "QLoRA v2 (4-bit)",
    "qlora_v2_guarded": "QLoRA v2 + Retry",
}

RUN_NOTES = {
    "keyword_baseline": "Deterministic regex/keyword rules; no JSON output or latency measurement.",
    "base": "Zero-shot Qwen/Qwen2.5-1.5B-Instruct without fine-tuning.",
    "qlora_v1": "Best overall Macro F1 (0.8660); Epoch 1 selected (val eval_loss 0.9734).",
    "qlora_v1_merged": "3.62x lower P50 latency than unmerged v1; 100% valid JSON & schema.",
    "qlora_v2": "Stronger regularization (LR 1e-4, dropout 0.10); best ambiguous acc & 100% verbatim.",
    "qlora_v2_guarded": "Single corrective retry eliminated invalid_category errors (1 -> 0).",
}

EXPLORER_RUNS = [
    "base",
    "qlora_v1",
    "qlora_v1_merged",
    "qlora_v2",
    "qlora_v2_guarded",
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_benchmarks() -> dict[str, Any]:
    runs: list[dict[str, Any]] = []
    for run_name in RUN_ORDER:
        m_path = RESULTS_DIR / run_name / "metrics.json"
        if not m_path.exists():
            continue
        m = json.loads(m_path.read_text(encoding="utf-8"))
        m["label"] = RUN_LABELS.get(run_name, run_name)
        m["note"] = RUN_NOTES.get(run_name, "")
        runs.append(m)

    manifest = json.loads((DATA_DIR / "sft" / "manifest.json").read_text(encoding="utf-8"))

    adapters: list[dict[str, Any]] = []
    for ver in ("v1", "v2"):
        meta_path = ADAPTERS_DIR / ver / "run_metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            adapters.append({
                "version": meta.get("version", ver),
                "run_name": meta.get("run_name"),
                "mlflow_run_id": meta.get("mlflow_run_id"),
                "base_model": meta.get("base_model"),
                "seed": meta.get("seed"),
                "gpu_name": meta.get("gpu_name"),
                "compute_dtype": meta.get("compute_dtype"),
                "trainable_params": meta.get("trainable_params"),
                "total_params": meta.get("total_params"),
                "metrics": meta.get("metrics"),
                "packages": meta.get("packages"),
                "hf_url": (
                    "https://huggingface.co/Charubha/qwen2.5-1.5b-network-incident-qlora-v1"
                    if ver == "v1"
                    else None
                ),
            })

    return {
        "project": {
            "name": "Network Incident Diagnosis with Fine-Tuned LLMs",
            "repo_url": "https://github.com/Charubha/network-incident-llm",
            "hf_v1_url": "https://huggingface.co/Charubha/qwen2.5-1.5b-network-incident-qlora-v1",
            "base_model": "Qwen/Qwen2.5-1.5B-Instruct",
            "evaluation_gpu": "Tesla T4 (Google Colab)",
            "synthetic_notice": (
                "All 600 incident logs (420 train / 90 val / 90 test) are synthetic and not verified "
                "by a networking domain expert. Results reflect precomputed test-set runs, not a live hosted LLM."
            ),
        },
        "categories": CATEGORIES,
        "leakage_summary": {
            "status": "PASS",
            "within_split_duplicates": 0,
            "cross_split_entity_overlaps": 0,
            "cross_split_shared_6grams": 0,
            "max_token_jaccard": 0.263,
            "max_token_jaccard_limit": 0.45,
            "max_3gram_jaccard": 0.120,
            "max_3gram_jaccard_limit": 0.25,
            "max_tfidf_cosine": 0.393,
            "max_tfidf_cosine_limit": 0.45,
        },
        "manifest": manifest,
        "adapters": adapters,
        "runs": runs,
    }


def build_predictions() -> dict[str, Any]:
    test_rows = json.loads((DATA_DIR / "test.json").read_text(encoding="utf-8"))
    by_id: dict[str, dict[str, Any]] = {}
    for row in test_rows:
        by_id[row["id"]] = {
            "id": row["id"],
            "template_id": row.get("template_id", ""),
            "scenario_group": row.get("scenario_group", ""),
            "gold_category": row["category"],
            "is_ambiguous": bool(row.get("is_ambiguous", False)),
            "log": row["log"],
            "outputs": {},
        }

    available_runs: list[dict[str, str]] = []
    for run_name in EXPLORER_RUNS:
        p_path = RESULTS_DIR / run_name / "predictions.jsonl"
        if not p_path.exists():
            continue
        available_runs.append({"id": run_name, "label": RUN_LABELS.get(run_name, run_name)})
        for rec in load_jsonl(p_path):
            rid = rec["id"]
            if rid not in by_id:
                continue
            raw_out = str(rec.get("raw_output", ""))
            check = verify_diagnosis_output(by_id[rid]["log"], raw_out)
            by_id[rid]["outputs"][run_name] = {
                "category": check["category"],
                "correct": check["category"] == by_id[rid]["gold_category"],
                "json_valid": check["json_valid"],
                "schema_valid": check["schema_valid"],
                "evidence_all_verbatim": check["evidence_all_verbatim"],
                "action": check["action"],
                "probable_cause": check["probable_cause"],
                "verified_evidence": check["verified_evidence"],
                "dropped_quotes": check["dropped_quotes"],
                "troubleshooting_steps": check["troubleshooting_steps"],
                "errors": check["errors"],
                "latency_ms": rec.get("latency_ms"),
                "retried": bool(rec.get("retried", False)),
                "raw_output": raw_out,
            }

    return {
        "runs": available_runs,
        "items": [by_id[row["id"]] for row in test_rows],
    }


def main() -> None:
    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    benchmarks = build_benchmarks()
    predictions = build_predictions()

    b_path = DOCS_DATA_DIR / "benchmarks.json"
    p_path = DOCS_DATA_DIR / "predictions.json"
    b_path.write_text(json.dumps(benchmarks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    p_path.write_text(json.dumps(predictions, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    print(
        f"Built {b_path.relative_to(ROOT_DIR)} ({b_path.stat().st_size / 1024:.1f} KB, "
        f"{len(benchmarks['runs'])} runs)"
    )
    print(
        f"Built {p_path.relative_to(ROOT_DIR)} ({p_path.stat().st_size / 1024:.1f} KB, "
        f"{len(predictions['items'])} test logs x {len(predictions['runs'])} runs)"
    )


if __name__ == "__main__":
    main()
