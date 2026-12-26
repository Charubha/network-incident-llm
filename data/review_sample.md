# Test Split Manual Review Sample (20 Random Examples)

> **Note:** All examples below are **100% synthetic** and drawn randomly (seed `20261323`) from `data/test.json`.

- **Sample size:** 20 (out of 90 test examples)
- **Ambiguous / misleading logs in sample:** 5
- **Category counts in sample:** `dns_failure`: 3, `routing_or_bgp`: 3, `firewall_or_acl`: 4, `link_or_interface`: 5, `dhcp_or_ip_conflict`: 5

---

## 1. `INC-0569` — `link_or_interface`

- **Template:** `lk_te_01` (`lk_te_bent_patch_alignment`)
- **Ambiguous:** No (standard)

**Log:**
```text
Hardware ticket 2026-11-18T16:41:30Z | clt-box-27 — TenGig1/1/4: symbol_err=+1261/hr align_err=+630/hr; tech noted kinked patch lead.
```

**Probable cause:** Physical cable stress/bending is corrupting Layer 1 signals and causing symbol/alignment errors.

**Evidence (verbatim quotes from log):**
- `"symbol_err=+1261/hr"`
- `"kinked patch lead"`

**Troubleshooting steps:**
1. Replace or reroute the bent patch cable.
2. Ensure proper bend-radius cable management.
3. Clear counters and confirm faults stop rising.

---

## 2. `INC-0567` — `link_or_interface`

- **Template:** `lk_te_01` (`lk_te_bent_patch_alignment`)
- **Ambiguous:** No (standard)

**Log:**
```text
L1_STAT 2026-12-26T20:56:05Z box=slc-fw-45: lan0 rx_align_err=+5199 symbol_err=+5199 over 60m.
```

**Probable cause:** Physical cable stress/bending is corrupting Layer 1 signals and causing symbol/alignment errors.

**Evidence (verbatim quotes from log):**
- `"rx_align_err=+5199"`
- `"symbol_err=+5199"`

**Troubleshooting steps:**
1. Replace or reroute the bent patch cable.
2. Ensure proper bend-radius cable management.
3. Clear counters and confirm faults stop rising.

---

## 3. `INC-0586` — `dhcp_or_ip_conflict`

- **Template:** `dh_te_01` (`dh_te_docking_169_254_timeout`)
- **Ambiguous:** No (standard)

**Log:**
```text
Desktop report 2026-11-07T20:56:47Z | mke-host-53 — bound=169.254.206.56/16 post dock; VLAN 216 offer_rx=0 after 4 retries.
```

**Probable cause:** No address offer arrived on the VLAN, leaving the docked host on a link-local 169.254.x.x IP.

**Evidence (verbatim quotes from log):**
- `"bound=169.254.206.56/16"`
- `"VLAN 216 offer_rx=0"`

**Troubleshooting steps:**
1. Verify scope capacity and relay config on VLAN 216.
2. Confirm the central DHCP service is healthy.
3. Renew client configuration afterward.

---

## 4. `INC-0588` — `dhcp_or_ip_conflict`

- **Template:** `dh_te_02` (`dh_te_arp_thrash_collision`)
- **Ambiguous:** No (standard)

**Log:**
```text
Switch trap 2026-11-08T13:07:03Z (clt-spine-47): ip=10.60.161.101 (10.60.161.0/24) claimed by 06:3c:8d:8b:e2:31 and 06:3a:7b:1a:52:59; arp_owner_changes=12/m.
```

**Probable cause:** Two different devices are claiming the same IPv4 address, causing ARP thrashing.

**Evidence (verbatim quotes from log):**
- `"claimed by 06:3c:8d:8b:e2:31 and 06:3a:7b:1a:52:59"`
- `"arp_owner_changes=12/m"`

**Troubleshooting steps:**
1. Trace switch ports for 06:3c:8d:8b:e2:31 and 06:3a:7b:1a:52:59.
2. Remove the duplicate static assignment or overlap.
3. Clear neighbor tables and verify single ownership.

---

## 5. `INC-0554` — `firewall_or_acl`

- **Template:** `fw_te_02` (`fw_te_json_blocked_udp123`)
- **Ambiguous:** No (standard)

**Log:**
```text
JSON_EVT 2026-10-17T20:34:15Z node=phx-fw-61 {verdict:"blocked", direction:"north-south", proto:"udp/123", src:"10.70.82.16", dst:"10.70.82.65", detail:"zero matching permit statement"}
```

**Probable cause:** North-south UDP/123 traffic is blocked because no permit rule authorizes it.

**Evidence (verbatim quotes from log):**
- `"verdict:"blocked""`
- `"detail:"zero matching permit statement""`

