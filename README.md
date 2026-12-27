# Network Incident Diagnosis with Fine-Tuned LLMs

[![CI](https://github.com/Charubha/network-incident-llm/actions/workflows/ci.yml/badge.svg)](https://github.com/Charubha/network-incident-llm/actions/workflows/ci.yml)
[![Pages](https://github.com/Charubha/network-incident-llm/actions/workflows/pages.yml/badge.svg)](https://charubha.github.io/network-incident-llm/)
[![Hugging Face](https://img.shields.io/badge/Hugging%20Face-qlora--v1-0F766E)](https://huggingface.co/Charubha/qwen2.5-1.5b-network-incident-qlora-v1)
[![License: MIT](https://img.shields.io/badge/License-MIT-475569)](LICENSE)

QLoRA instruction-tuning pipeline (`PyTorch`, `Transformers`, `PEFT`, `TRL`, `bitsandbytes`, `MLflow`) that fine-tunes `Qwen/Qwen2.5-1.5B-Instruct` to classify network incident logs into five fault categories and output structured JSON with verbatim log evidence and ordered troubleshooting steps.

- **Interactive evaluation console (GitHub Pages):** [charubha.github.io/network-incident-llm](https://charubha.github.io/network-incident-llm/)
- **Published adapter (`v1`):** [Charubha/qwen2.5-1.5b-network-incident-qlora-v1](https://huggingface.co/Charubha/qwen2.5-1.5b-network-incident-qlora-v1)
- **Colab T4 notebook:** [notebooks/train_and_eval_colab.ipynb](notebooks/train_and_eval_colab.ipynb)

> [!NOTE]
> All 600 incident logs (`420` train / `90` val / `90` test) are synthetic and have not been verified by a networking domain expert. This repository demonstrates a reproducible fine-tuning, evaluation, and guardrail workflow rather than a production SRE deployment.

---

## System Architecture

![System Architecture — Network Incident Diagnosis with QLoRA](docs/assets/architecture.svg)

---

## Benchmark Results (Test Set, n = 90)

Evaluated on 90 held-out synthetic logs (18 per category, 25 unseen templates, 20 ambiguous logs with distracting cues) on a Google Colab **Tesla T4** GPU. Full interactive charts, confusion matrices, and per-log outputs are available in the [GitHub Pages console](https://charubha.github.io/network-incident-llm/) and [results/comparison.md](results/comparison.md).

| Run | Accuracy | Macro F1 | Ambiguous Acc | Valid JSON | Valid Schema | Verbatim Evidence | P50 / P95 Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `keyword_baseline` | 36.7% (33/90) | 0.4796 | 20.0% (4/20) | N/A | N/A | N/A | N/A |
| `base` (`Qwen2.5-1.5B-Instruct`) | 42.2% (38/90) | 0.3444 | 45.0% (9/20) | 98.9% | 95.6% | 95.3% (205/215) | 9,735 / 13,435 ms |
| **`qlora_v1`** | **85.6% (77/90)** | **0.8660** | 75.0% (15/20) | **100.0%** | 97.8% | 98.3% (177/180) | 14,462 / 19,269 ms |
| **`qlora_v1_merged` (`fp16`)** | 84.4% (76/90) | 0.8414 | 70.0% (14/20) | **100.0%** | **100.0%** | 99.4% (174/175) | **3,997 / 5,937 ms** |
| `qlora_v2` | 83.3% (75/90) | 0.8429 | **80.0% (16/20)** | 98.9% | 97.8% | **100.0% (173/173)** | 14,368 / 19,303 ms |
| `qlora_v2_guarded` | 83.3% (75/90) | 0.8390 | **80.0% (16/20)** | 98.9% | 98.9% | **100.0% (173/173)** | 14,072 / 19,601 ms |

### Key Findings

- **Classification lift (`qlora_v1` vs `base`):** Macro F1 `+0.5216` (`0.3444 → 0.8660`), Accuracy `+43.3 pp` (`42.2% → 85.6%`), Ambiguous accuracy `+30.0 pp` (`45.0% → 75.0%`). Epoch 1 checkpoint was auto-selected (`val eval_loss = 0.9734`); epochs 2–3 overfit (`1.104`, `1.177`).
- **Latency optimization (`qlora_v1_merged` vs `qlora_v1`):** Merging LoRA weights into `fp16` reduced P50 latency **3.62×** (`14,462 ms → 3,997 ms`) and P95 **3.25×** (`19,269 ms → 5,937 ms`) — faster than the unmerged 4-bit base model — with `100.0%` valid JSON/schema and `−0.0246` Macro F1 shift.
- **Regularization & guardrails (`qlora_v2` / `qlora_v2_guarded`):** Lower LR (`1.0e-4`), higher dropout (`0.10`), and weight decay (`0.05`) raised ambiguous accuracy to `80.0%` and verbatim evidence to `100.0%`. A single corrective retry eliminated all `invalid_category` errors (`1 → 0`); one malformed JSON comma persisted on a log containing embedded double quotes (`INC-0556`).
- **Data integrity (`scripts/check_leakage.py`):** `PASS` — `0` duplicates, `0` cross-split entity or 6-gram overlaps, max token Jaccard `0.263 < 0.45`, max 3-gram Jaccard `0.120 < 0.25`, max TF-IDF cosine `0.393 < 0.45`.

### Per-Category F1 (n = 18 per class)

| Category | `base` | `qlora_v1` | `qlora_v1_merged` | `qlora_v2` |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 0.1818 | 0.8750 | **0.9091** | 0.8485 |
| `routing_or_bgp` | 0.4348 | **0.8824** | 0.8571 | **0.8824** |
| `firewall_or_acl` | 0.1818 | 0.8333 | **0.8780** | 0.8000 |
| `link_or_interface` | 0.8182 | **0.9189** | 0.8293 | **0.9189** |
| `dhcp_or_ip_conflict` | 0.1053 | **0.8205** | 0.7333 | 0.7647 |

---

## Diagnostic Inference & Guardrail Workflow

![Diagnostic Inference and Guardrail Workflow](docs/assets/workflow.svg)

---

## Sample Output (`qlora_v1`, Ambiguous Test Log `INC-0582`)

Input:
```text
2026-12-27T02:48:47Z clt-access-66 | INFO leases_avail=98 neighbor_ok=true | ERR switch_port=lan0 status=notconnect signal=none
```

Output (valid JSON, schema-compliant, verbatim evidence verified by `scripts/verify_output.py`):
```json
{
  "category": "link_or_interface",
  "probable_cause": "The port is physically disconnected or in maintenance mode.",
  "evidence": [
    "leases_avail=98 neighbor_ok=true",
    "signal=none"
  ],
  "troubleshooting_steps": [
    "Locate why lan0 is not connected (transceiver failure, cable break).",
    "Confirm duplex and flow control settings match the upstream switch."
  ]
}
```

---

## Quickstart

### Local Verification (Python 3.13, stdlib only)

```powershell
# Leakage, duplicate, schema, and verbatim-evidence checks
python scripts/check_leakage.py

# Regenerate LF-normalized SFT JSONL + SHA-256 manifest
python scripts/prepare_sft.py

# Rebuild comparison table, error analyses, diagrams, and Pages JSON
python scripts/compare_runs.py
python scripts/error_analysis.py --run qlora_v1
python scripts/generate_diagrams.py
python scripts/build_pages_data.py

# Run deterministic verifier on a single output
python scripts/verify_output.py --log "switch_port=lan0 status=notconnect" --output '{"category":"link_or_interface","probable_cause":"No physical link.","evidence":["status=notconnect"],"troubleshooting_steps":["Check cable."]}'

# Run unit tests
python -m unittest discover -s tests -v
```

### GPU Training & Benchmarking (Google Colab T4)

1. Open [notebooks/train_and_eval_colab.ipynb](notebooks/train_and_eval_colab.ipynb) and select **Runtime → Change runtime type → T4 GPU**.
2. Upload `data/`, `scripts/`, `configs/`, `tests/`, and `requirements.txt` as a zip when prompted in Cell 2.
3. Run Cells 1–7 for `base` + `qlora_v1`, or Cells 8–14 for merged `fp16` latency benchmarking (`scripts/benchmark_merged.py`), `qlora_v2` (`configs/qlora_v2.yaml`), and `qlora_v2_guarded` (`--retry-invalid-schema`).
4. Browse MLflow runs locally after downloading the SQLite store:

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

### Publishing an Adapter to Hugging Face Hub

Large binaries (`*.safetensors`, `tokenizer.json`, `*.db`, `*.zip`) are excluded via `.gitignore`.

```bash
pip install huggingface_hub
python scripts/publish_adapter.py --adapter-path adapters/v1 --repo-id <user>/<repo> --dry-run
HF_TOKEN=<write_token> python scripts/publish_adapter.py --adapter-path adapters/v1 --repo-id <user>/<repo>
```

---

## Repository Structure

```text
network-incident-llm/
├── .github/workflows/
│   ├── ci.yml                       # Leakage, manifest, diagram, Pages JSON & unit tests
│   └── pages.yml                    # GitHub Pages deployment from docs/
├── adapters/
│   ├── v1/                          # Primary checkpoint metadata + HF Model Card (0.8660 F1)
│   └── v2/                          # Regularization ablation metadata + Model Card (80% amb)
├── configs/
│   ├── qlora_v1.yaml                # QLoRA v1 hyperparameters (seed 42, LR 2e-4)
│   └── qlora_v2.yaml                # QLoRA v2 hyperparameters (LR 1e-4, dropout 0.10)
├── data/
│   ├── train.json | val.json | test.json
│   └── sft/                         # LF-normalized JSONL + SHA-256 manifest.json
├── docs/                            # Static GitHub Pages evaluation console
│   ├── assets/                      # Pure-white-background architecture & workflow SVGs
│   ├── data/                        # Real exported benchmarks.json & predictions.json
│   ├── index.html | styles.css | app.js
│   └── .nojekyll
├── notebooks/
│   └── train_and_eval_colab.ipynb   # Colab T4 training, merge & eval notebook
├── results/
│   ├── base/ | keyword_baseline/
│   ├── qlora_v1/ | qlora_v1_merged/
│   ├── qlora_v2/ | qlora_v2_guarded/
│   └── comparison.md                # 6-run summary table
├── scripts/
│   ├── generate_data.py | templates_train.py | templates_val_test.py
│   ├── check_leakage.py | prepare_sft.py | prompt_utils.py
│   ├── train_qlora.py | evaluate.py | benchmark_merged.py | predict.py
│   ├── verify_output.py | error_analysis.py | compare_runs.py | metrics.py
│   ├── generate_diagrams.py | build_pages_data.py | publish_adapter.py
│   └── keyword_baseline.py
├── tests/
│   └── test_pipeline.py             # Stdlib unit tests (prompts, metrics, verifier, hashes)
├── LICENSE                          # MIT
├── requirements.txt
└── README.md
```

---

## Limitations & Production Roadmap

| Area | Current Scope (Verified PoC) | Production Requirement |
| --- | --- | --- |
| **Data** | 600 synthetic logs, 5 balanced classes | Anonymized real tickets/syslog, PII scrubbing, expert gold set, time-based splits, `unknown` class |
| **Serving** | Merged `fp16` Colab T4 (`4.0 s` P50) | `vLLM` / `SGLang` behind authenticated FastAPI, continuous batching, `< 1 s` P95 SLA |
| **Output safety** | Optional 1-shot retry + `verify_output.py` | Grammar/JSON-schema constrained decoding (`0%` delimiter errors) + mandatory evidence gate |
| **Operations** | Local MLflow SQLite + CI + static Pages | Shadow mode, human override feedback loop, centralized MLflow registry, drift monitoring |

---

## License

MIT — see [LICENSE](LICENSE).
