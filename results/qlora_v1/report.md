# Evaluation Report: `qlora_v1`

- **Examples evaluated:** 90
- **Accuracy:** 77/90 (85.6%)
- **Macro F1:** **0.8660**
- **Weighted F1:** 0.8660
- **Standard logs accuracy / macro F1:** 88.6% / 0.8993 (n=70)
- **Ambiguous logs accuracy / macro F1:** 75.0% / 0.7533 (n=20)
- **Valid JSON rate:** 100.0%
- **Valid schema rate:** 97.8%
- **Verbatim evidence quote rate:** 98.3% (177/180 quotes)
- **All-evidence-verbatim rate:** 96.7%
- **Latency (ms/example):** mean=14663.68, P50=14461.96, P95=19269.04

## Per-Category Metrics

| Category | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 1.0000 | 0.7778 | 0.8750 | 18 |
| `routing_or_bgp` | 0.9375 | 0.8333 | 0.8824 | 18 |
| `firewall_or_acl` | 0.8333 | 0.8333 | 0.8333 | 18 |
| `link_or_interface` | 0.8947 | 0.9444 | 0.9189 | 18 |
| `dhcp_or_ip_conflict` | 0.7619 | 0.8889 | 0.8205 | 18 |

## Confusion Matrix (gold -> predicted)

- `dns_failure` -> `dns_failure`: 14, `invalid`: 2, `dhcp_or_ip_conflict`: 2
- `routing_or_bgp` -> `routing_or_bgp`: 15, `link_or_interface`: 2, `firewall_or_acl`: 1
- `firewall_or_acl` -> `firewall_or_acl`: 15, `dhcp_or_ip_conflict`: 3
- `link_or_interface` -> `link_or_interface`: 17, `firewall_or_acl`: 1
- `dhcp_or_ip_conflict` -> `dhcp_or_ip_conflict`: 16, `firewall_or_acl`: 1, `routing_or_bgp`: 1

## Structured-Output Errors

- `invalid_category`: 2
