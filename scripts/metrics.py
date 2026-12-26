"""Evaluation metrics for Network Incident Diagnosis (pure stdlib).

Computes:
  - Accuracy (overall, standard logs, ambiguous logs)
  - Macro F1, weighted F1, and per-category precision / recall / F1
  - Valid JSON rate (%) and valid output schema rate (%)
  - Verbatim evidence quote rate (%) and exact-all-evidence-valid rate (%)
  - Inference latency stats (mean, median P50, P95 in ms/example)
  - Confusion matrix
"""

from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from typing import Any

from prompt_utils import CATEGORIES, extract_json_object, validate_output_schema


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    frac = rank - low
    return ordered[low] + frac * (ordered[high] - ordered[low])


def classification_metrics(
    gold_labels: list[str],
    pred_labels: list[str],
    categories: list[str] = CATEGORIES,
) -> dict[str, Any]:
    n = len(gold_labels)
    if n == 0:
        return {"count": 0, "accuracy": 0.0, "macro_f1": 0.0, "weighted_f1": 0.0, "per_category": {}}

    correct = sum(1 for g, p in zip(gold_labels, pred_labels) if g == p)
    per_cat: dict[str, dict[str, Any]] = {}
    f1_scores: list[float] = []
    weighted_sum = 0.0

    for cat in categories:
        tp = sum(1 for g, p in zip(gold_labels, pred_labels) if g == cat and p == cat)
        fp = sum(1 for g, p in zip(gold_labels, pred_labels) if g != cat and p == cat)
        fn = sum(1 for g, p in zip(gold_labels, pred_labels) if g == cat and p != cat)
        support = tp + fn
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        per_cat[cat] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": support,
        }
        f1_scores.append(f1)
        weighted_sum += f1 * support

    return {
        "count": n,
        "correct": correct,
        "accuracy": round(correct / n, 4),
        "macro_f1": round(sum(f1_scores) / len(categories), 4),
        "weighted_f1": round(weighted_sum / n, 4),
        "per_category": per_cat,
    }


