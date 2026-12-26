"""Validation and test scenario templates (completely separate from train).

Validation: 20 templates (4 per category: 3 standard + 1 ambiguous)
Test:       25 templates (5 per category: 3 standard + 2 ambiguous)

Design rules:
  - Technically accurate protocol behavior (e.g. more-specific /25 hijack
    via longest-prefix match, RFC 5737 public test IPs, BPDU guard on edge
    wall-jack loops, 10G->1G SNR degradation vs 2-pair downshift, concrete
    /26 vs .1 gateway math).
  - Logs emit raw symptoms, measurements, counters, and protocol replies
    without naming the diagnosis outright.
  - Every template has 3 distinct phrasing/structure variants so sibling
    examples differ in more than just numbers and hostnames.
"""

from __future__ import annotations

import random

from templates_train import ExampleSpec, TemplateDef, _pick_variant


def build_val_templates() -> list[TemplateDef]:
    templates: list[TemplateDef] = []

    # --- DNS FAILURE (VAL: 3 standard + 1 ambiguous) ---
    def dns_val_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        pct = rng.randint(60, 100)
        ms = rng.choice([2000, 3500, 5000])
        # Fixed: report SERVFAIL spike + forward-zone timeout (not cache hit ratio collapse)
        log, ev = _pick_variant(rng, [
            (
                f"Summary|{ctx['ts']}|{ctx['host']}|"
                f"{pct}% of lookups for {ctx['fqdn']} ended in SERVFAIL; forward target {ctx['ip_a']}:53 timed out ({ms}ms).",
                [f"{pct}% of lookups for {ctx['fqdn']} ended in SERVFAIL", f"forward target {ctx['ip_a']}:53 timed out"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} fwd-stats: zone={ctx['domain']} target={ctx['ip_a']} "
                f"rtt=timeout({ms}ms) servfail_rate={pct}%",
                [f"rtt=timeout({ms}ms)", f"servfail_rate={pct}%"],
            ),
            (
                f"METRIC {ctx['ts']} ({ctx['host']}): {ctx['fqdn']} rcode=SERVFAIL ({pct}%); "
                f"upstream socket {ctx['ip_a']}:53 gave 0 replies in {ms}ms.",
                [f"rcode=SERVFAIL ({pct}%)", "gave 0 replies"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The conditional forward-zone target server is unreachable, causing SERVFAIL responses.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check service health and reachability of {ctx['ip_a']}.",
                "Verify conditional forwarding configuration and backup targets.",
                "Retest lookups once the target responds again.",
            ],
        )

    def dns_val_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        depth = rng.randint(12, 24)
        log, ev = _pick_variant(rng, [
            (
                f"INCIDENT_NOTE {ctx['ts']} node={ctx['host']}: {ctx['fqdn']} chased {depth} CNAME hops "
                f"(a -> b -> a) before aborting with no A record.",
                [f"chased {depth} CNAME hops", "aborting with no A record"],
            ),
            (
                f"{ctx['ts']} [{ctx['host']}] dig-trace: {ctx['fqdn']} CNAME_depth={depth} exceeded limit; "
                f"repeated target seen, final answer empty.",
                [f"CNAME_depth={depth} exceeded limit", "final answer empty"],
            ),
            (
                f"TRACE {ctx['ts']} {ctx['host']}: max_cname_restarts hit ({depth} steps) resolving {ctx['fqdn']}; "
                f"returned SERVFAIL.",
                [f"max_cname_restarts hit ({depth} steps)", "returned SERVFAIL"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A circular CNAME alias chain exceeded hop limits and never resolved to an address.",
            evidence=ev,
            troubleshooting_steps=[
                f"Trace the CNAME chain for {ctx['fqdn']} to locate the cycle.",
                "Point the alias directly to the canonical record.",
                "Flush caches and retest.",
            ],
        )

    def dns_val_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        t = rng.choice(["TXT", "SRV", "AAAA"])
        ttl = rng.choice([600, 900, 1200])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} app-log [{ctx['host']}]: discovery qtype={t} name={ctx['fqdn']} "
                f"rcode=NXDOMAIN soa_min_ttl={ttl}s cached.",
                [f"qtype={t} name={ctx['fqdn']} rcode=NXDOMAIN", f"soa_min_ttl={ttl}s cached"],
            ),
            (
                f"LOG {ctx['ts']} {ctx['host']}: {ctx['fqdn']} ({t}) -> empty answer, negative TTL={ttl}s stored.",
                [f"{ctx['fqdn']} ({t}) -> empty answer", f"negative TTL={ttl}s stored"],
            ),
            (
                f"{ctx['ts']} svc-disc {ctx['host']}: record_type={t} target={ctx['fqdn']} "
                f"status=NOT_FOUND neg_cache_rem={ttl}s.",
                ["status=NOT_FOUND", f"neg_cache_rem={ttl}s"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A missing service record was negatively cached, blocking discovery even after changes.",
            evidence=ev,
            troubleshooting_steps=[
                f"Publish the missing {t} record in the authoritative zone.",
                "Flush negative cache entries on resolvers serving this cluster.",
                "Confirm service discovery retrieves the record.",
            ],
        )

    def dns_val_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"HANDOFF {ctx['ts']} ({ctx['site']} / {ctx['host']}): raw HTTP http://{ctx['ip_b']}:8080 -> 200; "
                f"{ctx['iface']} err=0. Lookup {ctx['fqdn']} hangs; /etc/resolv.conf has 0 nameserver lines "
                f"(expected {ctx['ip_a']}).",
                [f"http://{ctx['ip_b']}:8080 -> 200", "/etc/resolv.conf has 0 nameserver lines"],
            ),
            (
                f"{ctx['ts']} {ctx['host']}: port={ctx['iface']} clean, tcp_connect({ctx['ip_b']}:8080)=OK. "
                f"systemd-resolved reports no DNS servers configured; {ctx['fqdn']} never resolves.",
                [f"tcp_connect({ctx['ip_b']}:8080)=OK", "no DNS servers configured"],
            ),
            (
                f"NOTE {ctx['ts']} [{ctx['site']}] {ctx['host']}: direct IP works, frame_errors=0; "
                f"resolv.conf missing {ctx['ip_a']} so hostname calls for {ctx['fqdn']} stall.",
                ["direct IP works", f"resolv.conf missing {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The host has no configured nameserver entry in resolv.conf, so hostname lookups stall while direct IP connections succeed.",
            evidence=ev,
            troubleshooting_steps=[
                f"Restore nameserver {ctx['ip_a']} in {ctx['host']} resolver configuration.",
                "Check what overwrote resolv.conf (NetworkManager, DHCP client, or cloud-init).",
                "Retest by hostname.",
            ],
        )

    # --- ROUTING OR BGP (VAL: 3 standard + 1 ambiguous) ---
    def rt_val_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"ROUTER_MSG {ctx['ts']} [{ctx['host']}] OPEN from {ctx['ip_a']} (AS{ctx['asn']}) "
                f"rejected code=2/7 (local=ipv4-unicast, remote=ipv6-unicast).",
                ["rejected code=2/7", "local=ipv4-unicast, remote=ipv6-unicast"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} bgp-open: {ctx['ip_a']} AS{ctx['asn']} NOTIFICATION 2/7 "
                f"cap_local=AFI1/SAFI1 cap_peer=AFI2/SAFI1.",
                ["NOTIFICATION 2/7", "cap_local=AFI1/SAFI1 cap_peer=AFI2/SAFI1"],
            ),
            (
                f"EVT {ctx['ts']} {ctx['host']}: session={ctx['ip_a']} AS{ctx['asn']} stuck Active; "
                f"OPEN error: peer offered ipv6-only while local configured ipv4-only.",
                ["stuck Active", "peer offered ipv6-only while local configured ipv4-only"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Mismatched address-family capabilities in BGP OPEN prevented the session from establishing.",
            evidence=ev,
            troubleshooting_steps=[
                f"Compare address-family config with peer {ctx['ip_a']}.",
                "Align IPv4/IPv6 capabilities on both neighbors.",
                "Confirm session advances to Established.",
            ],
        )

    def rt_val_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Fixed: only the .0/25 half fails while .128/25 works!
        ok_ip = f"{ctx['subnet']}.{rng.randint(140, 220)}"
        bad_ip = f"{ctx['subnet']}.{rng.randint(15, 110)}"
        log, ev = _pick_variant(rng, [
            (
                f"PAGER {ctx['ts']} site={ctx['site']}: {ok_ip} responds (via dynamic /24), "
                f"but {bad_ip} drops; core RIB shows static {ctx['subnet']}.0/25 -> {ctx['ip_a']} (down).",
                [f"{ok_ip} responds (via dynamic /24)", f"static {ctx['subnet']}.0/25 -> {ctx['ip_a']} (down)"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} fib: {ctx['subnet']}.0/25 [S] via {ctx['ip_a']} (unreachable) "
                f"overrides /24; hosts in .1-.126 fail while .129-.254 ping ok.",
                [f"{ctx['subnet']}.0/25 [S] via {ctx['ip_a']} (unreachable)", ".129-.254 ping ok"],
            ),
            (
                f"ROUTE_CHK {ctx['ts']} ({ctx['host']}): lookup {bad_ip} matches static /25 -> {ctx['ip_a']} (dead); "
                f"lookup {ok_ip} matches dynamic /24 (healthy).",
                [f"matches static /25 -> {ctx['ip_a']} (dead)", f"lookup {ok_ip} matches dynamic /24"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A stale more-specific /25 static route sends the lower half of the /24 subnet to a dead gateway.",
            evidence=ev,
            troubleshooting_steps=[
                f"Remove or update the obsolete static {ctx['subnet']}.0/25 route to {ctx['ip_a']}.",
                "Verify traffic falls back to the dynamic /24 path.",
                "Audit other routers for leftover migration statics.",
            ],
        )

    def rt_val_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"EVENT {ctx['ts']} chassis={ctx['host']}: hello rx from {ctx['ip_a']} dropped (auth_md5_fail); "
                f"neighbor transitioned FULL -> DOWN.",
                ["auth_md5_fail", "transitioned FULL -> DOWN"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} ospf-sec: nbr={ctx['ip_a']} digest_check=0 key_id=2; "
                f"adjacency reset after dead timer.",
                ["digest_check=0 key_id=2", "adjacency reset"],
            ),
            (
                f"SYSLOG {ctx['ts']} ({ctx['host']}): %OSPF-4-ERRRCV auth type 2 key verification failed "
                f"from {ctx['ip_a']}; hello packet discarded.",
                ["key verification failed", "hello packet discarded"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Mismatched MD5 authentication keys caused routing hellos to be discarded and tore down the adjacency.",
            evidence=ev,
            troubleshooting_steps=[
                f"Align the MD5 key string and key ID with neighbor {ctx['ip_a']}.",
                "Use overlapping key-chain windows when rotating keys.",
                "Confirm neighbor returns to FULL state.",
            ],
        )

    def rt_val_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"SHIFT_LOG {ctx['ts']} {ctx['host']}: fw_denies=0, {ctx['iface']} util=2%. "
                f"Trace to {ctx['subnet']}.12 halts at hub returning ICMP Type=3 Code=0 (rib_match=none).",
                ["fw_denies=0", "ICMP Type=3 Code=0 (rib_match=none)"],
            ),
            (
                f"{ctx['ts']} {ctx['host']}: security stats show 0 blocked flows; link idle (2%). "
                f"Hub replies 'Net Unreachable' — `show ip route {ctx['subnet']}.0/24` is empty.",
                ["0 blocked flows", f"show ip route {ctx['subnet']}.0/24` is empty"],
            ),
            (
                f"NOTE {ctx['ts']} {ctx['host']} | INFO acl_hit=0 | INFO {ctx['iface']}_load=2% | "
                f"ERR hub_reply=ICMP_NET_UNREACH prefix={ctx['subnet']}.0/24 absent",
                ["hub_reply=ICMP_NET_UNREACH", "acl_hit=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The destination subnet is missing from the hub router's routing table, returning ICMP Net Unreachable.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check why {ctx['subnet']}.0/24 is not advertised or redistributed to the hub router.",
                "Inspect export filters on the branch router.",
                "Retest once the prefix appears in the RIB.",
            ],
        )

    # --- FIREWALL OR ACL (VAL: 3 standard + 1 ambiguous) ---
    def fw_val_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        p = rng.choice([443, 8443, 22])
        log, ev = _pick_variant(rng, [
            (
                f"TRACE|{ctx['ts']}|{ctx['host']}|"
                f"{ctx['ip_a']} -> {ctx['ip_b']}:{p} TLS hello got immediate RST; "
                f"perimeter rule='block-legacy-subnets' action=REJECT_RST.",
                ["got immediate RST", "rule='block-legacy-subnets' action=REJECT_RST"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} gw-filt: src={ctx['ip_a']} dst={ctx['ip_b']}:{p} "
                f"matched grp=legacy-blocked -> sent TCP RST.",
                ["matched grp=legacy-blocked", "sent TCP RST"],
            ),
            (
                f"FW_HIT {ctx['ts']} ({ctx['host']}): rule=block-legacy-subnets src={ctx['ip_a']} "
                f"dport={p} verdict=reset pkts=+33.",
                ["rule=block-legacy-subnets", "verdict=reset"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A perimeter packet-filter rule is actively sending TCP RST for the client's source range.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check whether {ctx['ip_a']} belongs in the blocked legacy address group.",
                "Update the filter object group if migrated legitimately.",
                "Retest TLS connectivity.",
            ],
        )

    def fw_val_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"AUDIT {ctx['ts']} host={ctx['host']}: POST {ctx['fqdn']}:443 "
                f"category=unapproved_egress action=reset (allowlist_hit=false).",
                ["category=unapproved_egress action=reset", "allowlist_hit=false"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} egress-proxy: host={ctx['fqdn']} list_match=0 -> 403/RST.",
                [f"host={ctx['fqdn']} list_match=0", "403/RST"],
            ),
            (
                f"PROXY_EVT {ctx['ts']} ({ctx['host']}): dst={ctx['fqdn']} status=BLOCKED_BY_LIST "
                f"action=reset.",
                ["status=BLOCKED_BY_LIST", "action=reset"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The egress proxy allowlist does not contain the destination domain, resetting outbound calls.",
            evidence=ev,
            troubleshooting_steps=[
                f"Confirm security approval for outbound calls to {ctx['fqdn']}.",
                "Add the domain to the proxy allowlist policy.",
                "Retest the outbound webhook.",
            ],
        )

    def fw_val_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        p = rng.choice([5432, 3306, 1521])
        cnt = rng.randint(25, 190)
        log, ev = _pick_variant(rng, [
            (
                f"SEC_EVENT {ctx['ts']} box={ctx['host']}: {ctx['ip_a']} -> {ctx['ip_b']}:{p} "
                f"matched implicit_default_deny (cnt={cnt}).",
                [f"{ctx['ip_a']} -> {ctx['ip_b']}:{p}", "matched implicit_default_deny"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} seg-filter: proto=tcp dport={p} src={ctx['ip_a']} "
                f"action=DENY seq=final_catchall hits=+{cnt}.",
                ["action=DENY seq=final_catchall", f"dport={p}"],
            ),
            (
                f"DROP {ctx['ts']} ({ctx['host']}): no preceding permit for {ctx['ip_a']}->{ctx['ip_b']} "
                f"tcp/{p}; hit catch-all rule ({cnt} pkts).",
                ["no preceding permit", "hit catch-all rule"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="No permit rule exists on the segment filter for the database port, so the catch-all deny drops it.",
            evidence=ev,
            troubleshooting_steps=[
                f"Add a scoped permit rule for {ctx['ip_a']} to {ctx['ip_b']} on TCP/{p}.",
                "Place it above the catch-all deny.",
                "Verify application connectivity recovers.",
            ],
        )

    def fw_val_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        p = rng.choice([8080, 9200, 5672])
        hits = rng.randint(40, 180)
        log, ev = _pick_variant(rng, [
            (
                f"ESCALATION {ctx['ts']} {ctx['site']}/{ctx['host']}: lease={ctx['ip_a']} valid, "
                f"lookup({ctx['fqdn']})={ctx['ip_b']}. "
                f"iptables -nvL OUTPUT: +{hits} REJECT tcp-reset dpt:{p}.",
                [f"lookup({ctx['fqdn']})={ctx['ip_b']}", f"REJECT tcp-reset dpt:{p}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO dhcp_ip={ctx['ip_a']} dns_ans={ctx['ip_b']} | "
                f"ERR iptables OUTPUT pkts=+{hits} REJECT dpt:{p} (tcp-reset)",
                [f"dns_ans={ctx['ip_b']}", f"iptables OUTPUT pkts=+{hits} REJECT dpt:{p}"],
            ),
            (
                f"NOTE {ctx['ts']} ({ctx['host']}): container dial {ctx['fqdn']} fails; "
                f"address and lookup pass. Local OUTPUT chain rejected +{hits} packets on port {p}.",
                ["address and lookup pass", f"OUTPUT chain rejected +{hits} packets on port {p}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A local iptables OUTPUT rule is rejecting outbound connections to the target port despite valid IP and DNS.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect iptables OUTPUT rules on {ctx['host']} matching port {p}.",
                "Remove or narrow the conflicting rule in config management.",
                "Verify container dials succeed.",
            ],
        )

    # --- LINK OR INTERFACE (VAL: 3 standard + 1 ambiguous) ---
    def lk_val_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        runts = rng.randint(300, 2100)
        dist = rng.randint(12, 68)
        log, ev = _pick_variant(rng, [
            (
                f"HW_DIAG {ctx['ts']} switch={ctx['host']}: {ctx['iface']} runts={runts} giants={runts // 5}; "
                f"TDR pair_b open at {dist}m.",
                [f"runts={runts}", f"TDR pair_b open at {dist}m"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} int {ctx['iface']}: malformed_frames=+{runts}; "
                f"cable-test reports impedance fault at {dist}m.",
                [f"malformed_frames=+{runts}", f"impedance fault at {dist}m"],
            ),
            (
                f"PORT_ERR {ctx['ts']} ({ctx['host']}): {ctx['iface']} rx_runts={runts} "
                f"tdr_distance={dist}m status=short/open.",
                [f"rx_runts={runts}", f"tdr_distance={dist}m status=short/open"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A damaged copper cable run is introducing malformed runt/giant frames on the switch port.",
            evidence=ev,
            troubleshooting_steps=[
                "Replace or re-terminate the damaged horizontal cable run.",
                "Certify the link with a cable tester.",
                "Clear counters and confirm frame errors stop.",
            ],
        )

    def lk_val_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"CHASSIS_LOG {ctx['ts']} {ctx['host']}: LAG member {ctx['iface']} state=suspended "
                f"(rx_lacpdu=0 timeout=90s); bundle bw halved.",
                [f"LAG member {ctx['iface']} state=suspended", "rx_lacpdu=0 timeout=90s"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} lacp: port={ctx['iface']} removed from bundle "
                f"(partner LACPDU expired); active_links=1/2.",
                ["removed from bundle", "partner LACPDU expired"],
            ),
            (
                f"BUNDLE {ctx['ts']} ({ctx['host']}): {ctx['iface']} -> Down/Standby; "
                f"LACP_PDU_rx=0 since last interval.",
                [f"{ctx['iface']} -> Down/Standby", "LACP_PDU_rx=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="One physical member of the LACP bundle stopped receiving LACPDUs and was suspended.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect cabling, optics, and LACP mode on {ctx['iface']}.",
                "Verify the partner switch member is up and transmitting LACPDUs.",
                "Confirm full bundle capacity returns.",
            ],
        )

    def lk_val_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        temp = rng.randint(76, 89)
        log, ev = _pick_variant(rng, [
            (
                f"ENV_WARN {ctx['ts']} device={ctx['host']}: {ctx['iface']} optic_temp={temp}C (crit=75C) "
                f"-> tx_laser_disabled, line_proto=down.",
                [f"optic_temp={temp}C (crit=75C)", "tx_laser_disabled, line_proto=down"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} dom-temp: {ctx['iface']} reached {temp}C; "
                f"thermal shutdown triggered (oper=down).",
                [f"reached {temp}C", "thermal shutdown triggered"],
            ),
            (
                f"TEMP_TRIP {ctx['ts']} ({ctx['host']}): pluggable on {ctx['iface']} at {temp}C (>75C max); "
                f"interface forced down.",
                [f"at {temp}C (>75C max)", "interface forced down"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Transceiver overheating triggered thermal shutdown and took the interface down.",
            evidence=ev,
            troubleshooting_steps=[
                "Inspect rack airflow, fans, and intake filters.",
                "Replace the optic if temperature stays elevated after cooling.",
                "Verify the interface recovers cleanly.",
            ],
        )

    def lk_val_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        flaps = rng.randint(7, 16)
        log, ev = _pick_variant(rng, [
            (
                f"NOTE {ctx['ts']} site={ctx['site']} host={ctx['host']}: peering reset and API timeouts fired. "
                f"acl_drops=0, route_cfg=unchanged. "
                f"{ctx['iface']}: carrier_transitions={flaps}, fcs_rate=climbing.",
                ["acl_drops=0", f"carrier_transitions={flaps}, fcs_rate=climbing"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO fw_drops=0 | INFO bgp_cfg_diff=none | "
                f"ERR {ctx['iface']} carrier_flaps={flaps} fcs_err=rising",
                ["fw_drops=0", f"{ctx['iface']} carrier_flaps={flaps} fcs_err=rising"],
            ),
            (
                f"LOG {ctx['ts']} ({ctx['host']}): upper-layer timers tripped while policy counters stayed 0; "
                f"physical port {ctx['iface']} bounced {flaps}x with rising FCS errors.",
                ["policy counters stayed 0", f"bounced {flaps}x with rising FCS errors"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Physical link instability and rising FCS errors on the transport port triggered the upper-layer resets and timeouts.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect cabling and optics on {ctx['iface']}.",
                "Fail traffic to a redundant path while repairing hardware.",
                "Confirm peering stabilizes once FCS errors stop.",
            ],
        )

    # --- DHCP OR IP CONFLICT (VAL: 3 standard + 1 ambiguous) ---
    def dh_val_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        q = rng.randint(8, 25)
        log, ev = _pick_variant(rng, [
            (
                f"POOL_ALERT {ctx['ts']} server={ctx['host']}: scope={ctx['subnet']}.0/24 "
                f"used=100% free=0; queued_requests={q}.",
                ["used=100% free=0", f"queued_requests={q}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} addr-pool: {ctx['subnet']}.0/24 zero unallocated IPs; "
                f"{q} workstation DISCOVERs unanswered.",
                ["zero unallocated IPs", f"{q} workstation DISCOVERs unanswered"],
            ),
            (
                f"SCOPE {ctx['ts']} ({ctx['host']}): {ctx['subnet']}.0/24 util=1.00 "
                f"avail=0 waiting_clients={q}.",
                ["util=1.00 avail=0", f"waiting_clients={q}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The address scope reached 100% utilization with zero free leases left for new clients.",
            evidence=ev,
            troubleshooting_steps=[
                "Reclaim stale or expired leases.",
                "Reduce lease duration or expand the subnet scope.",
                "Confirm queued workstations receive addresses.",
            ],
        )

    def dh_val_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Windows Event ID 4199 (Tcpip) = real IPv4 address conflict event
        log, ev = _pick_variant(rng, [
            (
                f"LAN_ALERT {ctx['ts']} node={ctx['host']}: EventID=4199 Source=Tcpip "
                f"ip={ctx['ip_a']} remote_mac={ctx['mac_a']} adapter_state=disabled.",
                ["EventID=4199 Source=Tcpip", f"ip={ctx['ip_a']} remote_mac={ctx['mac_a']}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} win-tcpip: event 4199 — {ctx['ip_a']} answered by {ctx['mac_a']}; "
                f"local NIC pulled offline.",
                ["event 4199", f"answered by {ctx['mac_a']}"],
            ),
            (
                f"EVT4199 {ctx['ts']} ({ctx['host']}): duplicate probe reply for {ctx['ip_a']} "
                f"from hw={ctx['mac_a']}.",
                ["EVT4199", f"reply for {ctx['ip_a']} from hw={ctx['mac_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Another host on the LAN owns the same IPv4 address (Windows Event 4199).",
            evidence=ev,
            troubleshooting_steps=[
                f"Trace MAC {ctx['mac_a']} in switch CAM tables.",
                "Correct the duplicate static assignment.",
                "Re-enable the adapter and renew the lease.",
            ],
        )

    def dh_val_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"BOOT_LOG {ctx['ts']} client={ctx['host']}: lease={ctx['ip_a']}/24 opt3_router=NONE; "
                f"local_ping=OK off_subnet=ENETUNREACH.",
                ["opt3_router=NONE", "off_subnet=ENETUNREACH"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} dhclient: bound {ctx['ip_a']} (no option 3 supplied); "
                f"default route absent, only {ctx['subnet']}.0/24 reachable.",
                ["no option 3 supplied", "default route absent"],
            ),
            (
                f"LEASE {ctx['ts']} ({ctx['host']}): ip={ctx['ip_a']} routers=[] "
                f"can_ping_neighbors=true remote_fail=true.",
                ["routers=[]", "can_ping_neighbors=true remote_fail=true"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The assigned DHCP lease omitted option 3 (default gateway), isolating the client to its local subnet.",
            evidence=ev,
            troubleshooting_steps=[
                "Configure option 3 (default router) in the subnet scope.",
                "Renew client leases to pull the updated option.",
                "Confirm off-subnet connectivity returns.",
            ],
        )

    def dh_val_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"SUMMARY {ctx['ts']} {ctx['site']}/{ctx['host']}: laptop blocked; speed=1000Mb/Full, "
                f"vlan={ctx['vlan']} policy=pass. Pcap: DISCOVER -> NAK (wrong_net) from {ctx['ip_b']}.",
                ["speed=1000Mb/Full", f"DISCOVER -> NAK (wrong_net) from {ctx['ip_b']}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO link=1000/full acl=allow vlan={ctx['vlan']} | "
                f"ERR rx_msg=DHCPNAK src={ctx['ip_b']} code=wrong_net",
                ["acl=allow", f"rx_msg=DHCPNAK src={ctx['ip_b']}"],
            ),
            (
                f"NOTE {ctx['ts']} ({ctx['host']}): link negotiation clean and policy allows VLAN {ctx['vlan']}; "
                f"repeated client DISCOVERs receive NAK from {ctx['ip_b']}.",
                ["link negotiation clean", f"receive NAK from {ctx['ip_b']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The DHCP server keeps replying NAK (wrong network), preventing the laptop from obtaining a usable IP.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check which subnet scope {ctx['ip_b']} maps to VLAN {ctx['vlan']}.",
                "Release any stale lease state on the laptop.",
                "Confirm portal access after a valid lease binds.",
            ],
        )

    raw_val = [
        ("dns_val_01", "dns_failure", "dns_val_forward_zone_dark", False, dns_val_01),
        ("dns_val_02", "dns_failure", "dns_val_cname_loop", False, dns_val_02),
        ("dns_val_03", "dns_failure", "dns_val_negative_cache_srv", False, dns_val_03),
        ("dns_val_amb_01", "dns_failure", "dns_val_amb_missing_resolv_conf", True, dns_val_amb_01),
        ("rt_val_01", "routing_or_bgp", "rt_val_open_capability_mismatch", False, rt_val_01),
        ("rt_val_02", "routing_or_bgp", "rt_val_stale_longer_static", False, rt_val_02),
        ("rt_val_03", "routing_or_bgp", "rt_val_md5_auth_mismatch", False, rt_val_03),
        ("rt_val_amb_01", "routing_or_bgp", "rt_val_amb_rib_missing_net_unreach", True, rt_val_amb_01),
        ("fw_val_01", "firewall_or_acl", "fw_val_block_legacy_rst", False, fw_val_01),
        ("fw_val_02", "firewall_or_acl", "fw_val_proxy_egress_allowlist", False, fw_val_02),
        ("fw_val_03", "firewall_or_acl", "fw_val_catchall_db_deny", False, fw_val_03),
        ("fw_val_amb_01", "firewall_or_acl", "fw_val_amb_iptables_output_reject", True, fw_val_amb_01),
        ("lk_val_01", "link_or_interface", "lk_val_runt_giant_cable_fault", False, lk_val_01),
        ("lk_val_02", "link_or_interface", "lk_val_lacp_member_suspended", False, lk_val_02),
        ("lk_val_03", "link_or_interface", "lk_val_optic_overtemp_shutdown", False, lk_val_03),
        ("lk_val_amb_01", "link_or_interface", "lk_val_amb_carrier_fcs_peering", True, lk_val_amb_01),
        ("dh_val_01", "dhcp_or_ip_conflict", "dh_val_scope_100pct_queued", False, dh_val_01),
        ("dh_val_02", "dhcp_or_ip_conflict", "dh_val_windows_event_4199", False, dh_val_02),
        ("dh_val_03", "dhcp_or_ip_conflict", "dh_val_missing_option3_router", False, dh_val_03),
        ("dh_val_amb_01", "dhcp_or_ip_conflict", "dh_val_amb_nak_wrong_network", True, dh_val_amb_01),
    ]
    for tid, cat, sg, is_amb, fn in raw_val:
        templates.append(TemplateDef(tid, cat, sg, is_amb, fn))
    return templates


def build_test_templates() -> list[TemplateDef]:
    templates: list[TemplateDef] = []

    # =====================================================================
    # TEST SET (25 templates: 3 standard + 2 ambiguous per category)
    # Raw symptoms & measurements ONLY — zero diagnosis spoilers!
    # =====================================================================

    # --- 1. DNS FAILURE (TEST: 3 standard + 2 ambiguous) ---
    def dns_te_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        sec = rng.choice([2, 4, 5])
        log, ev = _pick_variant(rng, [
            (
                f"On-call note {ctx['ts']} | {ctx['host']} — "
                f"workers stall {sec}s calling '{ctx['fqdn']}' -> EAI_AGAIN; ping {ctx['ip_b']} rtt=1.1ms.",
                [f"calling '{ctx['fqdn']}' -> EAI_AGAIN", f"ping {ctx['ip_b']} rtt=1.1ms"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) app=runner: getaddrinfo({ctx['fqdn']}) timed out ({sec}s, EAI_AGAIN); "
                f"direct ICMP to {ctx['ip_b']} returns 0% loss.",
                [f"getaddrinfo({ctx['fqdn']}) timed out ({sec}s, EAI_AGAIN)", "0% loss"],
            ),
            (
                f"LOG_SNIP {ctx['ts']} box={ctx['host']}: {ctx['fqdn']} lookup errno=EAI_AGAIN after {sec}s wait; "
                f"raw socket {ctx['ip_b']}:8080 connects in 2ms.",
                ["errno=EAI_AGAIN", f"raw socket {ctx['ip_b']}:8080 connects in 2ms"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Hostname-to-IP resolution is timing out temporarily (EAI_AGAIN) while raw IP connectivity works.",
            evidence=ev,
            troubleshooting_steps=[
                "Inspect the host's configured recursive lookup endpoint.",
                "Test UDP/TCP 53 queries directly against it.",
                "Verify EAI_AGAIN clears once resolution latency stabilizes.",
            ],
        )

    def dns_te_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Fixed: RFC 5737 public documentation IP (NOT RFC1918!) for public answer;
        # raw outputs only (no "Split-view glitch:" label!)
        pub_ip = f"203.0.113.{rng.randint(10, 240)}"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} | edge-dir | {ctx['host']} | "
                f"internal_query {ctx['fqdn']} -> A {ctx['ip_a']} (refused on :443) | "
                f"external_query {ctx['fqdn']} -> A {pub_ip} (200 OK).",
                [f"internal_query {ctx['fqdn']} -> A {ctx['ip_a']}", f"external_query {ctx['fqdn']} -> A {pub_ip}"],
            ),
            (
                f"DIFF {ctx['ts']} ({ctx['host']}): campus answer for {ctx['fqdn']}={ctx['ip_a']} (old); "
                f"public authoritative answer={pub_ip} (live post-cutover).",
                [f"campus answer for {ctx['fqdn']}={ctx['ip_a']}", f"public authoritative answer={pub_ip}"],
            ),
            (
                f"{ctx['ts']} box={ctx['host']} view-cmp: {ctx['fqdn']} inside={ctx['ip_a']} outside={pub_ip}; "
                f"campus clients fail TLS handshake on {ctx['ip_a']}.",
                [f"inside={ctx['ip_a']} outside={pub_ip}", f"fail TLS handshake on {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An outdated split-horizon (internal view) record still returns the old private IP while the public record points to the new host.",
            evidence=ev,
            troubleshooting_steps=[
                f"Update the internal view record for {ctx['fqdn']} to match the migrated endpoint.",
                "Confirm replication across internal authoritative nodes.",
                "Flush client caches and retest.",
            ],
        )

    def dns_te_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Raw dig flags only (removed "lame delegation" diagnosis phrase!)
        log, ev = _pick_variant(rng, [
            (
                f"dig_report {ctx['ts']} from {ctx['host']}: parent NS list for {ctx['domain']} includes {ctx['ip_a']}; "
                f"query @{ctx['ip_a']} -> flags: qr rd; status: REFUSED; aa=0.",
                [f"parent NS list for {ctx['domain']} includes {ctx['ip_a']}", "status: REFUSED; aa=0"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) trace_zone={ctx['domain']}: referral -> {ctx['ip_a']}; "
                f"reply from {ctx['ip_a']}: AA=0, rcode=REFUSED.",
                [f"referral -> {ctx['ip_a']}", "AA=0, rcode=REFUSED"],
            ),
            (
                f"CHECK {ctx['ts']} {ctx['host']}: glue_ns={ctx['ip_a']} ({ctx['domain']}) "
                f"answered_authoritative=false rcode=REFUSED.",
                ["answered_authoritative=false", "rcode=REFUSED"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A lame delegation points the parent zone to a nameserver that is not authoritative for the domain.",
            evidence=ev,
            troubleshooting_steps=[
                f"Update the parent NS/glue records for {ctx['domain']} to active authoritative servers.",
                f"Or restore the zone on {ctx['ip_a']} if it is intended to host it.",
                "Verify replies return AA=1 and NOERROR.",
            ],
        )

    def dns_te_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Slack digest {ctx['ts']} [{ctx['site']}] — "
                f"team checked ACL & SFP on {ctx['iface']} ({ctx['host']}): crc=0, egress_drop=0, "
                f"curl http://{ctx['ip_b']}:8080/ok -> 200. "
                f"strace getaddrinfo({ctx['fqdn']}) via {ctx['ip_a']} -> EAI_NONAME.",
                [f"curl http://{ctx['ip_b']}:8080/ok -> 200", f"getaddrinfo({ctx['fqdn']}) via {ctx['ip_a']} -> EAI_NONAME"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | port={ctx['iface']} err=0 | fw_deny=0 | raw_http={ctx['ip_b']}:8080 200 | "
                f"lookup({ctx['fqdn']}) @{ctx['ip_a']} -> EAI_NONAME",
                [f"raw_http={ctx['ip_b']}:8080 200", f"lookup({ctx['fqdn']}) @{ctx['ip_a']} -> EAI_NONAME"],
            ),
            (
                f"CHAT {ctx['ts']} [{ctx['site']}] {ctx['host']}: cable clean, policy green, "
                f"direct HTTP to {ctx['ip_b']}:8080 succeeds; {ctx['fqdn']} fails EAI_NONAME against {ctx['ip_a']}.",
                ["direct HTTP to " + ctx['ip_b'] + ":8080 succeeds", f"fails EAI_NONAME against {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Name lookup fails with EAI_NONAME against the configured server while cabling, policy, and direct IP access all work.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify the record for {ctx['fqdn']} exists on {ctx['ip_a']}.",
                "Check for typos or removed entries after recent deploys.",
                "Retest hostname resolution afterward.",
            ],
        )

    def dns_te_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Raw SOA/IP outputs only (no "wrong zone file" / "Actual trigger:" spoilers!)
        pub_b = f"198.51.100.{rng.randint(15, 230)}"
        ttl = rng.choice([1800, 2840, 3500])
        log, ev = _pick_variant(rng, [
            (
                f"Pager note {ctx['ts']} ({ctx['host']}): alerts say ip_flap/route_churn. "
                f"Live: arp_changes=0, rib_updates=0. "
                f"cache_ans({ctx['fqdn']})={ctx['ip_a']} (ttl={ttl}s, soa=2026100101) vs live_backend={pub_b} (soa=2026100904).",
                ["arp_changes=0, rib_updates=0", f"cache_ans({ctx['fqdn']})={ctx['ip_a']} (ttl={ttl}s, soa=2026100101)"],
            ),
            (
                f"{ctx['ts']} {ctx['host']}: neighbor_table=static, convergence_delta=0; "
                f"clients hit RST dialing {ctx['ip_a']} (ttl={ttl}s) while current zone serves {pub_b}.",
                ["neighbor_table=static, convergence_delta=0", f"dialing {ctx['ip_a']} (ttl={ttl}s) while current zone serves {pub_b}"],
            ),
            (
                f"DIGEST {ctx['ts']} ({ctx['host']}): zero ARP or route churn observed; "
                f"cached A record for {ctx['fqdn']} stays {ctx['ip_a']} (rem {ttl}s), authoritative now {pub_b}.",
                ["zero ARP or route churn", f"cached A record for {ctx['fqdn']} stays {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A stale cached DNS answer pins traffic to a retired IP address, causing misleading connection resets.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify the authoritative zone serves {pub_b}.",
                "Flush recursive and application-level name caches.",
                "Monitor reset counts after propagation.",
            ],
        )

    # --- 2. ROUTING OR BGP (TEST: 3 standard + 2 ambiguous) ---
    def rt_te_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        # FIXED: more-specific /25 covering half of our /24 (longest-prefix match!)
        more_spec = f"{ctx['subnet']}.0/25"
        sample_ip = f"{ctx['subnet']}.{rng.randint(15, 110)}"
        log, ev = _pick_variant(rng, [
            (
                f"NOC chat {ctx['ts']} | {ctx['host']} — "
                f"table entry {more_spec} learned from AS{ctx['asn']} (nh={ctx['ip_a']}) "
                f"now preferred over our {ctx['subnet']}.0/24; {sample_ip} flows shift to {ctx['ip_a']}.",
                [f"{more_spec} learned from AS{ctx['asn']}", f"preferred over our {ctx['subnet']}.0/24"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) rib_diff: +{more_spec} origin=AS{ctx['asn']} next_hop={ctx['ip_a']}; "
                f"longest-prefix lookup({sample_ip}) switched from local /24 to {ctx['ip_a']}.",
                [f"+{more_spec} origin=AS{ctx['asn']}", "longest-prefix lookup(" + sample_ip + ") switched"],
            ),
            (
                f"EVT {ctx['ts']} box={ctx['host']}: received more-specific {more_spec} via transit {ctx['ip_a']} (AS{ctx['asn']}); "
                f"half of {ctx['subnet']}.0/24 now exits toward AS{ctx['asn']}.",
                [f"more-specific {more_spec} via transit {ctx['ip_a']} (AS{ctx['asn']})"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An external autonomous system advertised a more-specific /25 prefix, hijacking/redirecting half of the /24 via longest-prefix match.",
            evidence=ev,
            troubleshooting_steps=[
                f"Filter the unexpected {more_spec} advertisement from AS{ctx['asn']}.",
                "Coordinate with upstream transit to withdraw the announcement.",
                "Verify lookup returns to the authorized /24 origin.",
            ],
        )

    def rt_te_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"CLI dump {ctx['ts']} ({ctx['host']}): `show ip route {ctx['ip_b']}` -> '% Network not in table'; "
                f"peer {ctx['ip_a']}=Up, export_list excludes {ctx['subnet']}.0/24.",
                ["% Network not in table", f"export_list excludes {ctx['subnet']}.0/24"],
            ),
            (
                f"{ctx['ts']} {ctx['host']}: spine={ctx['ip_a']} adjacency=Up; "
                f"route-map permit_count=0 for connected {ctx['subnet']}.0/24 (absent downstream).",
                ["adjacency=Up", f"permit_count=0 for connected {ctx['subnet']}.0/24"],
            ),
            (
                f"SH_RT {ctx['ts']} [{ctx['host']}]: {ctx['ip_b']} lookup=MISS; "
                f"spine {ctx['ip_a']} Up but redistribution skipped {ctx['subnet']}.0/24.",
                [f"{ctx['ip_b']} lookup=MISS", f"redistribution skipped {ctx['subnet']}.0/24"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A redistribution or export policy omitted the connected subnet, leaving downstream routers without a route.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect route-map/redistribution filters on spine {ctx['ip_a']}.",
                f"Add {ctx['subnet']}.0/24 to the allowed prefix list.",
                "Verify the prefix populates downstream.",
            ],
        )

    def rt_te_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Telemetry {ctx['ts']} box={ctx['host']}: active_nh_count dropped 4->1 after "
                f"{ctx['ip_a']} sent UPDATE withdraw; surviving link at 99% tx.",
                ["active_nh_count dropped 4->1", f"{ctx['ip_a']} sent UPDATE withdraw"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) ecmp_paths=1 (prev=4): peer {ctx['ip_a']} withdrew entries; "
                f"backup next_hops=0 installed.",
                ["ecmp_paths=1 (prev=4)", "backup next_hops=0 installed"],
            ),
            (
                f"MET {ctx['ts']} {ctx['host']}: multipath_width=1/4 after withdraw from {ctx['ip_a']}; "
                f"remaining path saturated.",
                ["multipath_width=1/4", f"withdraw from {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Withdrawal of redundant next-hop advertisements collapsed ECMP multipath forwarding onto one overloaded link.",
            evidence=ev,
            troubleshooting_steps=[
                f"Investigate why {ctx['ip_a']} withdrew the backup prefixes.",
                "Check multipath limits and import policies.",
                "Confirm equal-cost next-hops return.",
            ],
        )

    def rt_te_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Shift turnover {ctx['ts']} [{ctx['site']}] — dig={ctx['ip_b']}, lease=valid, "
                f"{ctx['iface']} rx=-5.8dBm. MTR stops at {ctx['ip_a']}: 'No route to host' "
                f"(fib[{ctx['subnet']}.0/24]=empty).",
                [f"dig={ctx['ip_b']}, lease=valid", f"No route to host' (fib[{ctx['subnet']}.0/24]=empty)"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO name_ok={ctx['ip_b']} opt=-5.8dBm | "
                f"ERR edge={ctx['ip_a']} No route to host ({ctx['subnet']}.0/24 fib=0)",
                ["name_ok=" + ctx['ip_b'], f"No route to host ({ctx['subnet']}.0/24 fib=0)"],
            ),
            (
                f"NOTE {ctx['ts']} ({ctx['host']}): lookup and light levels healthy (-5.8 dBm); "
                f"router {ctx['ip_a']} returns 'No route to host' with 0 entries for {ctx['subnet']}.0/24.",
                ["light levels healthy (-5.8 dBm)", f"0 entries for {ctx['subnet']}.0/24"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The edge router has no forwarding entry for the destination subnet, returning No route to host.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check peering and static routes on {ctx['ip_a']} for {ctx['subnet']}.0/24.",
                "Review recent policy or maintenance changes.",
                "Rerun MTR after the entry returns.",
            ],
        )

    def rt_te_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Incident brief {ctx['ts']} ({ctx['host']}): TCP SYN never completes to {ctx['ip_b']}. "
                f"fw_action=PERMIT both ends. Outbound uses gw={ctx['ip_a']}; "
                f"reverse trace bounces toward unreachable hop {ctx['ip_c']}.",
                ["fw_action=PERMIT both ends", f"reverse trace bounces toward unreachable hop {ctx['ip_c']}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO sec_logs=PERMIT | "
                f"ERR tx_gw={ctx['ip_a']} rx_trace={ctx['ip_c']} (unreachable, handshake_timeout)",
                ["sec_logs=PERMIT", f"rx_trace={ctx['ip_c']} (unreachable"],
            ),
            (
                f"BRIEF {ctx['ts']} [{ctx['site']}]: security permits logged both sides for {ctx['ip_b']}; "
                f"return replies loop/stall at dead hop {ctx['ip_c']}.",
                ["security permits logged both sides", f"dead hop {ctx['ip_c']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Broken return-path routing sends replies toward an unreachable hop, preventing TCP handshakes from completing.",
            evidence=ev,
            troubleshooting_steps=[
                f"Fix the reverse route pointing to {ctx['ip_c']}.",
                "Verify both endpoints share active bidirectional paths.",
                "Retest handshake without changing permitting security rules.",
            ],
        )

    # --- 3. FIREWALL OR ACL (TEST: 3 standard + 2 ambiguous) ---
    def fw_te_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([8443, 6379, 5432, 22])
        rule = rng.choice([718, 742, 811])
        log, ev = _pick_variant(rng, [
            (
                f"Ticket transcript {ctx['ts']} | {ctx['host']} — SYNs {ctx['ip_a']}->{ctx['ip_b']}:{port} silent. "
                f"Audit: rule #{rule} tag='quarantine-temp' action=discard hit=+51.",
                [f"rule #{rule} tag='quarantine-temp'", "action=discard hit=+51"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) edge-fw: silent drop {ctx['ip_a']} -> {ctx['ip_b']}:{port} "
                f"seq={rule} label=quarantine-temp.",
                [f"silent drop {ctx['ip_a']} -> {ctx['ip_b']}:{port}", "label=quarantine-temp"],
            ),
            (
                f"AUDIT {ctx['ts']} box={ctx['host']}: match=rule_{rule} (quarantine-temp) "
                f"verdict=DROP src={ctx['ip_a']} dport={port}.",
                [f"match=rule_{rule} (quarantine-temp)", "verdict=DROP"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A stale quarantine rule at the perimeter is silently discarding outbound connections.",
            evidence=ev,
            troubleshooting_steps=[
                "Verify the host is cleared from quarantine with security ops.",
                f"Remove or expire rule #{rule}.",
                f"Confirm TCP/{port} connects cleanly.",
            ],
        )

    def fw_te_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"JSON_EVT {ctx['ts']} node={ctx['host']} "
                f"{{verdict:\"blocked\", direction:\"north-south\", proto:\"udp/123\", "
                f"src:\"{ctx['ip_a']}\", dst:\"{ctx['ip_b']}\", detail:\"zero matching permit statement\"}}",
                ['verdict:"blocked"', 'detail:"zero matching permit statement"'],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) pkt_audit: dir=north-south udp/123 {ctx['ip_a']}->{ctx['ip_b']} "
                f"action=BLOCK permit_hits=0.",
                ["udp/123", "action=BLOCK permit_hits=0"],
            ),
            (
                f"EVT {ctx['ts']} {ctx['host']}: proto=udp dport=123 src={ctx['ip_a']} dst={ctx['ip_b']} "
                f"verdict=blocked reason=no_permit.",
                ["verdict=blocked", "reason=no_permit"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="North-south UDP/123 traffic is blocked because no permit rule authorizes it.",
            evidence=ev,
            troubleshooting_steps=[
                f"Confirm whether {ctx['ip_a']} should sync time against {ctx['ip_b']}.",
                "Add a minimal UDP/123 permit or use an approved internal NTP server.",
                "Verify blocked counts stop rising.",
            ],
        )

    def fw_te_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([443, 8080, 9000])
        cap = rng.choice([8192, 16384, 32768])
        # Removed "policy translation limit" prose; emit raw table counts + RST/drop
        log, ev = _pick_variant(rng, [
            (
                f"Ops note {ctx['ts']} ({ctx['host']}): hairpin xlate table={cap}/{cap} "
                f"({ctx['ip_a']} -> VIP {ctx['ip_b']}:{port}); new_conn_reject=+64.",
                [f"hairpin xlate table={cap}/{cap}", "new_conn_reject=+64"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} appli_nat: used={cap} max={cap} dir=inside-to-vip({ctx['ip_b']}:{port}) "
                f"overflow_drops=64.",
                [f"used={cap} max={cap}", "overflow_drops=64"],
            ),
            (
                f"STAT {ctx['ts']} box={ctx['host']}: snat_hairpin_slots={cap}/{cap} full=1 "
                f"dst_vip={ctx['ip_b']}:{port} rejected_syns=48.",
                [f"snat_hairpin_slots={cap}/{cap} full=1", "rejected_syns=48"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Hairpin NAT translation capacity is exhausted on the appliance, rejecting new sessions.",
            evidence=ev,
            troubleshooting_steps=[
                "Identify clients creating excessive hairpin VIP sessions.",
                "Bypass hairpinning with direct internal routing where possible.",
                "Expand translation table capacity if load is expected.",
            ],
        )

    def fw_te_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([443, 5432, 8443])
        hits = rng.randint(85, 480)
        rtt = round(rng.uniform(0.2, 0.9), 1)
        log, ev = _pick_variant(rng, [
            (
                f"Escalation note {ctx['ts']} [{ctx['site']}] — {ctx['iface']} err=0, gw {ctx['ip_c']} rtt={rtt}ms, "
                f"lookup({ctx['fqdn']})={ctx['ip_b']}. "
                f"Counter 'deny-db-eastwest' +{hits} for {ctx['ip_a']} -> {ctx['ip_b']}:{port}.",
                [f"gw {ctx['ip_c']} rtt={rtt}ms, lookup({ctx['fqdn']})={ctx['ip_b']}", f"'deny-db-eastwest' +{hits}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO {ctx['iface']}=0err gw_rtt={rtt}ms dns={ctx['ip_b']} | "
                f"ERR rule='deny-db-eastwest' hit=+{hits} {ctx['ip_a']}->{ctx['ip_b']}:{port}",
                [f"gw_rtt={rtt}ms dns={ctx['ip_b']}", f"rule='deny-db-eastwest' hit=+{hits}"],
            ),
            (
                f"NOTE {ctx['ts']} [{ctx['site']}]: link clean and {ctx['fqdn']} resolves ({ctx['ip_b']}); "
                f"east-west counter 'deny-db-eastwest' climbed +{hits} on port {port}.",
                ["link clean", f"'deny-db-eastwest' climbed +{hits} on port {port}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An east-west security policy rule is blocking traffic to the backend port while link, routing, and name lookup are healthy.",
            evidence=ev,
            troubleshooting_steps=[
                f"Review rule deny-db-eastwest for TCP/{port}.",
                "Add a scoped exception for the authorized host.",
                "Retest calls and verify counter stops rising.",
            ],
        )

    def fw_te_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([9100, 9200, 6379])
        hits = rng.randint(60, 290)
        log, ev = _pick_variant(rng, [
            (
                f"Handoff {ctx['ts']} ({ctx['host']}): old AM log had addr_warn. "
                f"Live: ip={ctx['ip_a']} unique mac={ctx['mac_a']}. "
                f"rx at NIC ok; rule 'reject-unlisted-ingress' dport={port} pkts=+{hits}.",
                [f"ip={ctx['ip_a']} unique mac={ctx['mac_a']}", f"'reject-unlisted-ingress' dport={port} pkts=+{hits}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO arp_unique={ctx['mac_a']} | "
                f"ERR host_filter 'reject-unlisted-ingress' tcp/{port} dropped +{hits}",
                [f"arp_unique={ctx['mac_a']}", f"'reject-unlisted-ingress' tcp/{port} dropped +{hits}"],
            ),
            (
                f"OPS {ctx['ts']} ({ctx['host']}): single MAC owns {ctx['ip_a']}; "
                f"frames reach host NIC then hit 'reject-unlisted-ingress' on :{port} (+{hits}).",
                [f"single MAC owns {ctx['ip_a']}", f"hit 'reject-unlisted-ingress' on :{port}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A host packet filter rule is dropping valid incoming traffic on the scrape port; the older address warning is unrelated.",
            evidence=ev,
            troubleshooting_steps=[
                f"Update reject-unlisted-ingress on {ctx['host']} to allow the authorized scraper.",
                "Confirm packets reach the listening socket.",
                "Ignore the resolved morning warning.",
            ],
        )

    # --- 4. LINK OR INTERFACE (TEST: 3 standard + 2 ambiguous) ---
    def lk_te_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        errs = rng.randint(800, 5400)
        log, ev = _pick_variant(rng, [
            (
                f"Hardware ticket {ctx['ts']} | {ctx['host']} — "
                f"{ctx['iface']}: symbol_err=+{errs}/hr align_err=+{errs // 2}/hr; tech noted kinked patch lead.",
                [f"symbol_err=+{errs}/hr", "kinked patch lead"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) int_cnt {ctx['iface']}: alignment_faults={errs}/hr "
                f"pcs_err_block={errs // 3}; tight bend radius reported in rack.",
                [f"alignment_faults={errs}/hr", "tight bend radius reported"],
            ),
            (
                f"L1_STAT {ctx['ts']} box={ctx['host']}: {ctx['iface']} rx_align_err=+{errs} "
                f"symbol_err=+{errs} over 60m.",
                [f"rx_align_err=+{errs}", f"symbol_err=+{errs}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Physical cable stress/bending is corrupting Layer 1 signals and causing symbol/alignment errors.",
            evidence=ev,
            troubleshooting_steps=[
                "Replace or reroute the bent patch cable.",
                "Ensure proper bend-radius cable management.",
                "Clear counters and confirm faults stop rising.",
            ],
        )

    def lk_te_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # FIXED: 1000BASE-T uses ALL 4 pairs! Severe NEXT/SNR degradation on pair 3 forces 10G->1G downshift.
        loss = rng.randint(25, 65)
        log, ev = _pick_variant(rng, [
            (
                f"Probe summary {ctx['ts']} ({ctx['host']}): {ctx['iface']} downshifted 10G->1G, frame_loss={loss}%; "
                f"cable certifier: all 4 pairs continuous, pair 3 NEXT/SNR failed 10G margin.",
                ["downshifted 10G->1G", "pair 3 NEXT/SNR failed 10G margin"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} phy: {ctx['iface']} speed=1000Mb/s (was 10000Mb/s), loss={loss}%; "
                f"Cat6A pair 3 high crosstalk/SNR degradation.",
                ["speed=1000Mb/s (was 10000Mb/s)", "pair 3 high crosstalk/SNR degradation"],
            ),
            (
                f"DIAG {ctx['ts']} box={ctx['host']}: {ctx['iface']} loss={loss}% link=1G (expected 10G); "
                f"SNR margin fail on pair 3.",
                ["link=1G (expected 10G)", "SNR margin fail on pair 3"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Signal/crosstalk degradation on Cat6A pair 3 forced downshift from 10G to 1G and heavy frame loss.",
            evidence=ev,
            troubleshooting_steps=[
                "Swap the patch cable and re-certify the Cat6A run.",
                "Re-terminate or move to a spare jack if NEXT/SNR still fails.",
                "Confirm 10G negotiation and 0% frame loss.",
            ],
        )

    def lk_te_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        # FIXED: wall-jack patch loop triggers BPDU guard (NOT loop-guard!)
        log, ev = _pick_variant(rng, [
            (
                f"Switch console {ctx['ts']} [{ctx['host']}]: %SPANTREE-2-BLOCK_BPDUGUARD: "
                f"received own BPDU on edge port {ctx['iface']} -> err-disable (bpduguard).",
                ["BLOCK_BPDUGUARD", "err-disable (bpduguard)"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) stp_edge: {ctx['iface']} shut down reason=bpduguard; "
                f"self-originated BPDU looped back across wall jacks.",
                ["reason=bpduguard", "self-originated BPDU looped back"],
            ),
            (
                f"SW_EVT {ctx['ts']} {ctx['host']}: edge={ctx['iface']} state=err-disabled(bpduguard) "
                f"rx_bpdu_cnt=3 src_mac=self.",
                ["state=err-disabled(bpduguard)", "src_mac=self"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A patch loop between two wall jacks bounced the switch's own BPDU back into an edge port, triggering BPDU guard.",
            evidence=ev,
            troubleshooting_steps=[
                "Locate and remove the jumper cable bridging the two wall jacks.",
                "Verify broadcast rates return to normal.",
                "Re-enable the port after removing the physical loop.",
            ],
        )

    def lk_te_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        rx = round(rng.uniform(-30.4, -25.1), 1)
        log, ev = _pick_variant(rng, [
            (
                f"Oncall log {ctx['ts']} [{ctx['site']}] — API timeouts from {ctx['host']}; "
                f"fw_drops=0, nbr_timers=ok. "
                f"DOM {ctx['iface']}: rx_light={rx}dBm (floor=-18dBm), carrier_flaps=6.",
                ["fw_drops=0", f"rx_light={rx}dBm (floor=-18dBm)"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO policy_drop=0 timers_match=true | "
                f"ERR {ctx['iface']} rx={rx}dBm (min -18dBm) flaps=6",
                ["policy_drop=0", f"rx={rx}dBm (min -18dBm)"],
            ),
            (
                f"LOG {ctx['ts']} [{ctx['site']}]: security appliance shows 0 drops; "
                f"transceiver {ctx['iface']} reads {rx} dBm (below -18 dBm floor) with burst flaps.",
                ["0 drops", f"{rx} dBm (below -18 dBm floor)"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Low optical receive power is causing physical carrier flaps that manifest as API/peering timeouts.",
            evidence=ev,
            troubleshooting_steps=[
                f"Clean fiber ferrules and swap the patch lead on {ctx['iface']}.",
                "Test TX power at the far-end optic.",
                "Verify carrier stays stable above -18 dBm.",
            ],
        )

    def lk_te_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        free = rng.randint(45, 190)
        log, ev = _pick_variant(rng, [
            (
                f"Chat excerpt {ctx['ts']} ({ctx['host']}): user sees no IP / no portal. "
                f"pool_free={free} (adjacent desk ok). "
                f"Switch {ctx['iface']}: status=notconnect (no_signal).",
                [f"pool_free={free}", f"{ctx['iface']}: status=notconnect"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO leases_avail={free} neighbor_ok=true | "
                f"ERR switch_port={ctx['iface']} status=notconnect signal=none",
                [f"leases_avail={free}", f"switch_port={ctx['iface']} status=notconnect"],
            ),
            (
                f"NOTE {ctx['ts']} ({ctx['host']}): scope still has {free} free addresses; "
                f"closet port {ctx['iface']} reads notconnect with zero electrical link.",
                [f"{free} free addresses", f"port {ctx['iface']} reads notconnect"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The switch port has no physical link (notconnect), preventing any traffic or lease request.",
            evidence=ev,
            troubleshooting_steps=[
                "Check patch cord seating at both workstation and wall jack.",
                "Verify the jack is patched to the active switch port.",
                "Confirm status changes to connected before retesting.",
            ],
        )

    # --- 5. DHCP OR IP CONFLICT (TEST: 3 standard + 2 ambiguous) ---
    def dh_te_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        apipa = f"169.254.{rng.randint(20,220)}.{rng.randint(5,250)}"
        log, ev = _pick_variant(rng, [
            (
                f"Desktop report {ctx['ts']} | {ctx['host']} — bound={apipa}/16 post dock; "
                f"VLAN {ctx['vlan']} offer_rx=0 after 4 retries.",
                [f"bound={apipa}/16", f"VLAN {ctx['vlan']} offer_rx=0"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) netboot: active_ip={apipa} (link-local); "
                f"address broker sent 0 offers on vlan={ctx['vlan']}.",
                [f"active_ip={apipa} (link-local)", f"sent 0 offers on vlan={ctx['vlan']}"],
            ),
            (
                f"LOG {ctx['ts']} box={ctx['host']}: vlan={ctx['vlan']} discover_timeouts=4 -> "
                f"self_assigned={apipa}.",
                ["discover_timeouts=4", f"self_assigned={apipa}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="No address offer arrived on the VLAN, leaving the docked host on a link-local 169.254.x.x IP.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify scope capacity and relay config on VLAN {ctx['vlan']}.",
                "Confirm the central DHCP service is healthy.",
                "Renew client configuration afterward.",
            ],
        )

    def dh_te_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Switch trap {ctx['ts']} ({ctx['host']}): ip={ctx['ip_a']} ({ctx['subnet']}.0/24) "
                f"claimed by {ctx['mac_a']} and {ctx['mac_b']}; arp_owner_changes=12/m.",
                [f"claimed by {ctx['mac_a']} and {ctx['mac_b']}", "arp_owner_changes=12/m"],
            ),
            (
                f"{ctx['ts']} box={ctx['host']} arp-trap: {ctx['ip_a']} maps alternately to "
                f"{ctx['mac_a']} / {ctx['mac_b']} (thrash_cnt=12).",
                [f"{ctx['mac_a']} / {ctx['mac_b']}", "thrash_cnt=12"],
            ),
            (
                f"TRAP {ctx['ts']} ({ctx['host']}): two hw_addrs ({ctx['mac_a']}, {ctx['mac_b']}) "
                f"answered for {ctx['ip_a']} inside {ctx['subnet']}.0/24.",
                [f"two hw_addrs ({ctx['mac_a']}, {ctx['mac_b']})", f"answered for {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Two different devices are claiming the same IPv4 address, causing ARP thrashing.",
            evidence=ev,
            troubleshooting_steps=[
                f"Trace switch ports for {ctx['mac_a']} and {ctx['mac_b']}.",
                "Remove the duplicate static assignment or overlap.",
                "Clear neighbor tables and verify single ownership.",
            ],
        )

    def dh_te_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Raw snooping packet log (removed "consumer router plugged backwards" prose!)
        fake_gw = f"192.168.{rng.choice([0, 1])}.1"
        log, ev = _pick_variant(rng, [
            (
                f"NOC alert {ctx['ts']} [{ctx['host']}]: snooping_guard drop pkt=OFFER "
                f"in_port={ctx['iface']}(untrusted) src_mac={ctx['mac_a']} opt3_gw={fake_gw}.",
                [f"drop pkt=OFFER in_port={ctx['iface']}(untrusted)", f"opt3_gw={fake_gw}"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) snoop: access port {ctx['iface']} (untrusted) sent "
                f"yiaddr=192.168.1.101 gw={fake_gw} mac={ctx['mac_a']} -> dropped.",
                [f"access port {ctx['iface']} (untrusted)", f"gw={fake_gw}"],
            ),
            (
                f"TRAP {ctx['ts']} box={ctx['host']}: pkt=DHCPOFFER rx_untrusted={ctx['iface']} "
                f"srv={fake_gw} mac={ctx['mac_a']} action=DROP.",
                [f"pkt=DHCPOFFER rx_untrusted={ctx['iface']}", f"srv={fake_gw}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An unauthorized (rogue) DHCP server connected to an untrusted access port is sending rogue OFFER packets.",
            evidence=ev,
            troubleshooting_steps=[
                f"Locate and disconnect the device on {ctx['iface']} ({ctx['mac_a']}).",
                "Keep DHCP snooping enabled on access switches.",
                "Force nearby clients to renew from the authorized server.",
            ],
        )

    def dh_te_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"Shift note {ctx['ts']} [{ctx['site']}] — ssh drops; lookup_ok=true (VLAN {ctx['vlan']}), "
                f"{ctx['iface']} err=0. Pcap: GARP is-at {ctx['mac_b']} for {ctx['ip_a']} (expected {ctx['mac_a']}).",
                ["lookup_ok=true", f"GARP is-at {ctx['mac_b']} for {ctx['ip_a']} (expected {ctx['mac_a']})"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO dns_ok=true {ctx['iface']}_crc=0 | "
                f"ERR pcap GARP {ctx['ip_a']} claimed_by={ctx['mac_b']} (owner={ctx['mac_a']})",
                ["dns_ok=true", f"GARP {ctx['ip_a']} claimed_by={ctx['mac_b']}"],
            ),
            (
                f"NOTE {ctx['ts']} [{ctx['site']}]: port counters clean and VLAN {ctx['vlan']} resolver passes; "
                f"sniff shows unsolicited ARP replies from {ctx['mac_b']} taking over {ctx['ip_a']}.",
                ["resolver passes", f"ARP replies from {ctx['mac_b']} taking over {ctx['ip_a']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A conflicting host keeps taking over the IP address via gratuitous ARP replies.",
            evidence=ev,
            troubleshooting_steps=[
                f"Identify the device behind {ctx['mac_b']} and fix its conflicting IP.",
                "Verify pools exclude static addresses.",
                "Clear ARP entries and check SSH stability.",
            ],
        )

    def dh_te_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # FIXED: mathematically guaranteed gateway (.1) is OUTSIDE VM's /26 (.130-.240)!
        gw_ip = f"{ctx['subnet']}.1"
        vm_ip = f"{ctx['subnet']}.{rng.randint(130, 240)}"
        sib_ip = f"{ctx['subnet']}.{rng.randint(20, 60)}"
        log, ev = _pick_variant(rng, [
            (
                f"Ops chat {ctx['ts']} ({ctx['host']}): fw_rules match sibling {sib_ip}/24 (OK). "
                f"VM addr={vm_ip}/26, gw={gw_ip}; `ip route get {gw_ip}` -> Network is unreachable.",
                [f"sibling {sib_ip}/24 (OK)", f"VM addr={vm_ip}/26, gw={gw_ip}; `ip route get {gw_ip}` -> Network is unreachable"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} | INFO sg_parity=true (sib={sib_ip}/24 ok) | "
                f"ERR inet={vm_ip}/26 gw={gw_ip} -> ENETUNREACH",
                ["sg_parity=true", f"inet={vm_ip}/26 gw={gw_ip} -> ENETUNREACH"],
            ),
            (
                f"CHAT {ctx['ts']} ({ctx['host']}): policies identical to working {sib_ip}/24; "
                f"fresh VM shows inet {vm_ip}/26 with default via {gw_ip} failing 'Network is unreachable'.",
                [f"working {sib_ip}/24", f"inet {vm_ip}/26 with default via {gw_ip}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A misconfigured /26 netmask (instead of /24) places gateway .1 outside the VM's local subnet, causing Network is unreachable.",
            evidence=ev,
            troubleshooting_steps=[
                f"Change prefix length on {ctx['host']} from /26 to /24.",
                "Fix the VM provisioning template or DHCP scope mask.",
                f"Verify reachability to {gw_ip} and {ctx['fqdn']}.",
            ],
        )

    raw_test = [
        ("dns_te_01", "dns_failure", "dns_te_eai_again_timeout", False, dns_te_01),
        ("dns_te_02", "dns_failure", "dns_te_split_view_rfc1918", False, dns_te_02),
        ("dns_te_03", "dns_failure", "dns_te_lame_delegation_aa0", False, dns_te_03),
        ("dns_te_amb_01", "dns_failure", "dns_te_amb_acl_sfp_ok_getaddrinfo", True, dns_te_amb_01),
        ("dns_te_amb_02", "dns_failure", "dns_te_amb_arp_route_ok_stale_zone", True, dns_te_amb_02),
        ("rt_te_01", "routing_or_bgp", "rt_te_leaked_more_specific_hijack", False, rt_te_01),
        ("rt_te_02", "routing_or_bgp", "rt_te_redistribution_skipped", False, rt_te_02),
        ("rt_te_03", "routing_or_bgp", "rt_te_ecmp_collapse_withdraw", False, rt_te_03),
        ("rt_te_amb_01", "routing_or_bgp", "rt_te_amb_dns_link_ok_empty_fib", True, rt_te_amb_01),
        ("rt_te_amb_02", "routing_or_bgp", "rt_te_amb_fw_ok_return_dead_hop", True, rt_te_amb_02),
        ("fw_te_01", "firewall_or_acl", "fw_te_stale_quarantine_rule", False, fw_te_01),
        ("fw_te_02", "firewall_or_acl", "fw_te_json_blocked_udp123", False, fw_te_02),
        ("fw_te_03", "firewall_or_acl", "fw_te_hairpin_nat_limit", False, fw_te_03),
        ("fw_te_amb_01", "firewall_or_acl", "fw_te_amb_link_dns_ok_eastwest_deny", True, fw_te_amb_01),
        ("fw_te_amb_02", "firewall_or_acl", "fw_te_amb_old_dhcp_warn_host_filter", True, fw_te_amb_02),
        ("lk_te_01", "link_or_interface", "lk_te_bent_patch_alignment", False, lk_te_01),
        ("lk_te_02", "link_or_interface", "lk_te_cat6a_pair3_downshift", False, lk_te_02),
        ("lk_te_03", "link_or_interface", "lk_te_walljack_bpduguard", False, lk_te_03),
        ("lk_te_amb_01", "link_or_interface", "lk_te_amb_fw_ok_dom_low_rx", True, lk_te_amb_01),
        ("lk_te_amb_02", "link_or_interface", "lk_te_amb_pool_ok_notconnect", True, lk_te_amb_02),
        ("dh_te_01", "dhcp_or_ip_conflict", "dh_te_docking_169_254_timeout", False, dh_te_01),
        ("dh_te_02", "dhcp_or_ip_conflict", "dh_te_arp_thrash_collision", False, dh_te_02),
        ("dh_te_03", "dhcp_or_ip_conflict", "dh_te_rogue_offer_snooping", False, dh_te_03),
        ("dh_te_amb_01", "dhcp_or_ip_conflict", "dh_te_amb_dns_link_ok_garp_steal", True, dh_te_amb_01),
        ("dh_te_amb_02", "dhcp_or_ip_conflict", "dh_te_amb_fw_ok_wrong_netmask", True, dh_te_amb_02),
    ]
    for tid, cat, sg, is_amb, fn in raw_test:
        templates.append(TemplateDef(tid, cat, sg, is_amb, fn))
    return templates
