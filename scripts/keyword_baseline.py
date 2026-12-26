"""Tiny keyword-matching baseline evaluated on data/test.json.

This gives a simple "dumb baseline" before we ever fine-tune an LLM.
It counts obvious category keywords in each log using whole-word matching
and picks the category with the highest score.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
TEST_PATH = ROOT_DIR / "data" / "test.json"
OUT_DIR = ROOT_DIR / "results" / "keyword_baseline"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from metrics import evaluate_predictions, format_metrics_markdown

CATEGORIES = [
    "dns_failure",
    "routing_or_bgp",
    "firewall_or_acl",
    "link_or_interface",
    "dhcp_or_ip_conflict",
]

# Intentionally tiny, generic keyword list (not tuned on test!)
KEYWORDS: dict[str, set[str]] = {
    "dns_failure": {"dns", "resolver", "nameserver", "nxdomain", "servfail", "cname", "lookup", "zone", "refused"},
    "routing_or_bgp": {"bgp", "ospf", "route", "routing", "prefix", "peering", "peer", "hop", "gateway", "rib"},
    "firewall_or_acl": {"firewall", "acl", "deny", "drop", "blocked", "policy", "iptables", "nftables", "nat", "reject"},
    "link_or_interface": {"crc", "fcs", "duplex", "sfp", "optic", "optical", "carrier", "cable", "port", "link", "vlan"},
    "dhcp_or_ip_conflict": {"dhcp", "lease", "arp", "conflict", "subnet", "pool", "discover", "nak", "netmask", "offer"},
}


def predict(log_text: str) -> tuple[str, bool]:
    """Return (predicted_category_or_uncertain, was_tie_or_none).

    Ties and zero-keyword logs return 'uncertain' instead of biasing toward
    whichever category happens to be listed first in the dictionary.
    """
    words = set(re.findall(r"[a-z0-9]+", log_text.lower()))
    scores = {cat: len(words & kws) for cat, kws in KEYWORDS.items()}
    best_score = max(scores.values())
    if best_score == 0:
        return "uncertain", True
    winners = [cat for cat, sc in scores.items() if sc == best_score]
    if len(winners) > 1:
        return "uncertain", True
    return winners[0], False


def main() -> None:
    rows = json.loads(TEST_PATH.read_text(encoding="utf-8"))
    correct = 0
    std_total = std_correct = 0
    amb_total = amb_correct = 0
    ties = 0
    per_cat_total = Counter()
    per_cat_correct = Counter()
    confusion: dict[str, Counter[str]] = defaultdict(Counter)

    pred_records = []
    for row in rows:
        gold = row["category"]
        pred, was_tie = predict(row["log"])
        if was_tie:
            ties += 1
        is_ok = pred == gold
        correct += int(is_ok)
        per_cat_total[gold] += 1
        per_cat_correct[gold] += int(is_ok)
        confusion[gold][pred] += 1

        if row["is_ambiguous"]:
            amb_total += 1
            amb_correct += int(is_ok)
        else:
            std_total += 1
            std_correct += int(is_ok)

        pred_records.append({
            "id": row["id"],
            "split": "test",
            "log": row["log"],
            "gold_category": gold,
            "is_ambiguous": bool(row.get("is_ambiguous", False)),
            "predicted_category": pred,
        })

    metrics = evaluate_predictions(pred_records)
    metrics["run_name"] = "keyword_baseline"
    metrics["mode"] = "keyword_baseline"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (OUT_DIR / "report.md").write_text(format_metrics_markdown("keyword_baseline", metrics), encoding="utf-8")

    print("=== Tiny Keyword-Matching Baseline (Test Set) ===")
    print(f"Overall accuracy  : {correct}/{len(rows)} ({correct / len(rows) * 100:.1f}%)")
    print(f"Macro F1          : {metrics['overall']['macro_f1']:.4f}")
    print(f"Standard logs     : {std_correct}/{std_total} ({std_correct / std_total * 100:.1f}%)")
    print(f"Ambiguous logs    : {amb_correct}/{amb_total} ({amb_correct / amb_total * 100:.1f}%)")
    print(f"Ties / zero-match : {ties}/{len(rows)}")
    print("\nPer-category accuracy:")
    for cat in CATEGORIES:
        c_ok = per_cat_correct[cat]
        c_tot = per_cat_total[cat]
        print(f"  - {cat:<22}: {c_ok:2d}/{c_tot:2d} ({c_ok / c_tot * 100:.1f}%)")

    print("\nConfusion summary (gold -> predicted counts):")
    for gold in CATEGORIES:
        items = ", ".join(f"{pred}:{cnt}" for pred, cnt in confusion[gold].most_common())
        print(f"  - {gold:<22} -> {items}")
    print(f"\nSaved metrics to {OUT_DIR / 'metrics.json'}")


if __name__ == "__main__":
    main()
