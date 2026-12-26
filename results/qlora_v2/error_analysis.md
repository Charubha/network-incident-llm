# Error Analysis: `qlora_v2` (test split)

- **Total examples:** 90 | **Correct:** 75 (83.3%) | **Errors:** 15 (16.7%)
- **Standard-log misclassifications:** 11
- **Ambiguous-log misclassifications:** 4
- **Schema / JSON errors:** 2
- **Examples with non-verbatim evidence quotes:** 0

## Error Patterns

### Confusion Pairs (`gold -> predicted`)

| Pair | Count |
| --- | ---: |
| `dhcp_or_ip_conflict -> firewall_or_acl` | 4 |
| `dns_failure -> dhcp_or_ip_conflict` | 3 |
| `routing_or_bgp -> link_or_interface` | 2 |
| `link_or_interface -> firewall_or_acl` | 1 |
| `routing_or_bgp -> firewall_or_acl` | 1 |
| `firewall_or_acl -> dns_failure` | 1 |
| `firewall_or_acl -> invalid` | 1 |
| `dns_failure -> tls_failure` | 1 |
| `dhcp_or_ip_conflict -> routing_or_bgp` | 1 |

### Most Affected Unseen Templates

| Template (`scenario_group`) | Errors |
| --- | ---: |
| `dh_te_03 (dh_te_rogue_offer_snooping)` | 3 |
| `rt_te_03 (rt_te_ecmp_collapse_withdraw)` | 2 |
| `dns_te_02 (dns_te_split_view_rfc1918)` | 2 |
| `dns_te_amb_02 (dns_te_amb_arp_route_ok_stale_zone)` | 2 |
| `dh_te_02 (dh_te_arp_thrash_collision)` | 1 |
| `lk_te_03 (lk_te_walljack_bpduguard)` | 1 |
| `rt_te_amb_02 (rt_te_amb_fw_ok_return_dead_hop)` | 1 |
| `fw_te_03 (fw_te_hairpin_nat_limit)` | 1 |
| `fw_te_02 (fw_te_json_blocked_udp123)` | 1 |
| `dh_te_amb_02 (dh_te_amb_fw_ok_wrong_netmask)` | 1 |

## Schema / JSON Violations

- **`INC-0556`** (`fw_te_02`, amb=False): gold=`firewall_or_acl`, pred=`invalid`, errors=`json_decode_error: Expecting ',' delimiter`
- **`INC-0518`** (`dns_te_02`, amb=False): gold=`dns_failure`, pred=`tls_failure`, errors=`invalid_category:'tls_failure'`

## Standard-Log Misclassifications (11)

