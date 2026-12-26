# Error Analysis: `qlora_v1` (test split)

- **Total examples:** 90 | **Correct:** 77 (85.6%) | **Errors:** 13 (14.4%)
- **Standard-log misclassifications:** 8
- **Ambiguous-log misclassifications:** 5
- **Schema / JSON errors:** 2
- **Examples with non-verbatim evidence quotes:** 3

## Error Patterns

### Confusion Pairs (`gold -> predicted`)

| Pair | Count |
| --- | ---: |
| `firewall_or_acl -> dhcp_or_ip_conflict` | 3 |
| `routing_or_bgp -> link_or_interface` | 2 |
| `dns_failure -> tls_failure` | 2 |
| `dns_failure -> dhcp_or_ip_conflict` | 2 |
| `link_or_interface -> firewall_or_acl` | 1 |
| `dhcp_or_ip_conflict -> firewall_or_acl` | 1 |
| `routing_or_bgp -> firewall_or_acl` | 1 |
| `dhcp_or_ip_conflict -> routing_or_bgp` | 1 |

### Most Affected Unseen Templates

| Template (`scenario_group`) | Errors |
| --- | ---: |
| `fw_te_03 (fw_te_hairpin_nat_limit)` | 2 |
| `rt_te_03 (rt_te_ecmp_collapse_withdraw)` | 2 |
| `dns_te_02 (dns_te_split_view_rfc1918)` | 2 |
| `dns_te_amb_02 (dns_te_amb_arp_route_ok_stale_zone)` | 2 |
| `lk_te_03 (lk_te_walljack_bpduguard)` | 1 |
| `dh_te_03 (dh_te_rogue_offer_snooping)` | 1 |
| `rt_te_amb_02 (rt_te_amb_fw_ok_return_dead_hop)` | 1 |
| `fw_te_amb_01 (fw_te_amb_link_dns_ok_eastwest_deny)` | 1 |
| `dh_te_amb_02 (dh_te_amb_fw_ok_wrong_netmask)` | 1 |

## Schema / JSON Violations

- **`INC-0518`** (`dns_te_02`, amb=False): gold=`dns_failure`, pred=`tls_failure`, errors=`invalid_category:'tls_failure'`
- **`INC-0517`** (`dns_te_02`, amb=False): gold=`dns_failure`, pred=`tls_failure`, errors=`invalid_category:'tls_failure'`

## Non-Verbatim Evidence Quotes

- **`INC-0520`** (`dns_te_02`, gold=`dns_failure`, pred=`dns_failure`): non-verbatim='diff=answer for relay-16.campus-core.example=10.70.96.208 (old)'
  - Log: `DIFF 2026-10-23T10:20:58Z (phx-core-64): campus answer for relay-16.campus-core.example=10.70.96.208 (old); public authoritative answer=203.0.113.188 (live post-cutover).`
- **`INC-0548`** (`fw_te_01`, gold=`firewall_or_acl`, pred=`firewall_or_acl`): non-verbatim="audit: rule #742 tag='quarantine-temp' action=discard"
  - Log: `Ticket transcript 2026-10-09T16:18:00Z | slc-box-41 — SYNs 10.70.250.96->10.70.250.142:6379 silent. Audit: rule #742 tag='quarantine-temp' action=discard hit=+51.`
- **`INC-0549`** (`fw_te_01`, gold=`firewall_or_acl`, pred=`firewall_or_acl`): non-verbatim="audit: rule #811 tag='quarantine-temp'"
  - Log: `Ticket transcript 2026-10-02T22:16:30Z | slc-access-20 — SYNs 10.60.244.213->10.60.244.162:6379 silent. Audit: rule #811 tag='quarantine-temp' action=discard hit=+51.`

## Standard-Log Misclassifications (8)