def evaluate_predictions(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Score a list of prediction dicts.

    Each item must contain:
      - id, log, gold_category, is_ambiguous
      - raw_output (str) OR predicted_category (str, for keyword baseline)
      - optional: latency_ms (float)
    """
    gold_all: list[str] = []
    pred_all: list[str] = []
    gold_std: list[str] = []
    pred_std: list[str] = []
    gold_amb: list[str] = []
    pred_amb: list[str] = []

    json_valid = 0
    schema_valid = 0
    total_quotes = 0
    verbatim_quotes = 0
    all_evidence_verbatim = 0
    evidence_checked_rows = 0
    latencies: list[float] = []
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    parse_errors: Counter[str] = Counter()

    for rec in records:
        gold = rec["gold_category"]
        is_amb = bool(rec.get("is_ambiguous", False))
        log_text = rec["log"]

        if "raw_output" in rec and rec["raw_output"] is not None:
            parsed, err = extract_json_object(str(rec["raw_output"]))
            if parsed is not None:
                json_valid += 1
                ok_schema, schema_errs = validate_output_schema(parsed)
                if ok_schema:
                    schema_valid += 1
                else:
                    for se in schema_errs:
                        parse_errors[se.split(":")[0]] += 1
                pred_cat = parsed.get("category")
                pred = pred_cat if isinstance(pred_cat, str) and pred_cat in CATEGORIES else "invalid"

                ev = parsed.get("evidence")
                if isinstance(ev, list) and ev and all(isinstance(x, str) for x in ev):
                    evidence_checked_rows += 1
                    row_ok = True
                    for q in ev:
                        total_quotes += 1
                        if q.strip() and q in log_text:
                            verbatim_quotes += 1
                        else:
                            row_ok = False
                    if row_ok:
                        all_evidence_verbatim += 1
            else:
                parse_errors[err or "parse_error"] += 1
                pred = "invalid"
        else:
            # Non-JSON baseline (e.g., keyword matcher)
            pred = str(rec.get("predicted_category", "invalid"))

        gold_all.append(gold)
        pred_all.append(pred)
        confusion[gold][pred] += 1
        if is_amb:
            gold_amb.append(gold)
            pred_amb.append(pred)
        else:
            gold_std.append(gold)
            pred_std.append(pred)

        if rec.get("latency_ms") is not None:
            latencies.append(float(rec["latency_ms"]))

    n = len(records)
    overall = classification_metrics(gold_all, pred_all)
    std_metrics = classification_metrics(gold_std, pred_std)
    amb_metrics = classification_metrics(gold_amb, pred_amb)

    has_raw_json = any("raw_output" in r and r["raw_output"] is not None for r in records)

    structured = {
        "json_valid_rate": round(json_valid / n, 4) if (n and has_raw_json) else None,
        "schema_valid_rate": round(schema_valid / n, 4) if (n and has_raw_json) else None,
        "verbatim_quote_rate": round(verbatim_quotes / total_quotes, 4) if total_quotes else (0.0 if has_raw_json else None),
        "all_evidence_verbatim_rate": round(all_evidence_verbatim / n, 4) if (n and has_raw_json) else None,
        "total_quotes_checked": total_quotes,
        "verbatim_quotes": verbatim_quotes,
        "error_counts": dict(parse_errors.most_common()),
    }

    latency_stats = (
        {
            "mean_ms": round(statistics.fmean(latencies), 2),
            "p50_ms": round(percentile(latencies, 50), 2),
            "p95_ms": round(percentile(latencies, 95), 2),
            "min_ms": round(min(latencies), 2),
            "max_ms": round(max(latencies), 2),
        }
        if latencies
        else None
    )

    return {
        "num_examples": n,
        "overall": overall,
        "standard": {
            "count": std_metrics["count"],
            "accuracy": std_metrics["accuracy"],
            "macro_f1": std_metrics["macro_f1"],
        },
        "ambiguous": {
            "count": amb_metrics["count"],
            "accuracy": amb_metrics["accuracy"],
            "macro_f1": amb_metrics["macro_f1"],
        },
        "structured_output": structured,
        "latency_ms": latency_stats,
        "confusion": {cat: dict(confusion[cat]) for cat in CATEGORIES},
    }


def format_metrics_markdown(run_name: str, metrics: dict[str, Any]) -> str:
    ov = metrics["overall"]
    so = metrics["structured_output"]
    lat = metrics["latency_ms"]

    def _pct(val: float | None) -> str:
        return "N/A" if val is None else f"{val * 100:.1f}%"

    lines = [
        f"# Evaluation Report: `{run_name}`",
        "",
        f"- **Examples evaluated:** {metrics['num_examples']}",
        f"- **Accuracy:** {ov['correct']}/{ov['count']} ({_pct(ov['accuracy'])})",
        f"- **Macro F1:** **{ov['macro_f1']:.4f}**",
        f"- **Weighted F1:** {ov['weighted_f1']:.4f}",
        f"- **Standard logs accuracy / macro F1:** {_pct(metrics['standard']['accuracy'])} / {metrics['standard']['macro_f1']:.4f} (n={metrics['standard']['count']})",
        f"- **Ambiguous logs accuracy / macro F1:** {_pct(metrics['ambiguous']['accuracy'])} / {metrics['ambiguous']['macro_f1']:.4f} (n={metrics['ambiguous']['count']})",
        f"- **Valid JSON rate:** {_pct(so['json_valid_rate'])}",
        f"- **Valid schema rate:** {_pct(so['schema_valid_rate'])}",
        f"- **Verbatim evidence quote rate:** {_pct(so['verbatim_quote_rate'])} ({so['verbatim_quotes']}/{so['total_quotes_checked']} quotes)",
        f"- **All-evidence-verbatim rate:** {_pct(so['all_evidence_verbatim_rate'])}",
    ]

    if lat:
        lines.append(
            f"- **Latency (ms/example):** mean={lat['mean_ms']}, P50={lat['p50_ms']}, P95={lat['p95_ms']}"
        )
    else:
        lines.append("- **Latency (ms/example):** N/A")

    lines.extend([
        "",
        "## Per-Category Metrics",
        "",
        "| Category | Precision | Recall | F1 | Support |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for cat in CATEGORIES:
        mc = ov["per_category"][cat]
        lines.append(f"| `{cat}` | {mc['precision']:.4f} | {mc['recall']:.4f} | {mc['f1']:.4f} | {mc['support']} |")

    lines.extend(["", "## Confusion Matrix (gold -> predicted)", ""])
    for cat in CATEGORIES:
        row = metrics["confusion"].get(cat, {})
        summary = ", ".join(f"`{k}`: {v}" for k, v in sorted(row.items(), key=lambda x: -x[1]))
        lines.append(f"- `{cat}` -> {summary}")

    if so["error_counts"]:
        lines.extend(["", "## Structured-Output Errors", ""])
        for err, cnt in so["error_counts"].items():
            lines.append(f"- `{err}`: {cnt}")

    lines.append("")
    return "\n".join(lines)