**Troubleshooting steps:**
1. Confirm whether 10.70.82.16 should sync time against 10.70.82.65.
2. Add a minimal UDP/123 permit or use an approved internal NTP server.
3. Verify blocked counts stop rising.

---

## 6. `INC-0513` — `dns_failure`

- **Template:** `dns_te_01` (`dns_te_eai_again_timeout`)
- **Ambiguous:** No (standard)

**Log:**
```text
On-call note 2026-11-27T07:00:06Z | phx-box-23 — workers stall 2s calling 'relay-16.campus-core.example' -> EAI_AGAIN; ping 10.60.170.14 rtt=1.1ms.
```

**Probable cause:** Hostname-to-IP resolution is timing out temporarily (EAI_AGAIN) while raw IP connectivity works.

**Evidence (verbatim quotes from log):**
- `"calling 'relay-16.campus-core.example' -> EAI_AGAIN"`
- `"ping 10.60.170.14 rtt=1.1ms"`

**Troubleshooting steps:**
1. Inspect the host's configured recursive lookup endpoint.
2. Test UDP/TCP 53 queries directly against it.
3. Verify EAI_AGAIN clears once resolution latency stabilizes.

---

## 7. `INC-0560` — `firewall_or_acl`

- **Template:** `fw_te_03` (`fw_te_hairpin_nat_limit`)
- **Ambiguous:** No (standard)

**Log:**
```text
Ops note 2026-11-06T03:06:38Z (slc-core-39): hairpin xlate table=16384/16384 (10.70.247.65 -> VIP 10.70.247.217:8080); new_conn_reject=+64.
```

**Probable cause:** Hairpin NAT translation capacity is exhausted on the appliance, rejecting new sessions.

**Evidence (verbatim quotes from log):**
- `"hairpin xlate table=16384/16384"`
- `"new_conn_reject=+64"`

**Troubleshooting steps:**
1. Identify clients creating excessive hairpin VIP sessions.
2. Bypass hairpinning with direct internal routing where possible.
3. Expand translation table capacity if load is expected.

---

## 8. `INC-0552` — `firewall_or_acl`

- **Template:** `fw_te_02` (`fw_te_json_blocked_udp123`)
- **Ambiguous:** No (standard)

**Log:**
```text
JSON_EVT 2026-12-10T15:08:08Z node=phx-core-84 {verdict:"blocked", direction:"north-south", proto:"udp/123", src:"10.60.44.32", dst:"10.60.44.163", detail:"zero matching permit statement"}
```

**Probable cause:** North-south UDP/123 traffic is blocked because no permit rule authorizes it.

**Evidence (verbatim quotes from log):**
- `"verdict:"blocked""`
- `"detail:"zero matching permit statement""`

**Troubleshooting steps:**
1. Confirm whether 10.60.44.32 should sync time against 10.60.44.163.
2. Add a minimal UDP/123 permit or use an approved internal NTP server.
3. Verify blocked counts stop rising.

---

## 9. `INC-0528` — `dns_failure`

- **Template:** `dns_te_amb_02` (`dns_te_amb_arp_route_ok_stale_zone`)
- **Ambiguous:** Yes (misleading/ambiguous)

**Log:**
```text
2026-10-12T11:36:48Z slc-spine-28: neighbor_table=static, convergence_delta=0; clients hit RST dialing 10.70.43.22 (ttl=2840s) while current zone serves 198.51.100.129.
```

**Probable cause:** A stale cached DNS answer pins traffic to a retired IP address, causing misleading connection resets.

**Evidence (verbatim quotes from log):**
- `"neighbor_table=static, convergence_delta=0"`
- `"dialing 10.70.43.22 (ttl=2840s) while current zone serves 198.51.100.129"`

**Troubleshooting steps:**
1. Verify the authoritative zone serves 198.51.100.129.
2. Flush recursive and application-level name caches.
3. Monitor reset counts after propagation.

---

## 10. `INC-0572` — `link_or_interface`

- **Template:** `lk_te_02` (`lk_te_cat6a_pair3_downshift`)
- **Ambiguous:** No (standard)

**Log:**
```text
Probe summary 2026-10-24T05:49:18Z (clt-host-12): eno1 downshifted 10G->1G, frame_loss=26%; cable certifier: all 4 pairs continuous, pair 3 NEXT/SNR failed 10G margin.
```

**Probable cause:** Signal/crosstalk degradation on Cat6A pair 3 forced downshift from 10G to 1G and heavy frame loss.

**Evidence (verbatim quotes from log):**
- `"downshifted 10G->1G"`
- `"pair 3 NEXT/SNR failed 10G margin"`

**Troubleshooting steps:**
1. Swap the patch cable and re-certify the Cat6A run.
2. Re-terminate or move to a spare jack if NEXT/SNR still fails.
3. Confirm 10G negotiation and 0% frame loss.

