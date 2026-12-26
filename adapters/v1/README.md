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

# Qwen2.5-1.5B-Instruct — Network Incident Diagnosis (QLoRA `v1`)

> **Important disclaimer:** All training, validation, and test incident logs are **100% synthetic** and have **not** been verified by a networking domain expert. This adapter is for learning, benchmarking, and portfolio demonstration—not production incident response.

QLoRA adapter (`v1`) fine-tuned on top of [`Qwen/Qwen2.5-1.5B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) to classify raw network incident logs into 5 categories and return structured JSON containing a concise diagnosis, **verbatim evidence quotes**, and ordered troubleshooting steps.

- **Source repository:** https://github.com/Charubha/network-incident-llm
- **Categories:** `dns_failure`, `routing_or_bgp`, `firewall_or_acl`, `link_or_interface`, `dhcp_or_ip_conflict`
- **MLflow run ID:** `22f8985b1fb941a78ca27a2f25a37d68`

## Benchmark Results (90 Synthetic Test Logs, Colab Tesla T4)

| Model | Accuracy | Macro F1 | Ambiguous Acc (n=20) | Valid JSON | Valid Schema | Verbatim Evidence | P50 / P95 Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `keyword_baseline` | 36.7% (33/90) | 0.4796 | 20.0% (4/20) | N/A | N/A | N/A | N/A |
| `Qwen2.5-1.5B-Instruct` (base) | 42.2% (38/90) | 0.3444 | 45.0% (9/20) | 98.9% | 95.6% | 95.3% | 9.7s / 13.4s |
| **`qlora_v1` (this adapter)** | **85.6% (77/90)** | **0.8660** | **75.0% (15/20)** | **100.0%** | **97.8%** | **98.3%** | 14.5s / 19.3s |

**Delta vs base:** Macro F1 **+0.5216** | Accuracy **+43.3 pp** | Ambiguous accuracy **+30.0 pp** | Valid schema **+2.2 pp** | Verbatim evidence **+3.0 pp**.

### Per-Category F1 (n=18 per class)

| Category | Base F1 | `qlora_v1` F1 | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 0.1818 | **0.8750** | 1.0000 | 0.7778 |
| `routing_or_bgp` | 0.4348 | **0.8824** | 0.9375 | 0.8333 |
| `firewall_or_acl` | 0.1818 | **0.8333** | 0.8333 | 0.8333 |
| `link_or_interface` | 0.8182 | **0.9189** | 0.8947 | 0.9444 |
| `dhcp_or_ip_conflict` | 0.1053 | **0.8205** | 0.7619 | 0.8889 |

## Training Summary

- **Dataset:** 600 synthetic logs with strict template/entity/n-gram leakage checks (`420` train / `90` val / `90` test; `0` duplicates, max TF-IDF cosine `0.393 < 0.45`).
- **Quantization:** 4-bit NF4 double-quant (`bitsandbytes`), `torch.float16` compute on Tesla T4.
- **LoRA:** `r=16`, `lora_alpha=32`, `lora_dropout=0.05`, all attention + MLP projections (`q/k/v/o/gate/up/down_proj`).
- **Trainable parameters:** `18,464,768 / 907,081,216` (`2.04%`).
- **Optimization:** `paged_adamw_8bit`, LR `2.0e-4`, cosine schedule, effective batch size `16`, seed `42`, best checkpoint selected at **Epoch 1** (`val eval_loss = 0.9734`).
- **Training runtime:** `690.2s` (~11.5 min on Colab T4).
- **Manifest SHA-256:**
  - `train.jsonl`: `f6d681c616587feb2d9436842edcfb53256c1498004201821c1810880d9c366b`
  - `val.jsonl`: `458227e26b6a168d4f5e1b3a0ab1e15497bf25f3d9225c86abdfc28b57afc559`
  - `system_prompt`: `ee6ed0a95d2b023e8baeaa7c7719474af8468ce126d6aaa4aace0063184b6ef1`

## Usage

```python
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

base_id = "Qwen/Qwen2.5-1.5B-Instruct"
adapter_id = "Charubha/qwen2.5-1.5b-network-incident-qlora-v1"  # or local "adapters/v1"

tokenizer = AutoTokenizer.from_pretrained(adapter_id)
base_model = AutoModelForCausalLM.from_pretrained(
    base_id,
    torch_dtype=torch.float16,
    device_map="auto",
)
model = PeftModel.from_pretrained(base_model, adapter_id).eval()

messages = [
    {
        "role": "system",
        "content": (
            "You are a senior network reliability engineer. Given a single network incident log or engineer note, "
            "diagnose the root cause strictly from the evidence inside the log.\n"
            "Respond ONLY with a valid JSON object containing exactly these keys:\n"
            '- "category": one of ["dns_failure", "routing_or_bgp", "firewall_or_acl", "link_or_interface", "dhcp_or_ip_conflict"]\n'
            '- "probable_cause": concise one-sentence root-cause diagnosis\n'
            '- "evidence": non-empty list of exact quotes copied verbatim from the input log\n'
            '- "troubleshooting_steps": non-empty list of ordered troubleshooting actions\n'
            "Do not include markdown fences or extra commentary outside the JSON object."
        ),
    },
    {
        "role": "user",
        "content": "Diagnose the following network incident log and return only valid JSON:\n\nCounter 'deny-db-eastwest' +184 for 10.60.12.15 -> 10.60.12.40:5432.",
    },
]

prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
out = model.generate(**inputs, max_new_tokens=256, do_sample=False)
print(tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True))
```

## Known Limitations

- **Synthetic domain gap:** Performance on real production logs will be lower and requires domain-expert validation and fine-tuning on real anonymized tickets/logs.
- **Unseen phrasing edge cases:** On the 90-log test set, 2 `dns_failure` logs mentioning `"TLS handshake"` produced the out-of-schema label `"tls_failure"` (mitigable with schema-validated retry or constrained decoding).
- **Overfitting after Epoch 1:** Epochs 2 and 3 degraded validation loss (`1.104`, `1.177`); addressed in `configs/qlora_v2.yaml`.
- **Unmerged latency overhead:** 4-bit PEFT inference adds ~4.7s P50 latency over the base model on T4.

## Framework Versions

- `torch`: `2.14.1+cu130`
- `transformers`: `5.24.1`
- `peft`: `0.22.0`
- `trl`: `1.20.0`
- `mlflow`: `3.19.0`
