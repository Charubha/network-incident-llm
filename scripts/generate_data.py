"""Generate synthetic network incident dataset (600 examples).

Creates:
  - data/train.json         (420 examples: 84/category, 10 templates/category)
  - data/val.json           ( 90 examples: 18/category,  4 templates/category)
  - data/test.json          ( 90 examples: 18/category,  5 templates/category)
  - data/review_sample.md   ( 20 random test examples for manual review)

All data is 100% synthetic, deterministic (fixed seed), deduplicated, and
verified so every quoted evidence string appears verbatim in its log.
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Allow running from repository root or scripts/ directory
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DATA_DIR = ROOT_DIR / "data"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from templates_train import TemplateDef, build_train_templates
from templates_val_test import build_test_templates, build_val_templates

SEED = 20261224

CATEGORIES = [
    "dns_failure",
    "routing_or_bgp",
    "firewall_or_acl",
    "link_or_interface",
    "dhcp_or_ip_conflict",
]

# Completely disjoint entity pools per split so site names, hostnames,
# domains, subnets, interfaces, VLANs, ASNs, and months never leak.
SPLIT_POOLS = {
    "train": {
        "sites": ["atl", "ord", "sfo", "iad", "dfw"],
        "roles": ["web", "app", "db", "gw", "edge", "sw"],
        "domains": ["corp-north.example", "internal-east.example", "ops-west.example"],
        "services": ["api", "billing", "auth", "metrics", "orders", "vault", "queue", "search", "sync", "portal"],
        "ip_prefixes": ["10.10", "10.20", "10.30"],
        "asns": list(range(65010, 65050)),
        "ifaces": ["eth0", "ens3", "ge-0/0/1", "ge-0/0/2", "xe-1/0/3", "xe-1/0/4"],
        "vlans": list(range(10, 99)),
        "months": list(range(1, 7)),
        "mac_oui": ["00:1a:2b", "00:1c:3d", "00:1e:4f"],
    },
    "val": {
        "sites": ["sea", "bos", "mia", "den"],
        "roles": ["node", "srv", "proxy", "hub", "leaf", "rtr"],
        "domains": ["lab-central.example", "stage-south.example"],
        "services": ["checkout", "ledger", "cache", "alerts", "ingest", "worker", "console", "events"],
        "ip_prefixes": ["10.40", "10.50"],
        "asns": list(range(65110, 65150)),
        "ifaces": ["enp2s0", "em1", "et-2/0/1", "et-2/0/2", "Gi1/0/5", "Gi1/0/6"],
        "vlans": list(range(110, 199)),
        "months": list(range(7, 10)),
        "mac_oui": ["02:2a:4c", "02:2c:5e"],
    },
    "test": {
        "sites": ["phx", "slc", "mke", "clt"],
        "roles": ["box", "host", "core", "spine", "access", "fw"],
        "domains": ["prod-edge.example", "campus-core.example"],
        "services": ["payments", "catalog", "identity", "notify", "relay", "store", "status", "runner"],
        "ip_prefixes": ["10.60", "10.70"],
        "asns": list(range(65210, 65250)),
        "ifaces": ["eno1", "lan0", "Hu0/0/0/1", "Hu0/0/0/2", "TenGig1/1/3", "TenGig1/1/4"],
        "vlans": list(range(210, 299)),
        "months": list(range(10, 13)),
        "mac_oui": ["06:3a:7b", "06:3c:8d"],
    },
}


def make_context(rng: random.Random, split: str, idx: int) -> dict:
    pool = SPLIT_POOLS[split]
    site = rng.choice(pool["sites"])
    role = rng.choice(pool["roles"])
    host = f"{site}-{role}-{rng.randint(1, 99):02d}"
    domain = rng.choice(pool["domains"])
    svc = rng.choice(pool["services"])
    fqdn = f"{svc}-{rng.randint(1, 20)}.{domain}"

    pfx = rng.choice(pool["ip_prefixes"])
    octet3 = rng.randint(1, 250)
    subnet = f"{pfx}.{octet3}"
    oct4s = rng.sample(range(10, 245), 3)
    ip_a = f"{subnet}.{oct4s[0]}"
    ip_b = f"{subnet}.{oct4s[1]}"
    ip_c = f"{subnet}.{oct4s[2]}"

    month = rng.choice(pool["months"])
    day = rng.randint(1, 28)
    hour = rng.randint(0, 23)
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    ts = f"2026-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}Z"

    oui_a = rng.choice(pool["mac_oui"])
    oui_b = rng.choice(pool["mac_oui"])
    mac_a = f"{oui_a}:{rng.randint(0,255):02x}:{rng.randint(0,255):02x}:{rng.randint(1,254):02x}"
    mac_b = f"{oui_b}:{rng.randint(0,255):02x}:{rng.randint(0,255):02x}:{rng.randint(1,254):02x}"
    while mac_b == mac_a:
        mac_b = f"{oui_b}:{rng.randint(0,255):02x}:{rng.randint(0,255):02x}:{rng.randint(1,254):02x}"

    return {
        "ts": ts,
        "site": site,
        "host": host,
        "domain": domain,
        "fqdn": fqdn,
        "subnet": subnet,
        "ip_a": ip_a,
        "ip_b": ip_b,
        "ip_c": ip_c,
        "asn": rng.choice(pool["asns"]),
        "iface": rng.choice(pool["ifaces"]),
        "vlan": rng.choice(pool["vlans"]),
        "pid": rng.randint(120, 9999),
        "ticket": f"{split.upper()[:2]}-{10000 + idx}",
        "mac_a": mac_a,
        "mac_b": mac_b,
    }


def norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def target_counts_for_split(split: str, templates: list[TemplateDef]) -> dict[str, int]:
    """Return exact number of unique examples to produce per template."""
    counts: dict[str, int] = {}
    by_cat: dict[str, list[TemplateDef]] = defaultdict(list)
    for t in templates:
        by_cat[t.category].append(t)

    for cat in CATEGORIES:
        cat_templates = by_cat[cat]
        std = [t for t in cat_templates if not t.is_ambiguous]
        amb = [t for t in cat_templates if t.is_ambiguous]
        if split == "train":
            # 8 standard * 9 + 2 ambiguous * 6 = 84 per category (420 total)
            for t in std:
                counts[t.template_id] = 9
            for t in amb:
                counts[t.template_id] = 6
        elif split == "val":
            # 3 standard * 5 + 1 ambiguous * 3 = 18 per category (90 total)
            for t in std:
                counts[t.template_id] = 5
            for t in amb:
                counts[t.template_id] = 3
        elif split == "test":
            # 3 standard (5, 5, 4) + 2 ambiguous (2, 2) = 18 per category (90 total)
            for i, t in enumerate(std):
                counts[t.template_id] = 5 if i < 2 else 4
            for t in amb:
                counts[t.template_id] = 2
    return counts


def generate_split(
    rng: random.Random,
    split: str,
    templates: list[TemplateDef],
    id_counter: list[int],
) -> tuple[list[dict], int]:
    targets = target_counts_for_split(split, templates)
    raw_candidates: list[dict] = []

    # Generate unique candidates per template
    for tmpl in templates:
        want = targets[tmpl.template_id]
        attempts = 0
        local_seen: set[str] = set()
        while len(local_seen) < want:
            attempts += 1
            if attempts > want * 25:
                raise RuntimeError(f"Could not generate enough unique rows for {tmpl.template_id}")
            ctx = make_context(rng, split, id_counter[0] + attempts)
            spec = tmpl.render(rng, ctx)

            # Validate evidence quotes appear verbatim inside log
            for quote in spec.evidence:
                if quote not in spec.log:
                    raise AssertionError(
                        f"Evidence mismatch in {tmpl.template_id}:\n"
                        f"  quote: {quote!r}\n  log:   {spec.log!r}"
                    )

            key = norm_key(spec.log)
            if key in local_seen:
                continue
            local_seen.add(key)
            record = {
                "split": split,
                "log": spec.log,
                "category": tmpl.category,
                "probable_cause": spec.probable_cause,
                "evidence": spec.evidence,
                "troubleshooting_steps": spec.troubleshooting_steps,
                "scenario_group": tmpl.scenario_group,
                "template_id": tmpl.template_id,
                "is_ambiguous": tmpl.is_ambiguous,
            }
            raw_candidates.append(record)

    # Inject a few accidental duplicate rows to confirm deduplication works
    inject_n = 6 if split == "train" else 2
    for dup in rng.sample(raw_candidates, k=inject_n):
        raw_candidates.append(dict(dup))

    # Deduplicate by normalized log text
    seen_global: set[str] = set()
    unique_records: list[dict] = []
    removed = 0
    for rec in raw_candidates:
        k = norm_key(rec["log"])
        if k in seen_global:
            removed += 1
            continue
        seen_global.add(k)
        id_counter[0] += 1
        rec_with_id = {"id": f"INC-{id_counter[0]:04d}", **rec}
        unique_records.append(rec_with_id)

    rng.shuffle(unique_records)
    return unique_records, removed


def write_review_sample(test_records: list[dict], out_path: Path, sample_size: int = 20) -> None:
    rng = random.Random(SEED + 99)
    sample = rng.sample(test_records, k=sample_size)
    amb_count = sum(1 for r in sample if r["is_ambiguous"])
    cat_counts = Counter(r["category"] for r in sample)

    lines = [
        "# Test Split Manual Review Sample (20 Random Examples)",
        "",
        "> **Note:** All examples below are **100% synthetic** and drawn randomly "
        f"(seed `{SEED + 99}`) from `data/test.json`.",
        "",
        f"- **Sample size:** {len(sample)} (out of {len(test_records)} test examples)",
        f"- **Ambiguous / misleading logs in sample:** {amb_count}",
        "- **Category counts in sample:** "
        + ", ".join(f"`{c}`: {cat_counts[c]}" for c in CATEGORIES),
        "",
        "---",
        "",
    ]

    for idx, rec in enumerate(sample, start=1):
        amb_tag = "Yes (misleading/ambiguous)" if rec["is_ambiguous"] else "No (standard)"
        lines.extend([
            f"## {idx}. `{rec['id']}` — `{rec['category']}`",
            "",
            f"- **Template:** `{rec['template_id']}` (`{rec['scenario_group']}`)",
            f"- **Ambiguous:** {amb_tag}",
            "",
            "**Log:**",
            "```text",
            rec["log"],
            "```",
            "",
            f"**Probable cause:** {rec['probable_cause']}",
            "",
            "**Evidence (verbatim quotes from log):**",
        ])
        for ev in rec["evidence"]:
            lines.append(f'- `"{ev}"`')
        lines.append("")
        lines.append("**Troubleshooting steps:**")
        for s_idx, step in enumerate(rec["troubleshooting_steps"], start=1):
            lines.append(f"{s_idx}. {step}")
        lines.extend(["", "---", ""])

    out_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    id_counter = [0]

    splits_templates = {
        "train": build_train_templates(),
        "val": build_val_templates(),
        "test": build_test_templates(),
    }

    total_removed = 0
    all_splits: dict[str, list[dict]] = {}

    for split_name, tmpl_list in splits_templates.items():
        records, removed = generate_split(rng, split_name, tmpl_list, id_counter)
        total_removed += removed
        all_splits[split_name] = records
        out_file = DATA_DIR / f"{split_name}.json"
        out_file.write_text(json.dumps(records, indent=2), encoding="utf-8", newline="\n")

    write_review_sample(all_splits["test"], DATA_DIR / "review_sample.md", sample_size=20)

    # Print clear summary report
    print("=== Synthetic Network Incident Dataset Summary ===")
    print(f"Seed: {SEED}")
    print(f"Duplicates removed during dedup: {total_removed}")
    print()

    grand_total = 0
    for split_name in ("train", "val", "test"):
        recs = all_splits[split_name]
        grand_total += len(recs)
        amb_total = sum(1 for r in recs if r["is_ambiguous"])
        cat_counts = Counter(r["category"] for r in recs)
        amb_by_cat = Counter(r["category"] for r in recs if r["is_ambiguous"])
        tmpl_by_cat: dict[str, set[str]] = defaultdict(set)
        for r in recs:
            tmpl_by_cat[r["category"]].add(r["template_id"])

        print(f"[{split_name.upper()}] {len(recs)} examples | {sum(len(v) for v in tmpl_by_cat.values())} templates | {amb_total} ambiguous ({amb_total / len(recs) * 100:.1f}%)")
        for cat in CATEGORIES:
            print(
                f"  - {cat:<22}: {cat_counts[cat]:3d} examples | "
                f"{len(tmpl_by_cat[cat]):2d} templates | {amb_by_cat[cat]:2d} ambiguous"
            )
        print()

    print(f"Grand total: {grand_total} unique synthetic examples")
    print(f"Saved: data/train.json, data/val.json, data/test.json, data/review_sample.md")


if __name__ == "__main__":
    main()
