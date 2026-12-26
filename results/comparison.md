# Model Comparison (Test Set Benchmarks)

| Run | Accuracy | Macro F1 | Ambiguous Acc | Valid JSON | Valid Schema | Verbatim Evidence | P50 Latency | P95 Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base` | 42.2% | 0.3444 | 45.0% | 98.9% | 95.6% | 95.3% | 9735 ms | 13435 ms |
| `keyword_baseline` | 36.7% | 0.4796 | 20.0% | N/A | N/A | N/A | N/A | N/A |
| `qlora_v1` | 85.6% | 0.8660 | 75.0% | 100.0% | 97.8% | 98.3% | 14462 ms | 19269 ms |
| `qlora_v1_merged` | 84.4% | 0.8414 | 70.0% | 100.0% | 100.0% | 99.4% | 3997 ms | 5937 ms |
| `qlora_v2` | 83.3% | 0.8429 | 80.0% | 98.9% | 97.8% | 100.0% | 14368 ms | 19303 ms |
| `qlora_v2_guarded` | 83.3% | 0.8390 | 80.0% | 98.9% | 98.9% | 100.0% | 14072 ms | 19601 ms |

## Delta: `qlora_v2_guarded` vs `base`

- **Macro F1:** +0.4946
- **Accuracy:** +41.1 pp
- **Ambiguous accuracy:** +35.0 pp
- **Valid schema rate:** +3.3 pp
- **Verbatim evidence rate:** +4.6 pp
