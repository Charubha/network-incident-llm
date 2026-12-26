# Evaluation Report: `qlora_v2`

- **Examples evaluated:** 90
- **Accuracy:** 75/90 (83.3%)
- **Macro F1:** **0.8429**
- **Weighted F1:** 0.8429
- **Standard logs accuracy / macro F1:** 84.3% / 0.8565 (n=70)
- **Ambiguous logs accuracy / macro F1:** 80.0% / 0.7944 (n=20)
- **Valid JSON rate:** 98.9%
- **Valid schema rate:** 97.8%
- **Verbatim evidence quote rate:** 100.0% (173/173 quotes)
- **All-evidence-verbatim rate:** 98.9%
- **Latency (ms/example):** mean=14394.77, P50=14368.22, P95=19303.28

## Per-Category Metrics

| Category | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 0.9333 | 0.7778 | 0.8485 | 18 |
| `routing_or_bgp` | 0.9375 | 0.8333 | 0.8824 | 18 |
| `firewall_or_acl` | 0.7273 | 0.8889 | 0.8000 | 18 |
| `link_or_interface` | 0.8947 | 0.9444 | 0.9189 | 18 |
| `dhcp_or_ip_conflict` | 0.8125 | 0.7222 | 0.7647 | 18 |

## Confusion Matrix (gold -> predicted)

- `dns_failure` -> `dns_failure`: 14, `dhcp_or_ip_conflict`: 3, `invalid`: 1
- `routing_or_bgp` -> `routing_or_bgp`: 15, `link_or_interface`: 2, `firewall_or_acl`: 1
- `firewall_or_acl` -> `firewall_or_acl`: 16, `dns_failure`: 1, `invalid`: 1
- `link_or_interface` -> `link_or_interface`: 17, `firewall_or_acl`: 1
- `dhcp_or_ip_conflict` -> `dhcp_or_ip_conflict`: 13, `firewall_or_acl`: 4, `routing_or_bgp`: 1

## Structured-Output Errors

- `json_decode_error: Expecting ',' delimiter`: 1
- `invalid_category`: 1
