# Evaluation Report: `keyword_baseline`

- **Examples evaluated:** 90
- **Accuracy:** 33/90 (36.7%)
- **Macro F1:** **0.4796**
- **Weighted F1:** 0.4796
- **Standard logs accuracy / macro F1:** 41.4% / 0.5307 (n=70)
- **Ambiguous logs accuracy / macro F1:** 20.0% / 0.2705 (n=20)
- **Valid JSON rate:** N/A
- **Valid schema rate:** N/A
- **Verbatim evidence quote rate:** N/A (0/0 quotes)
- **All-evidence-verbatim rate:** N/A
- **Latency (ms/example):** N/A

## Per-Category Metrics

| Category | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 0.8182 | 0.5000 | 0.6207 | 18 |
| `routing_or_bgp` | 0.7143 | 0.2778 | 0.4000 | 18 |
| `firewall_or_acl` | 0.7500 | 0.5000 | 0.6000 | 18 |
| `link_or_interface` | 0.5455 | 0.3333 | 0.4138 | 18 |
| `dhcp_or_ip_conflict` | 1.0000 | 0.2222 | 0.3636 | 18 |

## Confusion Matrix (gold -> predicted)

- `dns_failure` -> `dns_failure`: 9, `uncertain`: 8, `routing_or_bgp`: 1
- `routing_or_bgp` -> `uncertain`: 9, `routing_or_bgp`: 5, `link_or_interface`: 2, `dns_failure`: 2
- `firewall_or_acl` -> `firewall_or_acl`: 9, `uncertain`: 9
- `link_or_interface` -> `uncertain`: 10, `link_or_interface`: 6, `firewall_or_acl`: 2
- `dhcp_or_ip_conflict` -> `uncertain`: 9, `dhcp_or_ip_conflict`: 4, `link_or_interface`: 3, `routing_or_bgp`: 1, `firewall_or_acl`: 1
