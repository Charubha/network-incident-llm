---
base_model: Qwen/Qwen2.5-1.5B-Instruct
library_name: peft
pipeline_tag: text-generation
tags:
- base_model:adapter:Qwen/Qwen2.5-1.5B-Instruct
- qlora
- lora
- sft
- trl
- transformers
- network-incident-diagnosis
- synthetic-data
---

# Qwen2.5-1.5B-Instruct — Network Incident Diagnosis (QLoRA `v2`, Regularization Ablation)

> **Data notice:** All training, validation, and test incident logs are synthetic and have not been verified by a networking domain expert. This adapter is for benchmarking and research, not production incident response.

`v2` is a regularization ablation trained from [`Qwen/Qwen2.5-1.5B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) on the exact same frozen `data/sft/*` splits as `v1` to address post-Epoch-1 overfitting observed in `v1` (`val eval_loss`: `0.9734` → `1.104` → `1.177`).

- **Checkpoint role:** Regularization ablation (`v1` remains the primary published checkpoint with highest Macro F1: `0.8660`; `v1_merged` achieves lowest latency: `3,997 ms` P50).
- **Source repository:** https://github.com/Charubha/network-incident-llm
- **Config:** `configs/qlora_v2.yaml`
- **MLflow run ID:** `aace040bea854348bb23be2a3d15069c`

## Evaluation Results (90 Synthetic Test Logs, Colab Tesla T4)

| Run | Accuracy | Macro F1 | Ambiguous Acc (n=20) | Valid JSON | Valid Schema | Verbatim Evidence | P50 / P95 Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base` | 42.2% (38/90) | 0.3444 | 45.0% (9/20) | 98.9% | 95.6% | 95.3% | 9,735 / 13,435 ms |
| `qlora_v1` (primary) | **85.6% (77/90)** | **0.8660** | 75.0% (15/20) | **100.0%** | 97.8% | 98.3% | 14,462 / 19,269 ms |
| `qlora_v2` (this adapter) | 83.3% (75/90) | 0.8429 | **80.0% (16/20)** | 98.9% | 97.8% | **100.0% (173/173)** | 14,368 / 19,303 ms |
| `qlora_v2_guarded` (1 retry) | 83.3% (75/90) | 0.8390 | **80.0% (16/20)** | 98.9% | **98.9%** | **100.0% (173/173)** | 14,072 / 19,601 ms |

### Per-Category F1 (n=18 per class)

| Category | `qlora_v1` F1 | `qlora_v2` F1 | Precision (`v2`) | Recall (`v2`) |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | **0.8750** | 0.8485 | 0.9333 | 0.7778 |
| `routing_or_bgp` | **0.8824** | **0.8824** | 0.9375 | 0.8333 |
| `firewall_or_acl` | **0.8333** | 0.8000 | 0.7273 | 0.8889 |
| `link_or_interface` | **0.9189** | **0.9189** | 0.8947 | 0.9444 |
| `dhcp_or_ip_conflict` | **0.8205** | 0.7647 | 0.8125 | 0.7222 |

## Training Summary

- **Dataset:** 600 synthetic logs (`420` train / `90` val / `90` test), identical splits and SHA-256 hashes to `v1`.
- **Quantization:** 4-bit NF4 double-quant (`bitsandbytes`), `torch.float16` compute on Tesla T4.
- **LoRA:** `r=16`, `lora_alpha=32`, `lora_dropout=0.10`, `bias=none`, target modules `q/k/v/o/gate/up/down_proj`.
- **Trainable parameters:** `18,464,768 / 907,081,216` (`2.04%`).
- **Optimization:** `paged_adamw_8bit`, LR `1.0e-4`, cosine schedule, `warmup_ratio=0.10`, `weight_decay=0.05`, `2` epochs, half-epoch eval/save (`eval_steps=13`, `save_steps=13`), seed `42`.
- **Final metrics:** `train_loss=1.3101`, `eval_loss=1.0085`, `train_runtime_sec=489.08`.
- **Manifest SHA-256:**
  - `train.jsonl`: `f6d681c616587feb2d9436842edcfb53256c1498004201821c1810880d9c366b`
  - `val.jsonl`: `458227e26b6a168d4f5e1b3a0ab1e15497bf25f3d9225c86abdfc28b57afc559`
  - `system_prompt`: `ee6ed0a95d2b023e8baeaa7c7719474af8468ce126d6aaa4aace0063184b6ef1`

## Findings & Limitations

- Stronger regularization lifted **ambiguous-log accuracy** (`75.0% → 80.0%`) and **verbatim evidence grounding** (`98.3% → 100.0%`), but reduced overall Macro F1 slightly (`0.8660 → 0.8429`).
- A single corrective retry (`qlora_v2_guarded`) eliminated all `invalid_category` errors (`1 → 0`); one JSON delimiter error (`Expecting ',' delimiter`) persisted, which requires grammar/schema-constrained decoding at serving time.
- Trained and evaluated solely on synthetic logs; requires domain-expert labeling and real log validation prior to operational deployment.
- Weight binaries (`adapter_model.safetensors`, `tokenizer.json`) are kept out of Git via `.gitignore`; `v1` is published on Hugging Face Hub.

## Framework Versions

- `torch`: `2.14.1+cu130`
- `transformers`: `5.24.1`
- `peft`: `0.22.0`
- `trl`: `1.20.0`
- `mlflow`: `3.19.0`
