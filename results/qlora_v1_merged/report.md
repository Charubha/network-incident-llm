# Evaluation Report: `qlora_v1_merged`

- **Examples evaluated:** 90
- **Accuracy:** 76/90 (84.4%)
- **Macro F1:** **0.8414**
- **Weighted F1:** 0.8414
- **Standard logs accuracy / macro F1:** 88.6% / 0.8869 (n=70)
- **Ambiguous logs accuracy / macro F1:** 70.0% / 0.6788 (n=20)
- **Valid JSON rate:** 100.0%
- **Valid schema rate:** 100.0%
- **Verbatim evidence quote rate:** 99.4% (174/175 quotes)
- **All-evidence-verbatim rate:** 98.9%
- **Latency (ms/example):** mean=4270.15, P50=3997.22, P95=5937.03

## Per-Category Metrics

| Category | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 1.0000 | 0.8333 | 0.9091 | 18 |
| `routing_or_bgp` | 0.8824 | 0.8333 | 0.8571 | 18 |
| `firewall_or_acl` | 0.7826 | 1.0000 | 0.8780 | 18 |
| `link_or_interface` | 0.7391 | 0.9444 | 0.8293 | 18 |
| `dhcp_or_ip_conflict` | 0.9167 | 0.6111 | 0.7333 | 18 |

## Confusion Matrix (gold -> predicted)

- `dns_failure` -> `dns_failure`: 15, `routing_or_bgp`: 1, `dhcp_or_ip_conflict`: 1, `firewall_or_acl`: 1
- `routing_or_bgp` -> `routing_or_bgp`: 15, `link_or_interface`: 3
- `firewall_or_acl` -> `firewall_or_acl`: 18
- `link_or_interface` -> `link_or_interface`: 17, `firewall_or_acl`: 1
- `dhcp_or_ip_conflict` -> `dhcp_or_ip_conflict`: 11, `firewall_or_acl`: 3, `link_or_interface`: 3, `routing_or_bgp`: 1