---

## 11. `INC-0598` — `dhcp_or_ip_conflict`

- **Template:** `dh_te_amb_01` (`dh_te_amb_dns_link_ok_garp_steal`)
- **Ambiguous:** Yes (misleading/ambiguous)

**Log:**
```text
Shift note 2026-12-15T03:42:01Z [mke] — ssh drops; lookup_ok=true (VLAN 272), lan0 err=0. Pcap: GARP is-at 06:3a:7b:9f:57:07 for 10.70.182.21 (expected 06:3c:8d:fd:93:76).
```

**Probable cause:** A conflicting host keeps taking over the IP address via gratuitous ARP replies.

**Evidence (verbatim quotes from log):**
- `"lookup_ok=true"`
- `"GARP is-at 06:3a:7b:9f:57:07 for 10.70.182.21 (expected 06:3c:8d:fd:93:76)"`

**Troubleshooting steps:**
1. Identify the device behind 06:3a:7b:9f:57:07 and fix its conflicting IP.
2. Verify pools exclude static addresses.
3. Clear ARP entries and check SSH stability.

---

## 12. `INC-0597` — `dhcp_or_ip_conflict`

- **Template:** `dh_te_amb_01` (`dh_te_amb_dns_link_ok_garp_steal`)
- **Ambiguous:** Yes (misleading/ambiguous)

**Log:**
```text
2026-10-02T17:43:36Z phx-host-61 | INFO dns_ok=true TenGig1/1/3_crc=0 | ERR pcap GARP 10.60.172.31 claimed_by=06:3c:8d:00:37:6d (owner=06:3c:8d:9a:58:80)
```

**Probable cause:** A conflicting host keeps taking over the IP address via gratuitous ARP replies.

**Evidence (verbatim quotes from log):**
- `"dns_ok=true"`
- `"GARP 10.60.172.31 claimed_by=06:3c:8d:00:37:6d"`

**Troubleshooting steps:**
1. Identify the device behind 06:3c:8d:00:37:6d and fix its conflicting IP.
2. Verify pools exclude static addresses.
3. Clear ARP entries and check SSH stability.

---

## 13. `INC-0577` — `link_or_interface`

- **Template:** `lk_te_03` (`lk_te_walljack_bpduguard`)
- **Ambiguous:** No (standard)

**Log:**
```text
SW_EVT 2026-10-24T16:16:44Z clt-fw-73: edge=TenGig1/1/4 state=err-disabled(bpduguard) rx_bpdu_cnt=3 src_mac=self.
```

**Probable cause:** A patch loop between two wall jacks bounced the switch's own BPDU back into an edge port, triggering BPDU guard.

**Evidence (verbatim quotes from log):**
- `"state=err-disabled(bpduguard)"`
- `"src_mac=self"`

**Troubleshooting steps:**
1. Locate and remove the jumper cable bridging the two wall jacks.
2. Verify broadcast rates return to normal.
3. Re-enable the port after removing the physical loop.

---

## 14. `INC-0532` — `routing_or_bgp`

- **Template:** `rt_te_01` (`rt_te_leaked_more_specific_hijack`)
- **Ambiguous:** No (standard)

**Log:**
```text
2026-10-03T02:54:53Z (mke-core-39) rib_diff: +10.60.178.0/25 origin=AS65232 next_hop=10.60.178.231; longest-prefix lookup(10.60.178.80) switched from local /24 to 10.60.178.231.
```

**Probable cause:** An external autonomous system advertised a more-specific /25 prefix, hijacking/redirecting half of the /24 via longest-prefix match.

**Evidence (verbatim quotes from log):**
- `"+10.60.178.0/25 origin=AS65232"`
- `"longest-prefix lookup(10.60.178.80) switched"`

**Troubleshooting steps:**
1. Filter the unexpected 10.60.178.0/25 advertisement from AS65232.
2. Coordinate with upstream transit to withdraw the announcement.
3. Verify lookup returns to the authorized /24 origin.

---

## 15. `INC-0564` — `firewall_or_acl`

- **Template:** `fw_te_amb_02` (`fw_te_amb_old_dhcp_warn_host_filter`)
- **Ambiguous:** Yes (misleading/ambiguous)

**Log:**
```text
2026-12-15T21:23:27Z slc-spine-18 | INFO arp_unique=06:3c:8d:f4:01:df | ERR host_filter 'reject-unlisted-ingress' tcp/9100 dropped +104
```

**Probable cause:** A host packet filter rule is dropping valid incoming traffic on the scrape port; the older address warning is unrelated.

**Evidence (verbatim quotes from log):**
- `"arp_unique=06:3c:8d:f4:01:df"`
- `"'reject-unlisted-ingress' tcp/9100 dropped +104"`

