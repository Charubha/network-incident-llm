"""Training-only scenario templates (50 total: 10 per category).

Design rules:
  - 8 standard + 2 ambiguous/misleading templates per category.
  - Logs emit raw symptoms, protocol codes, counters, and measurements
    rather than stating the diagnosis outright.
  - Each template includes 3 distinct wording/structure variants (plus
    optional harmless context lines) so sibling examples differ in more
    than just numbers and hostnames.
  - All templates here are used ONLY for the train split.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ExampleSpec:
    log: str
    probable_cause: str
    evidence: list[str]
    troubleshooting_steps: list[str]


@dataclass(frozen=True)
class TemplateDef:
    template_id: str
    category: str
    scenario_group: str
    is_ambiguous: bool
    render: Callable[[random.Random, dict], ExampleSpec]


def _pick_different(rng: random.Random, items: list[str], exclude: str) -> str:
    choices = [x for x in items if x != exclude]
    return rng.choice(choices) if choices else exclude


def _opt_noise(rng: random.Random, lines: list[str]) -> str:
    if rng.random() < 0.45:
        return " | " + rng.choice(lines)
    return ""


def _pick_variant(rng: random.Random, options: list[tuple[str, list[str]]]) -> tuple[str, list[str]]:
    return rng.choice(options)


def build_train_templates() -> list[TemplateDef]:
    templates: list[TemplateDef] = []

    # =====================================================================
    # 1. DNS FAILURE (10 train templates: 8 standard + 2 ambiguous)
    # =====================================================================
    def dns_tr_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        ms = rng.choice([3000, 4500, 5000, 8000, 10000])
        tries = rng.randint(2, 4)
        noise = _opt_noise(rng, ["INFO systemd: cron completed", "INFO kernel: clock sync ok", "WARN disk_usage=/var 71%"])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} resolver-svc[{ctx['pid']}]: "
                f"q={ctx['fqdn']} type=A server={ctx['ip_a']}:53 elapsed={ms}ms attempts={tries} reply=NONE{noise}",
                [f"q={ctx['fqdn']} type=A server={ctx['ip_a']}:53 elapsed={ms}ms", "reply=NONE"],
            ),
            (
                f"[{ctx['ts']}] ({ctx['host']}) stub query for {ctx['fqdn']} sent to {ctx['ip_a']} UDP/53; "
                f"{tries} packets unacknowledged after {ms}ms{noise}",
                [f"stub query for {ctx['fqdn']} sent to {ctx['ip_a']} UDP/53", f"{tries} packets unacknowledged after {ms}ms"],
            ),
            (
                f"{ctx['ts']} host={ctx['host']} svc=unbound-fwd: upstream={ctx['ip_a']} unresponsive "
                f"on {ctx['fqdn']} ({ms}ms wait, {tries} retries exhausted); caller received ETIMEDOUT{noise}",
                [f"upstream={ctx['ip_a']} unresponsive on {ctx['fqdn']}", f"{tries} retries exhausted"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The configured upstream DNS forwarder is unreachable or overloaded, causing lookup timeouts.",
            evidence=ev,
            troubleshooting_steps=[
                f"Test direct queries against forwarder {ctx['ip_a']} from {ctx['host']}.",
                "Verify UDP/TCP port 53 connectivity to the forwarder.",
                "Inspect forwarder service health and load, or fail over to a secondary resolver.",
            ],
        )

    def dns_tr_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        app = rng.choice(["billing-worker", "sync-daemon", "report-job", "auth-proxy"])
        qtype = rng.choice(["A", "AAAA", "SRV"])
        code = rng.choice(["NXDOMAIN", "NOERROR an=0"])
        log, ev = _pick_variant(rng, [
            (
                f"[{ctx['ts']}] service={app} host={ctx['host']} "
                f"query={ctx['fqdn']} qtype={qtype} rcode={code} auth={ctx['ip_a']} answers=0",
                [f"query={ctx['fqdn']} qtype={qtype} rcode={code}", "answers=0"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} {app}[{ctx['pid']}]: "
                f"getaddrinfo({ctx['fqdn']}) -> status={code} from authority {ctx['ip_a']} ({qtype} query empty)",
                [f"getaddrinfo({ctx['fqdn']}) -> status={code}", f"{qtype} query empty"],
            ),
            (
                f"{ctx['ts']} app={app} node={ctx['host']}: lookup returned {code} for {ctx['fqdn']} ({qtype}); "
                f"SOA returned by {ctx['ip_a']}, answer section count=0",
                [f"lookup returned {code} for {ctx['fqdn']}", "answer section count=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The requested record does not exist in the authoritative zone (or the hostname is misspelled).",
            evidence=ev,
            troubleshooting_steps=[
                f"Check the spelling of {ctx['fqdn']} in {app} configuration.",
                f"Inspect the authoritative zone on {ctx['ip_a']} for the missing {qtype} record.",
                "Confirm whether a recent service rename dropped the zone entry.",
            ],
        )

    def dns_tr_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        serial_old = rng.randint(2026010101, 2026030109)
        serial_new = serial_old + rng.randint(1, 5)
        ttl = rng.choice([3600, 7200, 14400, 86400])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} host={ctx['host']}: "
                f"cache@{ctx['host']} returns {ctx['ip_a']} (SOA {serial_old}, rem_ttl={ttl}s) for {ctx['fqdn']}; "
                f"primary@{ctx['ip_c']} answers {ctx['ip_b']} (SOA {serial_new}).",
                [f"returns {ctx['ip_a']} (SOA {serial_old}, rem_ttl={ttl}s)", f"primary@{ctx['ip_c']} answers {ctx['ip_b']} (SOA {serial_new})"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) compare_rr {ctx['fqdn']}: "
                f"recursive={ctx['ip_a']} ttl={ttl}s serial={serial_old} | auth={ctx['ip_b']} serial={serial_new}; "
                f"clients still dial {ctx['ip_a']} and get RST.",
                [f"recursive={ctx['ip_a']} ttl={ttl}s serial={serial_old}", f"auth={ctx['ip_b']} serial={serial_new}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} dns-diff: {ctx['fqdn']} local_answer={ctx['ip_a']} soa={serial_old} "
                f"expires_in={ttl}s; master_answer={ctx['ip_b']} soa={serial_new}.",
                [f"local_answer={ctx['ip_a']} soa={serial_old} expires_in={ttl}s", f"master_answer={ctx['ip_b']} soa={serial_new}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A stale cached DNS record with a long remaining TTL is still returning the old IP address after a migration.",
            evidence=ev,
            troubleshooting_steps=[
                f"Flush local and recursive caches serving {ctx['host']}.",
                "Verify secondary zone replication is pulling the newer SOA serial.",
                "Use shorter TTLs before future migrations.",
            ],
        )

    def dns_tr_04(rng: random.Random, ctx: dict) -> ExampleSpec:
        detail = rng.choice([
            "RRSIG inception/expiration window check failed",
            "DS digest did not match DNSKEY keytag",
            "NSEC denial proof signature invalid",
        ])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} validator[{ctx['pid']}]: "
                f"q={ctx['fqdn']} ad=0 status=SERVFAIL; {detail}; caller={ctx['ip_a']}",
                [f"q={ctx['fqdn']} ad=0 status=SERVFAIL", detail],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} dns-val: cryptographic chain check aborted on {ctx['fqdn']} "
                f"({detail}); returned SERVFAIL to {ctx['ip_a']}.",
                [f"({detail})", f"returned SERVFAIL to {ctx['ip_a']}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} unbound: info: validation failure <{ctx['fqdn']}. A IN>: "
                f"{detail}; sending SERVFAIL to stub {ctx['ip_a']}",
                [f"validation failure <{ctx['fqdn']}. A IN>: {detail}", "sending SERVFAIL"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="DNSSEC signature validation failed, causing the validating resolver to return SERVFAIL.",
            evidence=ev,
            troubleshooting_steps=[
                "Check system clock synchronization on the validating host.",
                f"Inspect zone signing keys, RRSIG expiration, and DS records ({detail}).",
                "Re-sign or complete the key rollover on the authoritative zone.",
            ],
        )

    def dns_tr_05(rng: random.Random, ctx: dict) -> ExampleSpec:
        search_a = rng.choice(["corp-north.example", "internal-east.example"])
        search_b = _pick_different(rng, ["corp-north.example", "internal-east.example", "ops-west.example"], search_a)
        short = rng.choice(["metrics", "inventory", "vault", "queue"])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} client: query '{short}' tried '{short}.{search_a}' -> NXDOMAIN; "
                f"manual lookup '{short}.{search_b}' -> {ctx['ip_b']} (NOERROR).",
                [f"query '{short}' tried '{short}.{search_a}' -> NXDOMAIN", f"manual lookup '{short}.{search_b}' -> {ctx['ip_b']}"],
            ),
            (
                f"WARN {ctx['ts']} ({ctx['host']}): resolv.conf search={search_a}; "
                f"short name {short} returns not-found. Querying FQDN {short}.{search_b} succeeds ({ctx['ip_b']}).",
                [f"search={search_a}; short name {short} returns not-found", f"FQDN {short}.{search_b} succeeds ({ctx['ip_b']})"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} app-probe: target={short} expanded_to={short}.{search_a} rc=NXDOMAIN | "
                f"alt_fqdn={short}.{search_b} rc=NOERROR ip={ctx['ip_b']}",
                [f"expanded_to={short}.{search_a} rc=NXDOMAIN", f"alt_fqdn={short}.{search_b} rc=NOERROR"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The client's configured search-domain list omits the suffix where the record actually lives.",
            evidence=ev,
            troubleshooting_steps=[
                f"Update search domains on {ctx['host']} to include {search_b}.",
                "Prefer fully qualified names in application configuration.",
                "Retest short-name resolution after reloading resolver settings.",
            ],
        )

    def dns_tr_06(rng: random.Random, ctx: dict) -> ExampleSpec:
        acl_src = f"{ctx['subnet']}.0/24"
        sport = rng.randint(30000, 60000)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} named[{ctx['pid']}]: "
                f"client {ctx['ip_a']}#{sport} ({ctx['fqdn']}): query (cache) '{ctx['fqdn']}/A/IN' denied; "
                f"flags: qr rd; rcode=REFUSED ra=0",
                [f"query (cache) '{ctx['fqdn']}/A/IN' denied", "rcode=REFUSED ra=0"],
            ),
            (
                f"{ctx['ts']} host={ctx['host']} rec-daemon: src={ctx['ip_a']} subnet={acl_src} "
                f"asked={ctx['fqdn']} IN A -> rcode=REFUSED (allow_list_match=false, ra=0)",
                [f"asked={ctx['fqdn']} IN A -> rcode=REFUSED", "allow_list_match=false, ra=0"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} resolver: recursion_available=0 REFUSED for {ctx['ip_a']}#{sport} "
                f"querying {ctx['fqdn']}; client prefix {acl_src} not in permitted set.",
                ["recursion_available=0 REFUSED", f"client prefix {acl_src} not in permitted set"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The resolver's recursion ACL rejects recursive queries from the client's subnet.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify whether subnet {acl_src} should be permitted to recurse on {ctx['host']}.",
                "Add the subnet to the recursion allow list or repoint clients to the correct resolver.",
                "Reload the DNS service and confirm RA=1 replies return.",
            ],
        )

    def dns_tr_07(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Technically accurate EDNS/UDP payload sizes (<= 1472B unfragmented on 1500B MTU)
        edns_sz = rng.choice([512, 1232, 1400])
        full_sz = rng.choice([1780, 2140, 2680])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} cap={ctx['host']} {ctx['ip_a']}->{ctx['ip_b']}: "
                f"UDP/53 reply {ctx['fqdn']} bytes={edns_sz} flag_TC=1 (full_rr={full_sz}B); "
                f"follow-up TCP/53 SYN x3 got no SYN-ACK.",
                [f"UDP/53 reply {ctx['fqdn']} bytes={edns_sz} flag_TC=1", "follow-up TCP/53 SYN x3 got no SYN-ACK"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} probe-dns: query={ctx['fqdn']} edns_buf={edns_sz} "
                f"response_len={full_sz}B truncated=true; retry_proto=TCP port=53 state=timeout",
                ["truncated=true", "retry_proto=TCP port=53 state=timeout"],
            ),
            (
                f"[{ctx['ts']}] node={ctx['host']} dig-trace: {ctx['fqdn']} @{ctx['ip_b']} -> TC=1 "
                f"(udp_cap={edns_sz}B, need={full_sz}B); TCP/53 connect to {ctx['ip_b']} timed out.",
                [f"TC=1 (udp_cap={edns_sz}B, need={full_sz}B)", f"TCP/53 connect to {ctx['ip_b']} timed out"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Large DNS responses exceeded the UDP payload cap (TC=1), and the fallback TCP/53 connection timed out.",
            evidence=ev,
            troubleshooting_steps=[
                f"Allow and verify TCP port 53 reachability between {ctx['ip_a']} and {ctx['ip_b']}.",
                "Check EDNS buffer sizing and path MTU along the route.",
                "Retest with forced TCP lookup (+tcp) to verify the full record returns.",
            ],
        )

    def dns_tr_08(rng: random.Random, ctx: dict) -> ExampleSpec:
        zone = ctx["domain"]
        hours = rng.choice([24, 48, 72])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} named: AXFR {zone} from {ctx['ip_a']} returned rcode=NOTAUTH (TSIG badkey); "
                f"zone age={hours}h past expire, client queries now return SERVFAIL.",
                [f"AXFR {zone} from {ctx['ip_a']} returned rcode=NOTAUTH", "client queries now return SERVFAIL"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} zone-sync: {zone} IXFR/AXFR @{ctx['ip_a']} rejected code=NOTAUTH; "
                f"local copy expired ({hours}h old), emitting SERVFAIL.",
                ["rejected code=NOTAUTH", "emitting SERVFAIL"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} dns-secnd: transfer {zone} peer={ctx['ip_a']} status=NOTAUTH tsig_err=1; "
                f"expire_timer=0 -> serving SERVFAIL",
                ["status=NOTAUTH tsig_err=1", "expire_timer=0 -> serving SERVFAIL"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Zone transfer authentication (TSIG) failed, causing the secondary zone to expire and serve SERVFAIL.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify matching TSIG key names and secrets between {ctx['host']} and {ctx['ip_a']}.",
                "Confirm clock skew is within the TSIG fudge window.",
                f"Trigger a manual AXFR for {zone} and verify queries stop returning SERVFAIL.",
            ],
        )

    def dns_tr_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        cpu = rng.randint(82, 95)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} app=checkout: HTTP 502 rate=18% cpu={cpu}%; "
                f"recent fw_audit=WARN (unrelated rule edit). Live check: policy=permit iface={ctx['iface']} err=0. "
                f"Query {ctx['fqdn']} @{ctx['ip_a']}:53 returned rcode=REFUSED.",
                [f"Query {ctx['fqdn']} @{ctx['ip_a']}:53 returned rcode=REFUSED", "policy=permit"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} alert=502_burst cpu={cpu}%: "
                f"link {ctx['iface']} up/up crc=0, outbound TCP/443 permit counter +140. "
                f"App stderr: resolve({ctx['fqdn']}) via {ctx['ip_a']} received REFUSED.",
                [f"resolve({ctx['fqdn']}) via {ctx['ip_a']} received REFUSED", "crc=0"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} | WARN cpu={cpu}% | INFO fw_check=allow | "
                f"INFO nic={ctx['iface']} drops=0 | ERR stub_query name={ctx['fqdn']} srv={ctx['ip_a']} rcode=REFUSED",
                [f"stub_query name={ctx['fqdn']} srv={ctx['ip_a']} rcode=REFUSED", "fw_check=allow"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The configured nameserver is refusing queries for the backend hostname despite healthy link, policy, and noisy CPU alerts.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect view/ACL settings on nameserver {ctx['ip_a']} for client {ctx['host']}.",
                "Test lookups for the backend hostname from a sibling host.",
                "Recheck HTTP 502 rates once queries return NOERROR.",
            ],
        )

    def dns_tr_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Use HTTP health endpoint on raw IP to avoid TLS SNI/CN caveat
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} site={ctx['site']}: "
                f"Caller guessed lease loss or ACL drop for {ctx['fqdn']}. "
                f"Check: lease ttl=6h valid, route {ctx['ip_b']} present, curl http://{ctx['ip_b']}:8080/health -> 200 OK. "
                f"dig {ctx['fqdn']} @{ctx['ip_a']} -> NOERROR, answer=0 (A/AAAA empty).",
                [f"curl http://{ctx['ip_b']}:8080/health -> 200 OK", f"dig {ctx['fqdn']} @{ctx['ip_a']} -> NOERROR, answer=0"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) triage: dhcp_lease=BOUND route_ok=true direct_http=200 ({ctx['ip_b']}:8080); "
                f"host_query {ctx['fqdn']} via internal={ctx['ip_a']} returned NOERROR with 0 A/AAAA records.",
                ["direct_http=200", "NOERROR with 0 A/AAAA records"],
            ),
            (
                f"[{ctx['ts']}] site={ctx['site']} {ctx['host']}: "
                f"Direct socket to {ctx['ip_b']}:8080 responds 200; lease valid (5h left). "
                f"Internal resolver {ctx['ip_a']} replies NOERROR ancount=0 for {ctx['fqdn']} A/AAAA.",
                [f"Direct socket to {ctx['ip_b']}:8080 responds 200", "NOERROR ancount=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The internal resolver returns an empty NOERROR (NODATA) answer for the hostname while the IP endpoint is healthy and reachable.",
            evidence=ev,
            troubleshooting_steps=[
                f"Compare internal and authoritative zone records for {ctx['fqdn']}.",
                "Check for a deleted A/AAAA record or orphaned CNAME in the internal zone.",
                "Restore the record and flush client resolver caches.",
            ],
        )

    # =====================================================================
    # 2. ROUTING OR BGP (10 train templates: 8 standard + 2 ambiguous)
    # =====================================================================
    def rt_tr_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        hold = rng.choice([90, 120, 180])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} routingd[{ctx['pid']}]: "
                f"AS{ctx['asn']} peer={ctx['ip_a']} fsm=Established->Idle; hold_timer={hold}s expired (rx_keepalive=0)",
                [f"peer={ctx['ip_a']} fsm=Established->Idle", f"hold_timer={hold}s expired (rx_keepalive=0)"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} bgpd: %BGP-3-NOTIFICATION sent to {ctx['ip_a']} (AS{ctx['asn']}) "
                f"4/0 (Hold Timer Expired after {hold}s); session down",
                [f"NOTIFICATION sent to {ctx['ip_a']}", f"Hold Timer Expired after {hold}s"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} peer={ctx['ip_a']} asn={ctx['asn']}: "
                f"last_keepalive_age={hold + 1}s (> {hold}s limit); state reset to Idle",
                [f"last_keepalive_age={hold + 1}s", "state reset to Idle"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The BGP peering session dropped because keepalives stopped arriving before the hold timer expired.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check reachability and control-plane policing toward {ctx['ip_a']}.",
                "Verify peer router health, CPU load, and session uptime remotely.",
                "Review recent peering timer or filter changes.",
            ],
        )

    def rt_tr_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        pfx = f"{ctx['subnet']}.0/24"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} fib-audit: "
                f"prefix={pfx} fib_entry=absent; last_update=WITHDRAW via AS{ctx['asn']}; egress=null0",
                [f"prefix={pfx} fib_entry=absent", f"last_update=WITHDRAW via AS{ctx['asn']}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} bgp-upd: received WITHDRAW {pfx} from {ctx['ip_a']} (AS{ctx['asn']}); "
                f"active table now has 0 matching routes, packets hit null0.",
                [f"received WITHDRAW {pfx}", "active table now has 0 matching routes"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} rib-mon: {pfx} removed after AS{ctx['asn']} withdrawal; "
                f"lookup({ctx['ip_b']}) -> discard",
                [f"{pfx} removed after AS{ctx['asn']} withdrawal", f"lookup({ctx['ip_b']}) -> discard"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An upstream path withdrawal removed the prefix from the routing/forwarding table, blackholing traffic.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify whether AS{ctx['asn']} intentionally stopped announcing {pfx}.",
                "Inspect backup paths and inbound route policies on edge routers.",
                "Confirm the prefix returns to the FIB once re-advertised.",
            ],
        )

    def rt_tr_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        area = rng.choice(["0.0.0.0", "0.0.0.10", "0.0.0.22"])
        mtu_a = 1500
        mtu_b = rng.choice([1400, 1450, 9000])
        log, ev = _pick_variant(rng, [
            (
                f"[{ctx['ts']}] {ctx['host']} ospfd[{ctx['pid']}]: "
                f"nbr={ctx['ip_a']} area={area} state=EXSTART dbd_retries=12 local_mtu={mtu_a} peer_dbd_mtu={mtu_b}",
                [f"nbr={ctx['ip_a']} area={area} state=EXSTART", f"local_mtu={mtu_a} peer_dbd_mtu={mtu_b}"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} ospf-trace: neighbor {ctx['ip_a']} (area {area}) "
                f"stalled in EXSTART/EXCHANGE; rx DBD packet reports MTU={mtu_b} (local={mtu_a})",
                ["stalled in EXSTART/EXCHANGE", f"rx DBD packet reports MTU={mtu_b} (local={mtu_a})"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} area={area}: {ctx['ip_a']} DBD seq exchange retransmitting; "
                f"fsm=EXSTART if_mtu={mtu_a} nbr_mtu={mtu_b}",
                ["fsm=EXSTART", f"if_mtu={mtu_a} nbr_mtu={mtu_b}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Mismatched interface MTUs between OSPF neighbors prevent database descriptor exchange from completing.",
            evidence=ev,
            troubleshooting_steps=[
                f"Match the interface MTU on {ctx['host']} and neighbor {ctx['ip_a']}.",
                "Allow the adjacency to reform after aligning MTU.",
                "Verify neighbor reaches FULL state and LSDB syncs.",
            ],
        )

    def rt_tr_04(rng: random.Random, ctx: dict) -> ExampleSpec:
        hops = rng.choice([28, 30, 32])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} trace host={ctx['host']} dst={ctx['ip_b']}: "
                f"hop10={ctx['ip_a']} hop11={ctx['ip_c']} hop12={ctx['ip_a']} hop13={ctx['ip_c']} ... "
                f"ICMP TTL_EXCEEDED at hop={hops}",
                [f"hop10={ctx['ip_a']} hop11={ctx['ip_c']} hop12={ctx['ip_a']}", f"TTL_EXCEEDED at hop={hops}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} mtr->{ctx['ip_b']}: alternating hops {ctx['ip_a']} <-> {ctx['ip_c']} "
                f"repeated until hop {hops} (Time to live exceeded)",
                [f"alternating hops {ctx['ip_a']} <-> {ctx['ip_c']}", "Time to live exceeded"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} pathprobe: target={ctx['ip_b']} exhausted max_hops={hops}; "
                f"path oscillated {ctx['ip_a']}, {ctx['ip_c']}, {ctx['ip_a']}, {ctx['ip_c']}",
                [f"exhausted max_hops={hops}", f"path oscillated {ctx['ip_a']}, {ctx['ip_c']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A forwarding loop between two routers bounces packets back and forth until TTL expires.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect routing entries for {ctx['ip_b']} on both {ctx['ip_a']} and {ctx['ip_c']}.",
                "Check for conflicting static summaries or mutual redistribution.",
                "Fix the next-hop and rerun traceroute to verify a loop-free path.",
            ],
        )

    def rt_tr_05(rng: random.Random, ctx: dict) -> ExampleSpec:
        pfx = f"{ctx['subnet']}.0/24"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} bgp-ctl: "
                f"prefix={pfx} status=inaccessible next_hop={ctx['ip_a']} igp_lookup=NONE installed=false",
                [f"prefix={pfx} status=inaccessible", f"next_hop={ctx['ip_a']} igp_lookup=NONE"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} show bgp {pfx}: path via {ctx['ip_a']} flagged 'rRIB/inaccessible'; "
                f"show ip route {ctx['ip_a']} -> no match.",
                ["flagged 'rRIB/inaccessible'", f"show ip route {ctx['ip_a']} -> no match"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} rib: learned {pfx} skipped best-path; "
                f"recursive resolution for nh={ctx['ip_a']} failed (0 IGP entries)",
                ["skipped best-path", f"recursive resolution for nh={ctx['ip_a']} failed"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The learned prefix cannot be installed because its BGP next-hop is not reachable via the IGP.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify why {ctx['ip_a']} is absent from the interior routing table.",
                "Evaluate enabling next-hop-self on the edge speaker.",
                "Confirm best-path selection succeeds after next-hop resolution returns.",
            ],
        )

    def rt_tr_06(rng: random.Random, ctx: dict) -> ExampleSpec:
        flaps = rng.randint(6, 19)
        pen = rng.randint(2400, 4800)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} node={ctx['host']} bgp-damp: pfx={ctx['subnet']}.0/24 peer={ctx['ip_a']} (AS{ctx['asn']}) "
                f"withdraws={flaps}/10m penalty={pen} state=suppressed",
                [f"withdraws={flaps}/10m", f"penalty={pen} state=suppressed"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} rib-hist: {ctx['subnet']}.0/24 cycled up/down {flaps} times in 600s "
                f"from AS{ctx['asn']}; dampening flag 'h' (penalty {pen}) active.",
                [f"cycled up/down {flaps} times in 600s", f"dampening flag 'h' (penalty {pen}) active"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} bgp: route={ctx['subnet']}.0/24 history_count={flaps} "
                f"via {ctx['ip_a']} -> damp_score={pen} (>2000 suppress limit)",
                [f"history_count={flaps}", f"damp_score={pen} (>2000 suppress limit)"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Repeated route withdrawals pushed the prefix past the dampening penalty limit, suppressing it from forwarding.",
            evidence=ev,
            troubleshooting_steps=[
                f"Investigate upstream instability with AS{ctx['asn']}.",
                "Inspect dampening thresholds and reuse timers.",
                "Wait for stability before clearing the suppressed entry.",
            ],
        )

    def rt_tr_07(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} flow-check: "
                f"tx {ctx['ip_b']} via gw={ctx['ip_a']} (primary) | rx reply enters via gw={ctx['ip_c']} (standby); "
                f"TCP session times out post SYN-ACK.",
                [f"tx {ctx['ip_b']} via gw={ctx['ip_a']} (primary)", f"rx reply enters via gw={ctx['ip_c']} (standby)"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} path-audit: outbound_nh={ctx['ip_a']} iface=primary, "
                f"inbound_src_nh={ctx['ip_c']} iface=backup for target={ctx['ip_b']}; SYN sent, return dropped downstream.",
                [f"outbound_nh={ctx['ip_a']}", f"inbound_src_nh={ctx['ip_c']}"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) tcpdump-summary: egress->{ctx['ip_b']} leaves {ctx['ip_a']}, "
                f"ingress<-{ctx['ip_b']} arrives from {ctx['ip_c']}; handshake stalls after 1st ACK.",
                [f"egress->{ctx['ip_b']} leaves {ctx['ip_a']}", f"ingress<-{ctx['ip_b']} arrives from {ctx['ip_c']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Asymmetric routing sends outbound and return packets via different gateways, breaking stateful sessions.",
            evidence=ev,
            troubleshooting_steps=[
                "Compare local-pref, MED, and AS-path prepending on primary and standby links.",
                "Ensure both traffic directions select the same transit pair.",
                "Verify symmetry with bidirectional traceroutes.",
            ],
        )

    def rt_tr_08(rng: random.Random, ctx: dict) -> ExampleSpec:
        limit = rng.choice([500, 1000, 5000])
        received = limit + rng.randint(50, 400)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} bgp-guard: "
                f"peer={ctx['ip_a']} AS{ctx['asn']} rx_prefixes={received} cfg_max={limit}; fsm=Idle(PfxCt)",
                [f"rx_prefixes={received} cfg_max={limit}", "fsm=Idle(PfxCt)"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} bgpd: %BGP-3-MAXPFXEXCEED neighbor {ctx['ip_a']} (AS{ctx['asn']}) "
                f"sent {received} routes (threshold {limit}); peering torn down.",
                [f"sent {received} routes (threshold {limit})", "peering torn down"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: session {ctx['ip_a']} AS{ctx['asn']} auto-shutdown; "
                f"prefix_count={received}/{limit}",
                ["auto-shutdown", f"prefix_count={received}/{limit}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The peering session shut down because the neighbor advertised more prefixes than the configured maximum-prefix limit.",
            evidence=ev,
            troubleshooting_steps=[
                f"Confirm with AS{ctx['asn']} whether {received} prefixes are expected or an accidental leak.",
                "Verify inbound prefix-list filters before restoring the session.",
                "Raise the max-prefix threshold only if the growth is valid.",
            ],
        )

    def rt_tr_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} ({ctx['host']}): "
                f"app logs connect_timeout to {ctx['fqdn']}. fw_denies=0, dig {ctx['fqdn']}->{ctx['ip_b']} (4ms). "
                f"core_rib: 0 entries for {ctx['subnet']}.0/24; last event: nbr {ctx['ip_a']} NOTIFICATION Cease/AdminReset.",
                [f"dig {ctx['fqdn']}->{ctx['ip_b']} (4ms)", f"0 entries for {ctx['subnet']}.0/24; last event: nbr {ctx['ip_a']} NOTIFICATION Cease/AdminReset"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} triage: lookup={ctx['ip_b']} ok, security_drop=0. "
                f"After peer {ctx['ip_a']} sent Cease/AdminReset, forwarding lookup for {ctx['subnet']}.0/24 returns empty.",
                [f"lookup={ctx['ip_b']} ok", f"peer {ctx['ip_a']} sent Cease/AdminReset"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} | INFO name_res={ctx['ip_b']} | INFO acl_deny=0 | "
                f"ERR bgp_rx={ctx['ip_a']} Cease/AdminReset | ERR rib_lookup={ctx['subnet']}.0/24 missing",
                [f"bgp_rx={ctx['ip_a']} Cease/AdminReset", f"rib_lookup={ctx['subnet']}.0/24 missing"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A routing neighbor reset removed the destination subnet from the table; the app timeout is downstream.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check why neighbor {ctx['ip_a']} sent Cease/AdminReset.",
                "Verify whether maintenance or a reload bounced the peering.",
                f"Confirm {ctx['subnet']}.0/24 reappears in the RIB.",
            ],
        )

    def rt_tr_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']}: icmp_loss=100% off-net; syslog had old dhcp warn. "
                f"Checks: {ctx['iface']} link=up crc=0, ip={ctx['ip_c']} static=ok. "
                f"ip route show default -> via {ctx['ip_a']} (ARP FAILED); expected gw={ctx['ip_b']}.",
                [f"ip route show default -> via {ctx['ip_a']} (ARP FAILED)", f"{ctx['iface']} link=up crc=0"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} netmon: link={ctx['iface']} up/0-err, addr={ctx['ip_c']} valid. "
                f"Default entry 0.0.0.0/0 now resolves via {ctx['ip_a']} (unresponsive) rather than {ctx['ip_b']}.",
                [f"0.0.0.0/0 now resolves via {ctx['ip_a']} (unresponsive)", f"link={ctx['iface']} up/0-err"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) | INFO {ctx['iface']}=up crc=0 | WARN old_dhcp_msg | "
                f"ERR route 0.0.0.0/0 nh={ctx['ip_a']} reachable=false (prev={ctx['ip_b']})",
                [f"route 0.0.0.0/0 nh={ctx['ip_a']} reachable=false", "crc=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The default route points to an unreachable next-hop instead of the active gateway.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check what changed the default next-hop from {ctx['ip_b']} to {ctx['ip_a']}.",
                "Restore the correct default gateway route.",
                "Verify outbound reachability recovers.",
            ],
        )

    # =====================================================================
    # 3. FIREWALL OR ACL (10 train templates: 8 standard + 2 ambiguous)
    # =====================================================================
    def fw_tr_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([443, 5432, 6379, 8443, 9200])
        rule = rng.randint(100, 990)
        sport = rng.randint(35000, 61000)
        # Fixed: explicit rule OR default-implicit (never mix both!)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} pktfilter: action=DROP dir=OUT proto=TCP "
                f"src={ctx['ip_a']}:{sport} dst={ctx['ip_b']}:{port} policy_id=egress-deny-{rule}",
                ["action=DROP dir=OUT proto=TCP", f"policy_id=egress-deny-{rule}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} fw-log: TCP {ctx['ip_a']}:{sport} -> {ctx['ip_b']}:{port} "
                f"verdict=DROP match=default-implicit-egress",
                ["verdict=DROP", "match=default-implicit-egress"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} egress_enforce: dropped SYN {ctx['ip_a']}->{ctx['ip_b']}:{port} "
                f"(rule=egress-deny-{rule}, pkts=42)",
                [f"dropped SYN {ctx['ip_a']}->{ctx['ip_b']}:{port}", f"rule=egress-deny-{rule}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An outbound packet-filter rule (explicit or default implicit deny) is dropping TCP connections to the target port.",
            evidence=ev,
            troubleshooting_steps=[
                f"Review egress rule matching port {port} on {ctx['host']}.",
                "Add a scoped allow rule only if the connection is approved.",
                "Confirm the TCP handshake succeeds afterward.",
            ],
        )

    def fw_tr_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([22, 3306, 8080, 9090])
        hits = rng.randint(90, 620)
        log, ev = _pick_variant(rng, [
            (
                f"[{ctx['ts']}] edge-gw={ctx['host']} acl=ingress-prod seq=40: "
                f"denied tcp {ctx['subnet']}.0/24 -> {ctx['ip_b']} eq {port} (hitcount={hits} in 60s)",
                [f"denied tcp {ctx['subnet']}.0/24 -> {ctx['ip_b']} eq {port}", f"hitcount={hits} in 60s"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} %ACL-4-DENY: list ingress-prod entry 40 tcp "
                f"{ctx['subnet']}.0/24 {ctx['ip_b']}:{port} ({hits} packets)",
                ["list ingress-prod entry 40", f"{hits} packets"],
            ),
            (
                f"{ctx['ts']} gw={ctx['host']} dir=IN acl=ingress-prod line=40 action=DENY "
                f"proto=tcp src_net={ctx['subnet']}.0/24 dst={ctx['ip_b']} dport={port} count={hits}",
                ["line=40 action=DENY", f"dport={port} count={hits}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An ingress access-control entry blocks incoming traffic from the source subnet to the destination port.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect ACL ingress-prod entry 40 on {ctx['host']}.",
                "Check rule ordering so a broader permit is not shadowed.",
                f"Permit {ctx['subnet']}.0/24 to TCP/{port} if authorized.",
            ],
        )

    def fw_tr_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        cap = rng.choice([4096, 8192, 16384])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} nat-engine: "
                f"snat_ports_used={cap}/{cap} pool={ctx['subnet']}.0/24 new_flow_drops=87",
                [f"snat_ports_used={cap}/{cap}", "new_flow_drops=87"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} xlate: outbound translation table full ({cap} of {cap} slots) "
                f"for inside {ctx['subnet']}.0/24; SYNs discarded.",
                [f"full ({cap} of {cap} slots)", "SYNs discarded"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} gw-nat: alloc_fail=true used={cap} max={cap} "
                f"src_block={ctx['subnet']}.0/24 drop_cnt=+54",
                [f"alloc_fail=true used={cap} max={cap}", "drop_cnt=+54"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The outbound SNAT port pool is completely full, dropping new outbound connections.",
            evidence=ev,
            troubleshooting_steps=[
                "Find top talkers creating excessive short-lived connections.",
                "Expand the SNAT address pool or lower stale translation timeouts.",
                "Verify new flows allocate translations without drops.",
            ],
        )

    def fw_tr_04(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} conntrack: "
                f"verdict=DROP src={ctx['ip_a']} dst={ctx['ip_b']} proto=TCP flags=ACK state=INVALID ct_entry=none",
                ["flags=ACK state=INVALID", "ct_entry=none"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} stateful-chk: tcp {ctx['ip_a']}->{ctx['ip_b']} ACK dropped "
                f"(session_table_lookup=MISS, state=INVALID)",
                ["ACK dropped", "session_table_lookup=MISS"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} insp: pkt_drop tcp_flags=ACK ct_state=INVALID "
                f"table_hit=0 {ctx['ip_a']}->{ctx['ip_b']}",
                ["ct_state=INVALID", "table_hit=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The stateful inspection table dropped an ACK packet because no matching active session entry existed.",
            evidence=ev,
            troubleshooting_steps=[
                "Check whether an idle timeout expired the long-lived TCP session.",
                "Verify traffic isn't failing over to a separate inspection node mid-flow.",
                "Tune TCP keepalives or session idle timers where needed.",
            ],
        )

    def fw_tr_05(rng: random.Random, ctx: dict) -> ExampleSpec:
        sg = f"sg-{rng.randint(10000,99999)}"
        port = rng.choice([5432, 1433, 27017, 5672])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} audit host={ctx['host']}: {sg} diff='- ingress tcp/{port} from {ctx['ip_a']}/32'; "
                f"subsequent probes on :{port} -> timeout.",
                [f"diff='- ingress tcp/{port} from {ctx['ip_a']}/32'", f"probes on :{port} -> timeout"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} policy-sync: updated {sg} rev+1 (deleted rule tcp/{port} {ctx['ip_a']}/32); "
                f"dropped_syns jumped 0->63/m.",
                [f"deleted rule tcp/{port} {ctx['ip_a']}/32", "dropped_syns jumped 0->63/m"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} sg-ctl: {sg} ingress_allow tcp/{port} removed during reconcile; "
                f"healthcheck {ctx['ip_a']} -> FAIL",
                [f"{sg} ingress_allow tcp/{port} removed", f"healthcheck {ctx['ip_a']} -> FAIL"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A policy reconciliation removed the required inbound port rule from the security group.",
            evidence=ev,
            troubleshooting_steps=[
                f"Diff declared policy-as-code against live rules on {sg}.",
                f"Restore TCP/{port} from {ctx['ip_a']}/32 in source control first.",
                "Verify probe checks return green after sync.",
            ],
        )

    def fw_tr_06(rng: random.Random, ctx: dict) -> ExampleSpec:
        zone_a = rng.choice(["dmz", "app-tier", "corp-user"])
        zone_b = rng.choice(["db-zone", "mgmt-zone", "partner-ext"])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} zone-policy: action=REJECT src_zone={zone_a} ({ctx['ip_a']}) "
                f"dst_zone={zone_b} ({ctx['ip_b']}) matched_rule=none",
                [f"action=REJECT src_zone={zone_a}", "matched_rule=none"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} sec-zone: {zone_a}->{zone_b} session dropped; "
                f"pair_policy_count=0 ({ctx['ip_a']} to {ctx['ip_b']})",
                [f"{zone_a}->{zone_b} session dropped", "pair_policy_count=0"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} zfw: verdict=deny pair={zone_a}:{zone_b} "
                f"reason=no_rule src={ctx['ip_a']} dst={ctx['ip_b']}",
                [f"verdict=deny pair={zone_a}:{zone_b}", "reason=no_rule"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="No inter-zone policy rule authorizes traffic between the source and destination security zones.",
            evidence=ev,
            troubleshooting_steps=[
                f"Confirm whether {zone_a} is permitted to reach {zone_b}.",
                "Add a least-privilege inter-zone rule specifying exact hosts and ports.",
                "Retest connectivity after applying the policy.",
            ],
        )

    def fw_tr_07(rng: random.Random, ctx: dict) -> ExampleSpec:
        cnt = rng.randint(45, 310)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} kernel host={ctx['host']}: IPv4 martian/reverse_path drop on {ctx['iface']} "
                f"src={ctx['ip_a']} dst={ctx['ip_b']}:443 (rp_filter=1, IPReversePathFilter=+{cnt})",
                ["rp_filter=1", f"IPReversePathFilter=+{cnt}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} sysctl-net: net.ipv4.conf.{ctx['iface']}.rp_filter=1; "
                f"TCP SYN from {ctx['ip_a']} dropped (egress route points elsewhere; cnt={cnt}).",
                [f"rp_filter=1", f"TCP SYN from {ctx['ip_a']} dropped"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} flow: in={ctx['iface']} src={ctx['ip_a']} dst={ctx['ip_b']} "
                f"action=drop filter=strict_rpf counter=+{cnt}",
                ["action=drop filter=strict_rpf", f"counter=+{cnt}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Strict kernel reverse-path filtering (rp_filter=1) dropped ingress packets whose source route points out a different interface.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check why traffic from {ctx['ip_a']} arrived on {ctx['iface']} rather than the expected interface.",
                "Fix return routing if asymmetric, or evaluate loose mode (rp_filter=2) if multi-homed intentionally.",
                "Verify the reverse-path drop counter stops climbing.",
            ],
        )

    def fw_tr_08(rng: random.Random, ctx: dict) -> ExampleSpec:
        rate = rng.choice([250, 500, 1000])
        actual = rate + rng.randint(120, 480)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} edge-policer: src={ctx['ip_a']} rate_pps={actual} cap_pps={rate} "
                f"dropped_pkts={actual - rate}/s",
                [f"rate_pps={actual} cap_pps={rate}", f"dropped_pkts={actual - rate}/s"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} rl-filter: {ctx['ip_a']} sent {actual} pps (limit={rate} pps); "
                f"excess silently discarded.",
                [f"sent {actual} pps (limit={rate} pps)", "excess silently discarded"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} copp/policer: bucket_empty src={ctx['ip_a']} "
                f"measured={actual}pps threshold={rate}pps action=drop",
                [f"measured={actual}pps threshold={rate}pps", "action=drop"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An edge packet-rate policer is dropping burst traffic that exceeds its configured PPS cap.",
            evidence=ev,
            troubleshooting_steps=[
                f"Verify whether {ctx['ip_a']} is sending legitimate burst load or runaway retries.",
                f"Adjust or exempt the {rate} pps cap if the traffic is approved.",
                "Monitor drop counters afterward.",
            ],
        )

    def fw_tr_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        port = rng.choice([443, 8443, 5432])
        hits = rng.randint(90, 420)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} host={ctx['host']}: caller suspects name lookup broke {ctx['fqdn']}. "
                f"Checks: lookup->{ctx['ip_b']} (3ms), route nh={ctx['ip_c']} active. "
                f"egress_gw: action=DENY proto=TCP dst={ctx['ip_b']}:{port} policy=block-unapproved-port hits=+{hits}.",
                [f"lookup->{ctx['ip_b']} (3ms)", f"action=DENY proto=TCP dst={ctx['ip_b']}:{port}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} triage: {ctx['fqdn']} resolves cleanly ({ctx['ip_b']}); "
                f"gateway rule block-unapproved-port logged {hits} TCP/{port} drops from {ctx['ip_a']}.",
                [f"resolves cleanly ({ctx['ip_b']})", f"block-unapproved-port logged {hits} TCP/{port} drops"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} | INFO dig={ctx['ip_b']} 3ms | INFO nh={ctx['ip_c']} ok | "
                f"ERR fw_rule=block-unapproved-port action=DENY dst={ctx['ip_b']}:{port} (+{hits})",
                [f"fw_rule=block-unapproved-port action=DENY dst={ctx['ip_b']}:{port}", "dig=" + ctx['ip_b']],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An egress policy rule is denying the destination TCP port while name resolution and routing both work.",
            evidence=ev,
            troubleshooting_steps=[
                f"Review policy block-unapproved-port for TCP/{port}.",
                "Add a scoped allow exception if approved.",
                "Retest connectivity without changing working DNS records.",
            ],
        )

    def fw_tr_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        hits = rng.randint(180, 620)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} site={ctx['site']} host={ctx['host']}: probe timeouts to {ctx['ip_b']}; "
                f"alert tagged 'bgp/link'. Live: peer=Established (42d), {ctx['iface']} drops=0. "
                f"nftables: 'drop tcp dport 9100' counter=+{hits} src={ctx['ip_a']}.",
                ["peer=Established (42d)", f"'drop tcp dport 9100' counter=+{hits}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} scrape-fail: nic={ctx['iface']} rx_drop=0, router_peer=Established. "
                f"Host packet table rule 'drop tcp dport 9100' matched +{hits} pkts from {ctx['ip_a']}.",
                ["nic=" + ctx['iface'] + " rx_drop=0", f"rule 'drop tcp dport 9100' matched +{hits} pkts"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} | INFO bgp=Established | INFO {ctx['iface']}_err=0 | "
                f"ERR nft rule='drop tcp dport 9100' pkts=+{hits} from={ctx['ip_a']}",
                ["nft rule='drop tcp dport 9100'", "bgp=Established"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A host nftables rule is dropping incoming probes on TCP/9100 while peering and link counters stay healthy.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect local nftables rules on {ctx['host']} blocking TCP/9100.",
                f"Permit monitoring scrapes from {ctx['ip_a']}.",
                "Verify the drop counter stops increasing.",
            ],
        )

    # =====================================================================
    # 4. LINK OR INTERFACE (10 train templates: 8 standard + 2 ambiguous)
    # =====================================================================
    def lk_tr_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        crc = rng.randint(450, 9200)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} switchd[{ctx['pid']}]: "
                f"if={ctx['iface']} in_crc_err=+{crc} in_fcs_err=+{crc} window=5m tcp_retrans_pct=14%",
                [f"if={ctx['iface']} in_crc_err=+{crc}", "tcp_retrans_pct=14%"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} show int {ctx['iface']}: input errors={crc}, CRC={crc}, "
                f"frame=0; connected host {ctx['ip_a']} reports burst retransmits.",
                [f"input errors={crc}, CRC={crc}", "burst retransmits"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} port={ctx['iface']}: rx_fcs_errors climbed by {crc} in 300s "
                f"(peer={ctx['ip_a']}).",
                [f"rx_fcs_errors climbed by {crc} in 300s"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Damaged cabling, a dirty connector, or a failing transceiver is corrupting frames at Layer 1.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect, clean, or reseat cabling and optics on {ctx['iface']}.",
                "Swap the patch cable to isolate the bad component.",
                "Clear counters and confirm CRC/FCS errors stop incrementing.",
            ],
        )

    def lk_tr_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        rx = round(rng.uniform(-31.5, -24.2), 1)
        log, ev = _pick_variant(rng, [
            (
                f"[{ctx['ts']}] {ctx['host']} optics-mon: {ctx['iface']} rx_power={rx}dBm (low_alarm=-18.0dBm); "
                f"carrier_drops=5/10m",
                [f"rx_power={rx}dBm (low_alarm=-18.0dBm)", "carrier_drops=5/10m"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} transceiver {ctx['iface']}: RX {rx} dBm below floor -18.0 dBm; "
                f"line protocol toggled down twice.",
                [f"RX {rx} dBm below floor -18.0 dBm", "line protocol toggled down twice"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} dom: port={ctx['iface']} rx_opt={rx}dBm warn=-15.0dBm crit=-18.0dBm "
                f"link_los=true",
                [f"rx_opt={rx}dBm", "link_los=true"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Severely low optical receive power is causing physical loss-of-signal and carrier drops.",
            evidence=ev,
            troubleshooting_steps=[
                f"Clean both ends of the fiber patch feeding {ctx['iface']}.",
                "Check TX power on the far-end optic.",
                "Replace the weak optic or fiber lead.",
            ],
        )

    def lk_tr_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Technically accurate: auto-negotiating side falls back to half-duplex; peer forced full-duplex
        coll = rng.randint(180, 1400)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} kernel: {ctx['iface']} link=100Mb/s half-duplex (auto=on) "
                f"peer_cfg=full-duplex (auto=off); late_collisions=+{coll}",
                ["100Mb/s half-duplex (auto=on)", f"late_collisions=+{coll}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} ethtool {ctx['iface']}: Speed=100Mb/s Duplex=Half; "
                f"switch side set static Full; tx_aborted/late_coll={coll}.",
                ["Duplex=Half", f"tx_aborted/late_coll={coll}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} nic={ctx['iface']}: negotiated=100/half remote_static=100/full "
                f"late_coll_delta={coll}",
                ["negotiated=100/half remote_static=100/full", f"late_coll_delta={coll}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A duplex mismatch (auto-negotiated half-duplex vs forced full-duplex) is causing late collisions.",
            evidence=ev,
            troubleshooting_steps=[
                f"Set both {ctx['iface']} and the switch port to auto-negotiation (or matching full-duplex).",
                "Clear counters and verify late collisions stop.",
                "Retest link throughput.",
            ],
        )

    def lk_tr_04(rng: random.Random, ctx: dict) -> ExampleSpec:
        flaps = rng.randint(8, 25)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} link-state: {ctx['iface']} transitions_up_down={flaps}/120s "
                f"-> state=err-disabled (code=link-flap)",
                [f"transitions_up_down={flaps}/120s", "state=err-disabled (code=link-flap)"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} %PM-4-ERR_DISABLE: link-flap error detected on {ctx['iface']}, "
                f"putting port in err-disable ({flaps} flaps in 2m).",
                ["link-flap error detected", f"{flaps} flaps in 2m"],
            ),
            (
                f"{ctx['ts']} switch={ctx['host']} port={ctx['iface']}: carrier_churn={flaps} in 120s; "
                f"oper=err-disabled",
                [f"carrier_churn={flaps} in 120s", "oper=err-disabled"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Repeated physical link flaps triggered err-disable protection on the switch port.",
            evidence=ev,
            troubleshooting_steps=[
                f"Inspect cabling, power, and connected NIC on {ctx['iface']}.",
                "Fix the physical instability before re-enabling the port.",
                "Monitor carrier stability after recovery.",
            ],
        )

    def lk_tr_05(rng: random.Random, ctx: dict) -> ExampleSpec:
        vlan_a = ctx["vlan"]
        vlan_b = vlan_a + rng.randint(1, 5)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} bridge-ctl: 802.1Q trunk={ctx['iface']} "
                f"local_native_vlan={vlan_a} nbr_native_vlan={vlan_b} untagged_drop_cnt=312",
                [f"local_native_vlan={vlan_a} nbr_native_vlan={vlan_b}", "untagged_drop_cnt=312"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} %CDP-4-NATIVE_VLAN_MISMATCH: port {ctx['iface']} "
                f"(VLAN {vlan_a}) vs neighbor port (VLAN {vlan_b}).",
                [f"port {ctx['iface']} (VLAN {vlan_a}) vs neighbor port (VLAN {vlan_b})"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} trunk={ctx['iface']}: pvid_local={vlan_a} pvid_peer={vlan_b}; "
                f"native frames landing on wrong broadcast domain.",
                [f"pvid_local={vlan_a} pvid_peer={vlan_b}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Mismatched native VLAN IDs across the 802.1Q trunk are misdirecting untagged Layer 2 frames.",
            evidence=ev,
            troubleshooting_steps=[
                f"Align the native VLAN ID on both ends of {ctx['iface']}.",
                "Verify allowed VLAN lists match across the trunk.",
                "Confirm mismatch alerts stop afterward.",
            ],
        )

    def lk_tr_06(rng: random.Random, ctx: dict) -> ExampleSpec:
        drops = rng.randint(1200, 9500)
        qpct = rng.randint(94, 100)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} ethtool-S: {ctx['iface']} rx_missed_errors=+{drops} "
                f"rx_ring_fill={qpct}%",
                [f"rx_missed_errors=+{drops}", f"rx_ring_fill={qpct}%"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} nic-mon: {ctx['iface']} dropped {drops} incoming frames "
                f"(ring_queue={qpct}% full during burst).",
                [f"dropped {drops} incoming frames", f"ring_queue={qpct}% full"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} stats={ctx['iface']}: rx_fifo_errors=+{drops} "
                f"rx_over_errors=+{drops // 3} depth={qpct}%",
                [f"rx_fifo_errors=+{drops}", f"depth={qpct}%"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The NIC receive ring buffer is overflowing during traffic bursts, dropping incoming frames.",
            evidence=ev,
            troubleshooting_steps=[
                f"Increase RX ring size on {ctx['iface']} if supported by the driver.",
                "Check IRQ affinity and RSS queue distribution.",
                "Watch missed-error counters during peak load.",
            ],
        )

    def lk_tr_07(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Technically accurate: 1500B MTU = 1472B ICMPv4 payload max (1500 - 20 - 8)
        bad_payload = rng.choice([1480, 1500, 4000, 8972])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} ping-df {ctx['iface']}: payload=1472B OK | "
                f"payload={bad_payload}B DF=1 -> 100% loss; host_mtu=9000 switch_mtu=1500",
                [f"payload={bad_payload}B DF=1 -> 100% loss", "host_mtu=9000 switch_mtu=1500"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} diag={ctx['iface']}: small ICMP passes (<=1472B data), "
                f"DF-set {bad_payload}B silently dropped; endpoint=9000B transit=1500B.",
                [f"DF-set {bad_payload}B silently dropped", "endpoint=9000B transit=1500B"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} mtu-chk {ctx['iface']}: tx_mtu=9000 peer_cap=1500; "
                f"df_probe_{bad_payload}B=timeout df_probe_1472B=ok",
                ["tx_mtu=9000 peer_cap=1500", f"df_probe_{bad_payload}B=timeout"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An interface MTU mismatch drops large unfragmentable frames while letting smaller packets pass.",
            evidence=ev,
            troubleshooting_steps=[
                f"Align MTU across the full Layer 2 path through {ctx['iface']}.",
                "Verify DF-set pings at the target payload size succeed.",
                "Standardize jumbo vs 1500B policy across connected ports.",
            ],
        )

    def lk_tr_08(rng: random.Random, ctx: dict) -> ExampleSpec:
        tcn = rng.randint(28, 74)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} stp-daemon: {ctx['iface']} rx_tcn={tcn}/5m; "
                f"cam_table_flushes={tcn} aging_time=15s",
                [f"rx_tcn={tcn}/5m", f"cam_table_flushes={tcn}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} %SPANTREE-7: TCN received on {ctx['iface']} ({tcn} events); "
                f"MAC table flushed repeatedly.",
                [f"TCN received on {ctx['iface']} ({tcn} events)", "MAC table flushed repeatedly"],
            ),
            (
                f"{ctx['ts']} switch={ctx['host']} port={ctx['iface']}: stp_topo_changes=+{tcn} "
                f"mac_flush_cnt=+{tcn}",
                [f"stp_topo_changes=+{tcn}", f"mac_flush_cnt=+{tcn}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Frequent spanning-tree topology change notifications are flushing switch MAC tables repeatedly.",
            evidence=ev,
            troubleshooting_steps=[
                f"Locate which downstream port behind {ctx['iface']} is cycling link state.",
                "Enable edge-port/PortFast on host-facing access ports.",
                "Verify TCN counters settle afterward.",
            ],
        )

    def lk_tr_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        loss = rng.randint(18, 42)
        crc = rng.randint(600, 3200)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} app=collector: intermittent lookup/gateway timeouts (loss={loss}%). "
                f"Check: ns={ctx['ip_a']} ok for siblings, acl_drop=0. "
                f"Switch port {ctx['iface']}: crc=+{crc}, carrier_drops=4 in 3m.",
                [f"ns={ctx['ip_a']} ok for siblings", f"port {ctx['iface']}: crc=+{crc}, carrier_drops=4"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} | WARN loss={loss}% | INFO resolver_ok=true fw_allow=true | "
                f"ERR sw_port={ctx['iface']} symbol_crc=+{crc} link_drops=4",
                [f"sw_port={ctx['iface']} symbol_crc=+{crc}", "resolver_ok=true"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) triage: DNS healthy from adjacent node; ACL permits all flows. "
                f"Upstream switch interface {ctx['iface']} tallied {crc} CRC errors and 4 carrier drops.",
                ["ACL permits all flows", f"{crc} CRC errors and 4 carrier drops"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Physical layer errors and carrier drops on the host's switch port are causing the apparent timeouts and packet loss.",
            evidence=ev,
            troubleshooting_steps=[
                f"Replace the patch cable and inspect port hardware on {ctx['iface']}.",
                "Clear counters after replacement and monitor errors.",
                "Confirm lookup and gateway timeouts stop once loss returns to 0%.",
            ],
        )

    def lk_tr_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} site={ctx['site']}: caller suspected lease loss for {ctx['fqdn']}. "
                f"Checks: lease=BOUND, arp_dup=0 ({ctx['ip_c']}). "
                f"ethtool {ctx['iface']}: 'Link detected: no', sfp_led=amber.",
                ["arp_dup=0", f"ethtool {ctx['iface']}: 'Link detected: no'"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} | INFO lease_active=true | INFO dup_arp=0 | "
                f"ERR {ctx['iface']} Link detected: no (amber fault LED)",
                ["dup_arp=0", f"{ctx['iface']} Link detected: no"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) diag: IP {ctx['ip_c']} holds active lease, zero duplicate ARP replies; "
                f"NIC {ctx['iface']} reports Link detected: no.",
                ["zero duplicate ARP replies", f"NIC {ctx['iface']} reports Link detected: no"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The physical interface has no link (transceiver/cable fault) while addressing state is clean.",
            evidence=ev,
            troubleshooting_steps=[
                f"Reseat or replace the transceiver and cable on {ctx['iface']}.",
                "Verify 'Link detected: yes' before testing traffic.",
                "Check speed and error counters once up.",
            ],
        )

    # =====================================================================
    # 5. DHCP OR IP CONFLICT (10 train templates: 8 standard + 2 ambiguous)
    # =====================================================================
    def dh_tr_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        total = rng.choice([200, 250, 500])
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} dhcpd[{ctx['pid']}]: "
                f"DHCPDISCOVER from {ctx['mac_a']} via {ctx['ip_a']}: "
                f"network {ctx['subnet']}.0/24: no free leases (0/{total})",
                [f"network {ctx['subnet']}.0/24: no free leases (0/{total})"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} pool-mon: scope={ctx['subnet']}.0/24 active={total}/{total} "
                f"free=0 pending_discovers=11",
                [f"active={total}/{total} free=0", "pending_discovers=11"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} addr-svc: client={ctx['mac_a']} DISCOVER dropped; "
                f"pool {ctx['subnet']}.0/24 exhausted ({total} leased)",
                [f"pool {ctx['subnet']}.0/24 exhausted", "DISCOVER dropped"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The DHCP pool for the subnet is completely exhausted, leaving no free addresses for new clients.",
            evidence=ev,
            troubleshooting_steps=[
                "Audit active leases for stale or abandoned entries.",
                "Shorten lease timers or expand the subnet scope.",
                "Confirm new clients receive offers afterward.",
            ],
        )

    def dh_tr_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"[{ctx['ts']}] host={ctx['host']} arp-watch: ip={ctx['ip_a']} "
                f"reply_mac_1={ctx['mac_a']} reply_mac_2={ctx['mac_b']} flaps=9/60s",
                [f"reply_mac_1={ctx['mac_a']} reply_mac_2={ctx['mac_b']}", "flaps=9/60s"],
            ),
            (
                f"{ctx['ts']} {ctx['host']} kernel: IPv4 {ctx['ip_a']} ARP answers alternate between "
                f"{ctx['mac_a']} and {ctx['mac_b']} on {ctx['iface']}.",
                [f"ARP answers alternate between {ctx['mac_a']} and {ctx['mac_b']}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} l2-mon: who-has {ctx['ip_a']} yielded 2 replies: "
                f"is-at {ctx['mac_a']} and is-at {ctx['mac_b']}",
                [f"is-at {ctx['mac_a']} and is-at {ctx['mac_b']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Two devices on the same LAN segment are answering ARP for the identical IPv4 address (IP conflict).",
            evidence=ev,
            troubleshooting_steps=[
                f"Locate switch ports for {ctx['mac_a']} and {ctx['mac_b']}.",
                "Fix any static IP colliding with the dynamic range.",
                "Clear ARP caches and verify single MAC ownership.",
            ],
        )

    def dh_tr_03(rng: random.Random, ctx: dict) -> ExampleSpec:
        apipa = f"169.254.{rng.randint(1,254)}.{rng.randint(1,254)}"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} dhcp-client[{ctx['pid']}]: "
                f"DHCPREQUEST({ctx['ip_a']}) -> DHCPNAK from {ctx['ip_b']}; bound={apipa}/16",
                [f"DHCPREQUEST({ctx['ip_a']}) -> DHCPNAK", f"bound={apipa}/16"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} netclient: renewal for {ctx['ip_a']} answered with NAK by {ctx['ip_b']}; "
                f"nic fell back to {apipa}.",
                [f"answered with NAK by {ctx['ip_b']}", f"fell back to {apipa}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: {ctx['ip_b']} sent DHCPNAK on REQUEST {ctx['ip_a']}; "
                f"active_ip={apipa} (link-local)",
                ["sent DHCPNAK", f"active_ip={apipa} (link-local)"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The DHCP server rejected the client's lease renewal with NAK, leaving the host on a link-local 169.254.x.x address.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check why {ctx['ip_b']} rejected {ctx['ip_a']} (moved VLAN or scope change).",
                "Release and renew the client lease cleanly.",
                "Verify a routable subnet IP replaces the 169.254 address.",
            ],
        )

    def dh_tr_04(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} lan-sensor: DHCPOFFER src={ctx['ip_a']} mac={ctx['mac_a']} "
                f"opt3_gw={ctx['ip_b']}; expected_server={ctx['ip_c']}",
                [f"DHCPOFFER src={ctx['ip_a']} mac={ctx['mac_a']}", f"expected_server={ctx['ip_c']}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} snooping: OFFER from non-listed srv={ctx['ip_a']} ({ctx['mac_a']}) "
                f"offering gw={ctx['ip_b']} (auth_srv={ctx['ip_c']}).",
                [f"OFFER from non-listed srv={ctx['ip_a']}", f"auth_srv={ctx['ip_c']}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: two servers answered DISCOVER: {ctx['ip_c']} (allowlist) and "
                f"{ctx['ip_a']} ({ctx['mac_a']}, not in inventory).",
                [f"{ctx['ip_a']} ({ctx['mac_a']}, not in inventory)", "two servers answered DISCOVER"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An unauthorized (rogue) DHCP server is answering client discoveries with unapproved gateway settings.",
            evidence=ev,
            troubleshooting_steps=[
                f"Trace MAC {ctx['mac_a']} to its switch port and isolate it.",
                "Enable DHCP snooping trusting only authorized uplink ports.",
                "Renew affected client leases from the authorized server.",
            ],
        )

    def dh_tr_05(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Technically accurate: broadcast never leaves VLAN SVI when helper missing
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} svi-vlan{ctx['vlan']}: rx_bootp_bcast=14 relay_helpers=[] "
                f"unicast_tx=0; central_srv={ctx['ip_b']} rx_from_vlan{ctx['vlan']}=0",
                ["rx_bootp_bcast=14 relay_helpers=[]", "unicast_tx=0"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} relay-mon: VLAN {ctx['vlan']} clients broadcast DISCOVER x14; "
                f"SVI helper config empty, server {ctx['ip_b']} logs 0 forwarded requests.",
                ["SVI helper config empty", "logs 0 forwarded requests"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: vlan={ctx['vlan']} dhcp_discover_in=14 ip_helper=unset "
                f"forwarded_out=0",
                ["ip_helper=unset", "forwarded_out=0"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="Missing IP-helper/relay configuration on the VLAN SVI prevents broadcast DISCOVER packets from reaching the central DHCP server.",
            evidence=ev,
            troubleshooting_steps=[
                f"Add the relay/ip-helper target ({ctx['ip_b']}) on the VLAN {ctx['vlan']} gateway SVI.",
                "Confirm UDP 67/68 unicast is allowed between relay and server.",
                "Verify client leases complete afterward.",
            ],
        )

    def dh_tr_06(rng: random.Random, ctx: dict) -> ExampleSpec:
        # Technically accurate concrete IPs: .20/25 treats .200 as off-link via gateway!
        low_ip = f"{ctx['subnet']}.{rng.randint(15, 40)}"
        high_ip = f"{ctx['subnet']}.{rng.randint(180, 220)}"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']} netcfg: addr={low_ip}/25 (siblings={ctx['subnet']}.0/24); "
                f"`ip route get {high_ip}` selects default gw instead of on-link.",
                [f"addr={low_ip}/25 (siblings={ctx['subnet']}.0/24)", f"selects default gw instead of on-link"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} ifcfg: {ctx['iface']} inet {low_ip} mask 255.255.255.128; "
                f"peer {high_ip} (mask 255.255.255.0) sees asymmetric ARP failure.",
                ["mask 255.255.255.128", "peer " + high_ip + " (mask 255.255.255.0)"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: subnet_cfg={low_ip}/25 vlan_prefix={ctx['subnet']}.0/24; "
                f"traffic to {high_ip} exits via router rather than L2 switch.",
                [f"subnet_cfg={low_ip}/25 vlan_prefix={ctx['subnet']}.0/24", "exits via router rather than L2 switch"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An incorrect subnet mask (/25 instead of /24) makes upper-half peers appear remote instead of on-link.",
            evidence=ev,
            troubleshooting_steps=[
                f"Correct the prefix length on {ctx['host']} from /25 to /24.",
                "Audit provisioning templates for static-mask typos.",
                f"Verify `ip route get {high_ip}` shows direct on-link delivery.",
            ],
        )

    def dh_tr_07(rng: random.Random, ctx: dict) -> ExampleSpec:
        ll = f"fe80::{rng.randint(10,99)}ff:fe{rng.randint(10,99)}:12"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} kernel: IPv6: {ctx['iface']}: {ll} "
                f"state=tentative/dadfailed (NS echoed by neighbor MAC {ctx['mac_b']})",
                ["state=tentative/dadfailed", f"NS echoed by neighbor MAC {ctx['mac_b']}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} ndp: addr={ll} on {ctx['iface']} flagged dadfailed "
                f"after neighbor advertisement received from {ctx['mac_b']}.",
                ["flagged dadfailed", f"neighbor advertisement received from {ctx['mac_b']}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']}: {ctx['iface']} {ll} flags=0x80(dadfailed); "
                f"peer_mac={ctx['mac_b']}",
                ["flags=0x80(dadfailed)", f"peer_mac={ctx['mac_b']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="IPv6 Duplicate Address Detection failed because another node on the link already uses the same address.",
            evidence=ev,
            troubleshooting_steps=[
                f"Check for cloned VMs or containers sharing MAC/interface IDs with {ctx['mac_b']}.",
                "Assign unique MACs or enable randomized interface identifiers.",
                "Confirm the address leaves tentative/dadfailed state.",
            ],
        )

    def dh_tr_08(rng: random.Random, ctx: dict) -> ExampleSpec:
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} {ctx['host']} dhcpd[{ctx['pid']}]: "
                f"host-decl {ctx['mac_a']} -> {ctx['ip_a']} skipped; active_lease={ctx['ip_a']} held_by={ctx['mac_b']}",
                [f"host-decl {ctx['mac_a']} -> {ctx['ip_a']} skipped", f"held_by={ctx['mac_b']}"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} leases: static reservation ({ctx['mac_a']}={ctx['ip_a']}) "
                f"overlaps dynamic range; {ctx['ip_a']} currently assigned to {ctx['mac_b']}.",
                ["overlaps dynamic range", f"currently assigned to {ctx['mac_b']}"],
            ),
            (
                f"{ctx['ts']} node={ctx['host']} addr-mgr: reserved_ip={ctx['ip_a']} ({ctx['mac_a']}) "
                f"in_use=dynamic({ctx['mac_b']})",
                [f"reserved_ip={ctx['ip_a']} ({ctx['mac_a']})", f"in_use=dynamic({ctx['mac_b']})"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="A static DHCP reservation overlaps the active dynamic lease pool, so another device holds that IP.",
            evidence=ev,
            troubleshooting_steps=[
                f"Exclude {ctx['ip_a']} from the dynamic lease pool.",
                f"Release the active lease held by {ctx['mac_b']}.",
                "Renew both clients so each gets its proper address.",
            ],
        )

    def dh_tr_amb_01(rng: random.Random, ctx: dict) -> ExampleSpec:
        apipa = f"169.254.{rng.randint(10,99)}.{rng.randint(10,250)}"
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} ticket={ctx['ticket']} host={ctx['host']}: user sees web/lookup failures post desk move. "
                f"Checks: {ctx['iface']} up/up crc=0, acl_permit=true. "
                f"Client addr={apipa}/16 after 4 unanswered DISCOVER broadcasts.",
                [f"{ctx['iface']} up/up crc=0", "4 unanswered DISCOVER broadcasts"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} | INFO link=up crc=0 fw=permit | "
                f"ERR ip={apipa} discover_tx=4 offer_rx=0",
                [f"ip={apipa}", "discover_tx=4 offer_rx=0"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) triage: ACL allows subnet and port {ctx['iface']} shows 0 errors; "
                f"NIC holds link-local {apipa} with zero DHCPOFFER replies.",
                ["0 errors", f"link-local {apipa} with zero DHCPOFFER replies"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="The client never received a valid IP lease and fell back to link-local 169.254.x.x.",
            evidence=ev,
            troubleshooting_steps=[
                "Check DHCP server availability and scope capacity on the port's VLAN.",
                "Verify relay/ip-helper and snooping trust state.",
                "Renew the lease and confirm a valid subnet IP replaces 169.254.x.x.",
            ],
        )

    def dh_tr_amb_02(rng: random.Random, ctx: dict) -> ExampleSpec:
        flips = rng.randint(4, 11)
        log, ev = _pick_variant(rng, [
            (
                f"{ctx['ts']} host={ctx['host']}: ssh drops; old logs mention route/lookup warns. "
                f"Live: bgp=Established, rx_opt=-6.2dBm. "
                f"Neighbor entry for {ctx['ip_a']} toggled {ctx['mac_a']} <-> {ctx['mac_b']} {flips}x in 2m.",
                ["bgp=Established", f"{ctx['ip_a']} toggled {ctx['mac_a']} <-> {ctx['mac_b']} {flips}x"],
            ),
            (
                f"[{ctx['ts']}] {ctx['host']} | INFO peering=Established optics=-6.2dBm | "
                f"ERR arp_cache {ctx['ip_a']}: {ctx['mac_a']} overwritten by {ctx['mac_b']} ({flips}x)",
                ["peering=Established", f"arp_cache {ctx['ip_a']}: {ctx['mac_a']} overwritten by {ctx['mac_b']}"],
            ),
            (
                f"{ctx['ts']} ({ctx['host']}) diag: edge peering steady, light normal (-6.2 dBm); "
                f"ip neigh shows {ctx['ip_a']} flipping between {ctx['mac_a']} and {ctx['mac_b']}.",
                ["edge peering steady", f"{ctx['ip_a']} flipping between {ctx['mac_a']} and {ctx['mac_b']}"],
            ),
        ])
        return ExampleSpec(
            log=log,
            probable_cause="An IP address conflict is causing neighbor entries to flap between two MAC addresses.",
            evidence=ev,
            troubleshooting_steps=[
                f"Locate both hosts owning {ctx['mac_a']} and {ctx['mac_b']}.",
                "Correct the duplicated static or reserved address.",
                "Clear stale neighbor/ARP entries and monitor SSH stability.",
            ],
        )

    raw_defs = [
        ("dns_tr_01", "dns_failure", "dns_upstream_timeout", False, dns_tr_01),
        ("dns_tr_02", "dns_failure", "dns_nxdomain_missing_record", False, dns_tr_02),
        ("dns_tr_03", "dns_failure", "dns_stale_cache_ttl", False, dns_tr_03),
        ("dns_tr_04", "dns_failure", "dns_dnssec_validation_fail", False, dns_tr_04),
        ("dns_tr_05", "dns_failure", "dns_search_suffix_mismatch", False, dns_tr_05),
        ("dns_tr_06", "dns_failure", "dns_recursion_acl_denied", False, dns_tr_06),
        ("dns_tr_07", "dns_failure", "dns_udp_truncation_tcp_fail", False, dns_tr_07),
        ("dns_tr_08", "dns_failure", "dns_zone_transfer_notauth", False, dns_tr_08),
        ("dns_tr_amb_01", "dns_failure", "dns_amb_cpu_fw_herring_refused", True, dns_tr_amb_01),
        ("dns_tr_amb_02", "dns_failure", "dns_amb_healthy_ip_empty_noerror", True, dns_tr_amb_02),
        ("rt_tr_01", "routing_or_bgp", "rt_bgp_hold_timer_expired", False, rt_tr_01),
        ("rt_tr_02", "routing_or_bgp", "rt_prefix_withdrawn_blackhole", False, rt_tr_02),
        ("rt_tr_03", "routing_or_bgp", "rt_ospf_exstart_mtu_mismatch", False, rt_tr_03),
        ("rt_tr_04", "routing_or_bgp", "rt_forwarding_loop_ttl_exceeded", False, rt_tr_04),
        ("rt_tr_05", "routing_or_bgp", "rt_recursive_nexthop_missing", False, rt_tr_05),
        ("rt_tr_06", "routing_or_bgp", "rt_route_dampening_flap", False, rt_tr_06),
        ("rt_tr_07", "routing_or_bgp", "rt_asymmetric_return_path", False, rt_tr_07),
        ("rt_tr_08", "routing_or_bgp", "rt_max_prefix_shutdown", False, rt_tr_08),
        ("rt_tr_amb_01", "routing_or_bgp", "rt_amb_dns_ok_adminreset", True, rt_tr_amb_01),
        ("rt_tr_amb_02", "routing_or_bgp", "rt_amb_link_ok_bad_default_gw", True, rt_tr_amb_02),
        ("fw_tr_01", "firewall_or_acl", "fw_implicit_egress_drop", False, fw_tr_01),
        ("fw_tr_02", "firewall_or_acl", "fw_ingress_acl_seq_deny", False, fw_tr_02),
        ("fw_tr_03", "firewall_or_acl", "fw_snat_pool_exhausted", False, fw_tr_03),
        ("fw_tr_04", "firewall_or_acl", "fw_stateful_invalid_ack_drop", False, fw_tr_04),
        ("fw_tr_05", "firewall_or_acl", "fw_sg_drift_removed_rule", False, fw_tr_05),
        ("fw_tr_06", "firewall_or_acl", "fw_zone_pair_no_policy", False, fw_tr_06),
        ("fw_tr_07", "firewall_or_acl", "fw_rp_filter_strict_drop", False, fw_tr_07),
        ("fw_tr_08", "firewall_or_acl", "fw_edge_rate_limit_drop", False, fw_tr_08),
        ("fw_tr_amb_01", "firewall_or_acl", "fw_amb_dns_ok_egress_deny", True, fw_tr_amb_01),
        ("fw_tr_amb_02", "firewall_or_acl", "fw_amb_bgp_ok_nftables_drop", True, fw_tr_amb_02),
        ("lk_tr_01", "link_or_interface", "lk_crc_fcs_input_errors", False, lk_tr_01),
        ("lk_tr_02", "link_or_interface", "lk_low_optical_rx_power", False, lk_tr_02),
        ("lk_tr_03", "link_or_interface", "lk_duplex_speed_mismatch", False, lk_tr_03),
        ("lk_tr_04", "link_or_interface", "lk_errdisable_link_flap", False, lk_tr_04),
        ("lk_tr_05", "link_or_interface", "lk_trunk_native_vlan_mismatch", False, lk_tr_05),
        ("lk_tr_06", "link_or_interface", "lk_rx_ring_buffer_overrun", False, lk_tr_06),
        ("lk_tr_07", "link_or_interface", "lk_mtu_jumbo_df_drop", False, lk_tr_07),
        ("lk_tr_08", "link_or_interface", "lk_stp_tcn_mac_flush", False, lk_tr_08),
        ("lk_tr_amb_01", "link_or_interface", "lk_amb_dns_ok_crc_drops", True, lk_tr_amb_01),
        ("lk_tr_amb_02", "link_or_interface", "lk_amb_dhcp_ok_no_carrier", True, lk_tr_amb_02),
        ("dh_tr_01", "dhcp_or_ip_conflict", "dh_pool_exhausted_no_free", False, dh_tr_01),
        ("dh_tr_02", "dhcp_or_ip_conflict", "dh_duplicate_ipv4_arp_conflict", False, dh_tr_02),
        ("dh_tr_03", "dhcp_or_ip_conflict", "dh_dhcpnak_apipa_fallback", False, dh_tr_03),
        ("dh_tr_04", "dhcp_or_ip_conflict", "dh_rogue_dhcp_offer", False, dh_tr_04),
        ("dh_tr_05", "dhcp_or_ip_conflict", "dh_missing_relay_giaddr", False, dh_tr_05),
        ("dh_tr_06", "dhcp_or_ip_conflict", "dh_wrong_subnet_prefix_mask", False, dh_tr_06),
        ("dh_tr_07", "dhcp_or_ip_conflict", "dh_ipv6_dad_failed", False, dh_tr_07),
        ("dh_tr_08", "dhcp_or_ip_conflict", "dh_static_reservation_overlap", False, dh_tr_08),
        ("dh_tr_amb_01", "dhcp_or_ip_conflict", "dh_amb_fw_ok_unanswered_discover", True, dh_tr_amb_01),
        ("dh_tr_amb_02", "dhcp_or_ip_conflict", "dh_amb_bgp_ok_neighbor_flip", True, dh_tr_amb_02),
    ]

    for tid, cat, sg, is_amb, fn in raw_defs:
        templates.append(TemplateDef(tid, cat, sg, is_amb, fn))
    return templates
