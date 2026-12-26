# Evaluation Report: `base`

- **Examples evaluated:** 90
- **Accuracy:** 38/90 (42.2%)
- **Macro F1:** **0.3444**
- **Weighted F1:** 0.3444
- **Standard logs accuracy / macro F1:** 41.4% / 0.3404 (n=70)
- **Ambiguous logs accuracy / macro F1:** 45.0% / 0.3638 (n=20)
- **Valid JSON rate:** 98.9%
- **Valid schema rate:** 95.6%
- **Verbatim evidence quote rate:** 95.3% (205/215 quotes)
- **All-evidence-verbatim rate:** 88.9%
- **Latency (ms/example):** mean=9934.17, P50=9734.55, P95=13434.87

## Per-Category Metrics

| Category | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `dns_failure` | 0.5000 | 0.1111 | 0.1818 | 18 |
| `routing_or_bgp` | 0.2941 | 0.8333 | 0.4348 | 18 |
| `firewall_or_acl` | 0.5000 | 0.1111 | 0.1818 | 18 |
| `link_or_interface` | 0.6923 | 1.0000 | 0.8182 | 18 |
| `dhcp_or_ip_conflict` | 1.0000 | 0.0556 | 0.1053 | 18 |

## Confusion Matrix (gold -> predicted)

- `dns_failure` -> `routing_or_bgp`: 11, `dns_failure`: 2, `firewall_or_acl`: 2, `invalid`: 2, `link_or_interface`: 1
- `routing_or_bgp` -> `routing_or_bgp`: 15, `link_or_interface`: 2, `invalid`: 1
- `firewall_or_acl` -> `routing_or_bgp`: 15, `firewall_or_acl`: 2, `dns_failure`: 1
- `link_or_interface` -> `link_or_interface`: 18
- `dhcp_or_ip_conflict` -> `routing_or_bgp`: 10, `link_or_interface`: 5, `dns_failure`: 1, `invalid`: 1, `dhcp_or_ip_conflict`: 1

## Structured-Output Errors

- `invalid_category`: 3
- `no_json_object_found`: 1