**Troubleshooting steps:**
1. Update reject-unlisted-ingress on slc-spine-18 to allow the authorized scraper.
2. Confirm packets reach the listening socket.
3. Ignore the resolved morning warning.

---

## 16. `INC-0530` — `routing_or_bgp`

- **Template:** `rt_te_01` (`rt_te_leaked_more_specific_hijack`)
- **Ambiguous:** No (standard)

**Log:**
```text
EVT 2026-10-22T20:33:34Z box=slc-box-33: received more-specific 10.60.10.0/25 via transit 10.60.10.113 (AS65242); half of 10.60.10.0/24 now exits toward AS65242.
```

**Probable cause:** An external autonomous system advertised a more-specific /25 prefix, hijacking/redirecting half of the /24 via longest-prefix match.

**Evidence (verbatim quotes from log):**
- `"more-specific 10.60.10.0/25 via transit 10.60.10.113 (AS65242)"`

**Troubleshooting steps:**
1. Filter the unexpected 10.60.10.0/25 advertisement from AS65242.
2. Coordinate with upstream transit to withdraw the announcement.
3. Verify lookup returns to the authorized /24 origin.

---

## 17. `INC-0585` — `dhcp_or_ip_conflict`

- **Template:** `dh_te_01` (`dh_te_docking_169_254_timeout`)
- **Ambiguous:** No (standard)

**Log:**
```text
2026-11-10T20:24:55Z (phx-host-19) netboot: active_ip=169.254.91.23 (link-local); address broker sent 0 offers on vlan=284.
```

**Probable cause:** No address offer arrived on the VLAN, leaving the docked host on a link-local 169.254.x.x IP.

**Evidence (verbatim quotes from log):**
- `"active_ip=169.254.91.23 (link-local)"`
- `"sent 0 offers on vlan=284"`

**Troubleshooting steps:**
1. Verify scope capacity and relay config on VLAN 284.
2. Confirm the central DHCP service is healthy.
3. Renew client configuration afterward.

---

## 18. `INC-0515` — `dns_failure`

- **Template:** `dns_te_01` (`dns_te_eai_again_timeout`)
- **Ambiguous:** No (standard)

**Log:**
```text
LOG_SNIP 2026-12-18T10:30:43Z box=slc-spine-92: relay-13.campus-core.example lookup errno=EAI_AGAIN after 2s wait; raw socket 10.60.211.16:8080 connects in 2ms.
```

**Probable cause:** Hostname-to-IP resolution is timing out temporarily (EAI_AGAIN) while raw IP connectivity works.

**Evidence (verbatim quotes from log):**
- `"errno=EAI_AGAIN"`
- `"raw socket 10.60.211.16:8080 connects in 2ms"`

**Troubleshooting steps:**
1. Inspect the host's configured recursive lookup endpoint.
2. Test UDP/TCP 53 queries directly against it.
3. Verify EAI_AGAIN clears once resolution latency stabilizes.

---

## 19. `INC-0537` — `routing_or_bgp`

- **Template:** `rt_te_02` (`rt_te_redistribution_skipped`)
- **Ambiguous:** No (standard)

**Log:**
```text
SH_RT 2026-11-23T01:25:25Z [mke-box-62]: 10.60.22.91 lookup=MISS; spine 10.60.22.212 Up but redistribution skipped 10.60.22.0/24.
```

**Probable cause:** A redistribution or export policy omitted the connected subnet, leaving downstream routers without a route.

**Evidence (verbatim quotes from log):**
- `"10.60.22.91 lookup=MISS"`
- `"redistribution skipped 10.60.22.0/24"`

**Troubleshooting steps:**
1. Inspect route-map/redistribution filters on spine 10.60.22.212.
2. Add 10.60.22.0/24 to the allowed prefix list.
3. Verify the prefix populates downstream.

---

## 20. `INC-0580` — `link_or_interface`

- **Template:** `lk_te_amb_01` (`lk_te_amb_fw_ok_dom_low_rx`)
- **Ambiguous:** Yes (misleading/ambiguous)

**Log:**
```text
2026-12-22T16:36:32Z mke-access-63 | INFO policy_drop=0 timers_match=true | ERR eno1 rx=-26.1dBm (min -18dBm) flaps=6
```

**Probable cause:** Low optical receive power is causing physical carrier flaps that manifest as API/peering timeouts.

**Evidence (verbatim quotes from log):**
- `"policy_drop=0"`
- `"rx=-26.1dBm (min -18dBm)"`

**Troubleshooting steps:**
1. Clean fiber ferrules and swap the patch lead on eno1.
2. Test TX power at the far-end optic.
3. Verify carrier stays stable above -18 dBm.

---