| ID | Template | Gold | Predicted | Log |
| --- | --- | --- | --- | --- |
| `INC-0560` | `fw_te_03` | `firewall_or_acl` | `dhcp_or_ip_conflict` | `Ops note 2026-11-06T03:06:38Z (slc-core-39): hairpin xlate table=16384/16384 (10.70.247.65 -> VIP 10.70.247.217:8080); new_conn_reject=+64.` |
| `INC-0577` | `lk_te_03` | `link_or_interface` | `firewall_or_acl` | `SW_EVT 2026-10-24T16:16:44Z clt-fw-73: edge=TenGig1/1/4 state=err-disabled(bpduguard) rx_bpdu_cnt=3 src_mac=self.` |
| `INC-0593` | `dh_te_03` | `dhcp_or_ip_conflict` | `firewall_or_acl` | `2026-11-18T11:30:02Z (clt-core-59) snoop: access port Hu0/0/0/2 (untrusted) sent yiaddr=192.168.1.101 gw=192.168.1.1 mac=06:3a:7b:05:f8:7b -> dropped.` |
| `INC-0541` | `rt_te_03` | `routing_or_bgp` | `link_or_interface` | `MET 2026-11-17T19:53:39Z phx-host-72: multipath_width=1/4 after withdraw from 10.60.31.132; remaining path saturated.` |
| `INC-0557` | `fw_te_03` | `firewall_or_acl` | `dhcp_or_ip_conflict` | `Ops note 2026-11-12T10:47:25Z (clt-box-03): hairpin xlate table=8192/8192 (10.60.213.226 -> VIP 10.60.213.126:8080); new_conn_reject=+64.` |
| `INC-0539` | `rt_te_03` | `routing_or_bgp` | `link_or_interface` | `MET 2026-11-26T08:23:42Z mke-host-13: multipath_width=1/4 after withdraw from 10.60.121.93; remaining path saturated.` |
| `INC-0518` | `dns_te_02` | `dns_failure` | `tls_failure` | `2026-12-04T16:55:49Z box=slc-host-57 view-cmp: identity-2.campus-core.example inside=10.60.170.158 outside=203.0.113.177; campus clients fail TLS handshake on 10.60.170.158.` |
| `INC-0517` | `dns_te_02` | `dns_failure` | `tls_failure` | `2026-10-27T01:11:15Z box=phx-host-23 view-cmp: status-16.prod-edge.example inside=10.60.29.141 outside=203.0.113.109; campus clients fail TLS handshake on 10.60.29.141.` |

## Ambiguous-Log Misclassifications (5)

| ID | Template | Gold | Predicted | Log |
| --- | --- | --- | --- | --- |
| `INC-0545` | `rt_te_amb_02` | `routing_or_bgp` | `firewall_or_acl` | `2026-12-14T13:58:13Z phx-fw-21 \| INFO sec_logs=PERMIT \| ERR tx_gw=10.60.190.69 rx_trace=10.60.190.87 (unreachable, handshake_timeout)` |
| `INC-0562` | `fw_te_amb_01` | `firewall_or_acl` | `dhcp_or_ip_conflict` | `Escalation note 2026-10-25T18:54:18Z [mke] — lan0 err=0, gw 10.60.72.10 rtt=0.7ms, lookup(identity-20.prod-edge.example)=10.60.72.106. Counter 'deny-db-eastwest' +150 for 10.60.72.92 -> 10.60.72.106:5432.` |
| `INC-0528` | `dns_te_amb_02` | `dns_failure` | `dhcp_or_ip_conflict` | `2026-10-12T11:36:48Z slc-spine-28: neighbor_table=static, convergence_delta=0; clients hit RST dialing 10.70.43.22 (ttl=2840s) while current zone serves 198.51.100.129.` |
| `INC-0600` | `dh_te_amb_02` | `dhcp_or_ip_conflict` | `routing_or_bgp` | `Ops chat 2026-10-19T12:24:14Z (mke-fw-87): fw_rules match sibling 10.70.94.54/24 (OK). VM addr=10.70.94.149/26, gw=10.70.94.1; `ip route get 10.70.94.1` -> Network is unreachable.` |
| `INC-0527` | `dns_te_amb_02` | `dns_failure` | `dhcp_or_ip_conflict` | `Pager note 2026-10-28T08:55:01Z (clt-fw-37): alerts say ip_flap/route_churn. Live: arp_changes=0, rib_updates=0. cache_ans(relay-18.campus-core.example)=10.70.17.172 (ttl=2840s, soa=2026100101) vs live_backend=198.51.100.152 (soa=2026100904).` |
