# Model Comparison (Test Set Benchmarks)

| Run | Accuracy | Macro F1 | Ambiguous Acc | Valid JSON | Valid Schema | Verbatim Evidence | P50 Latency | P95 Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base` | 42.2% | 0.3444 | 45.0% | 98.9% | 95.6% | 95.3% | 9735 ms | 13435 ms |
| `keyword_baseline` | 36.7% | 0.4796 | 20.0% | N/A | N/A | N/A | N/A | N/A |
| `qlora_v1` | 85.6% | 0.8660 | 75.0% | 100.0% | 97.8% | 98.3% | 14462 ms | 19269 ms |

## Delta: `qlora_v1` vs `base`

- **Macro F1:** +0.5216
- **Accuracy:** +43.3 pp
- **Ambiguous accuracy:** +30.0 pp
- **Valid schema rate:** +2.2 pp
- **Verbatim evidence rate:** +3.0 pp