| ID | Template | Gold | Predicted | Log |
| --- | --- | --- | --- | --- |
| `INC-0595` | `dh_te_03` | `dhcp_or_ip_conflict` | `firewall_or_acl` | `NOC alert 2026-11-27T06:03:41Z [slc-core-04]: snooping_guard drop pkt=OFFER in_port=TenGig1/1/3(untrusted) src_mac=06:3c:8d:25:80:79 opt3_gw=192.168.1.1.` |
| `INC-0590` | `dh_te_02` | `dhcp_or_ip_conflict` | `firewall_or_acl` | `Switch trap 2026-12-13T00:33:50Z (slc-fw-81): ip=10.70.125.80 (10.70.125.0/24) claimed by 06:3c:8d:33:c3:05 and 06:3c:8d:3d:2c:e3; arp_owner_changes=12/m.` |
| `INC-0577` | `lk_te_03` | `link_or_interface` | `firewall_or_acl` | `SW_EVT 2026-10-24T16:16:44Z clt-fw-73: edge=TenGig1/1/4 state=err-disabled(bpduguard) rx_bpdu_cnt=3 src_mac=self.` |
| `INC-0593` | `dh_te_03` | `dhcp_or_ip_conflict` | `firewall_or_acl` | `2026-11-18T11:30:02Z (clt-core-59) snoop: access port Hu0/0/0/2 (untrusted) sent yiaddr=192.168.1.101 gw=192.168.1.1 mac=06:3a:7b:05:f8:7b -> dropped.` |
| `INC-0541` | `rt_te_03` | `routing_or_bgp` | `link_or_interface` | `MET 2026-11-17T19:53:39Z phx-host-72: multipath_width=1/4 after withdraw from 10.60.31.132; remaining path saturated.` |
| `INC-0557` | `fw_te_03` | `firewall_or_acl` | `dns_failure` | `Ops note 2026-11-12T10:47:25Z (clt-box-03): hairpin xlate table=8192/8192 (10.60.213.226 -> VIP 10.60.213.126:8080); new_conn_reject=+64.` |
| `INC-0556` | `fw_te_02` | `firewall_or_acl` | `invalid` | `JSON_EVT 2026-11-06T23:58:09Z node=phx-fw-38 {verdict:"blocked", direction:"north-south", proto:"udp/123", src:"10.60.107.86", dst:"10.60.107.201", detail:"zero matching permit statement"}` |
| `INC-0539` | `rt_te_03` | `routing_or_bgp` | `link_or_interface` | `MET 2026-11-26T08:23:42Z mke-host-13: multipath_width=1/4 after withdraw from 10.60.121.93; remaining path saturated.` |
| `INC-0518` | `dns_te_02` | `dns_failure` | `tls_failure` | `2026-12-04T16:55:49Z box=slc-host-57 view-cmp: identity-2.campus-core.example inside=10.60.170.158 outside=203.0.113.177; campus clients fail TLS handshake on 10.60.170.158.` |
| `INC-0517` | `dns_te_02` | `dns_failure` | `dhcp_or_ip_conflict` | `2026-10-27T01:11:15Z box=phx-host-23 view-cmp: status-16.prod-edge.example inside=10.60.29.141 outside=203.0.113.109; campus clients fail TLS handshake on 10.60.29.141.` |
| `INC-0594` | `dh_te_03` | `dhcp_or_ip_conflict` | `firewall_or_acl` | `NOC alert 2026-12-24T17:29:00Z [mke-box-24]: snooping_guard drop pkt=OFFER in_port=lan0(untrusted) src_mac=06:3c:8d:29:88:f2 opt3_gw=192.168.0.1.` |

## Ambiguous-Log Misclassifications (4)

| ID | Template | Gold | Predicted | Log |
| --- | --- | --- | --- | --- |
| `INC-0545` | `rt_te_amb_02` | `routing_or_bgp` | `firewall_or_acl` | `2026-12-14T13:58:13Z phx-fw-21 \| INFO sec_logs=PERMIT \| ERR tx_gw=10.60.190.69 rx_trace=10.60.190.87 (unreachable, handshake_timeout)` |
| `INC-0528` | `dns_te_amb_02` | `dns_failure` | `dhcp_or_ip_conflict` | `2026-10-12T11:36:48Z slc-spine-28: neighbor_table=static, convergence_delta=0; clients hit RST dialing 10.70.43.22 (ttl=2840s) while current zone serves 198.51.100.129.` |
| `INC-0600` | `dh_te_amb_02` | `dhcp_or_ip_conflict` | `routing_or_bgp` | `Ops chat 2026-10-19T12:24:14Z (mke-fw-87): fw_rules match sibling 10.70.94.54/24 (OK). VM addr=10.70.94.149/26, gw=10.70.94.1; `ip route get 10.70.94.1` -> Network is unreachable.` |
| `INC-0527` | `dns_te_amb_02` | `dns_failure` | `dhcp_or_ip_conflict` | `Pager note 2026-10-28T08:55:01Z (clt-fw-37): alerts say ip_flap/route_churn. Live: arp_changes=0, rib_updates=0. cache_ans(relay-18.campus-core.example)=10.70.17.172 (ttl=2840s, soa=2026100101) vs live_backend=198.51.100.152 (soa=2026100904).` |
