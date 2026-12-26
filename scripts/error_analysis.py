"""Generate a reproducible error-analysis report for an evaluation run.

Reads:
  - results/<run>/predictions.jsonl
  - data/test.json (for template_id / scenario_group metadata)

Writes:
  - results/<run>/error_analysis.md

Usage:
    python scripts/error_analysis.py --run qlora_v1
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
RESULTS_DIR = ROOT_DIR / "results"
DATA_DIR = ROOT_DIR / "data"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prompt_utils import CATEGORIES, extract_json_object, validate_output_schema


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_error_analysis(run_name: str, split: str = "test") -> str:
    preds_path = RESULTS_DIR / run_name / "predictions.jsonl"
    data_path = DATA_DIR / f"{split}.json"

    if not preds_path.exists():
        raise FileNotFoundError(f"Missing predictions file: {preds_path}")
    if not data_path.exists():
        raise FileNotFoundError(f"Missing split file: {data_path}")

    preds = load_jsonl(preds_path)
    meta_by_id = {row["id"]: row for row in json.loads(data_path.read_text(encoding="utf-8"))}

    misclassified_std: list[dict[str, Any]] = []
    misclassified_amb: list[dict[str, Any]] = []
    schema_issues: list[dict[str, Any]] = []
    non_verbatim: list[dict[str, Any]] = []
    pair_counts: Counter[str] = Counter()
    template_counts: Counter[str] = Counter()
    scenario_counts: Counter[str] = Counter()

    for rec in preds:
        rec_id = rec["id"]
        gold = rec["gold_category"]
        is_amb = bool(rec.get("is_ambiguous", False))
        log_text = rec["log"]
        meta = meta_by_id.get(rec_id, {})
        template_id = meta.get("template_id", "unknown")
        scenario_group = meta.get("scenario_group", "unknown")

        parsed, parse_err = extract_json_object(str(rec.get("raw_output", "")))
        pred_raw: str | None = None
        pred_norm = "invalid"
        errs: list[str] = []
        bad_quotes: list[str] = []

        if parsed is None:
            errs.append(parse_err or "parse_error")
        else:
            ok_schema, schema_errs = validate_output_schema(parsed)
            if not ok_schema:
                errs.extend(schema_errs)
            pred_raw = parsed.get("category") if isinstance(parsed.get("category"), str) else str(parsed.get("category"))
            pred_norm = pred_raw if pred_raw in CATEGORIES else "invalid"

            ev = parsed.get("evidence")
            if isinstance(ev, list):
                for q in ev:
                    if not isinstance(q, str) or not q.strip() or q not in log_text:
                        bad_quotes.append(repr(q))

        entry = {
            "id": rec_id,
            "template_id": template_id,
            "scenario_group": scenario_group,
            "is_ambiguous": is_amb,
            "gold": gold,
            "pred": pred_raw if pred_raw is not None else pred_norm,
            "log": log_text,
            "errors": errs,
            "bad_quotes": bad_quotes,
        }

        if errs:
            schema_issues.append(entry)
        if bad_quotes:
            non_verbatim.append(entry)
        if pred_norm != gold:
            pair_counts[f"{gold} -> {entry['pred']}"] += 1
            template_counts[f"{template_id} ({scenario_group})"] += 1
            scenario_counts[scenario_group] += 1
            if is_amb:
                misclassified_amb.append(entry)
            else:
                misclassified_std.append(entry)

    total = len(preds)
    total_err = len(misclassified_std) + len(misclassified_amb)
    correct = total - total_err

    lines = [
        f"# Error Analysis: `{run_name}` ({split} split)",
        "",
        f"- **Total examples:** {total} | **Correct:** {correct} ({correct / total * 100:.1f}%) | **Errors:** {total_err} ({total_err / total * 100:.1f}%)",
        f"- **Standard-log misclassifications:** {len(misclassified_std)}",
        f"- **Ambiguous-log misclassifications:** {len(misclassified_amb)}",
        f"- **Schema / JSON errors:** {len(schema_issues)}",
        f"- **Examples with non-verbatim evidence quotes:** {len(non_verbatim)}",
        "",
        "## Error Patterns",
        "",
        "### Confusion Pairs (`gold -> predicted`)",
        "",
        "| Pair | Count |",
        "| --- | ---: |",
    ]
    for pair, count in pair_counts.most_common():
        lines.append(f"| `{pair}` | {count} |")

    lines.extend([
        "",
        "### Most Affected Unseen Templates",
        "",
        "| Template (`scenario_group`) | Errors |",
        "| --- | ---: |",
    ])
    for tmpl, count in template_counts.most_common():
        lines.append(f"| `{tmpl}` | {count} |")

    if schema_issues:
        lines.extend([
            "",
            "## Schema / JSON Violations",
            "",
        ])
        for item in schema_issues:
            lines.append(
                f"- **`{item['id']}`** (`{item['template_id']}`, amb={item['is_ambiguous']}): "
                f"gold=`{item['gold']}`, pred=`{item['pred']}`, errors=`{', '.join(item['errors'])}`"
            )

    if non_verbatim:
        lines.extend([
            "",
            "## Non-Verbatim Evidence Quotes",
            "",
        ])
        for item in non_verbatim:
            lines.append(
                f"- **`{item['id']}`** (`{item['template_id']}`, gold=`{item['gold']}`, pred=`{item['pred']}`): "
                f"non-verbatim={'; '.join(item['bad_quotes'])}"
            )
            lines.append(f"  - Log: `{item['log']}`")

    def _emit_table(title: str, items: list[dict[str, Any]]) -> None:
        lines.extend(["", f"## {title} ({len(items)})", ""])
        if not items:
            lines.append("None.")
            return
        lines.extend([
            "| ID | Template | Gold | Predicted | Log |",
            "| --- | --- | --- | --- | --- |",
        ])
        for item in items:
            safe_log = item["log"].replace("|", "\\|").replace("\n", " ")
            lines.append(
                f"| `{item['id']}` | `{item['template_id']}` | `{item['gold']}` | `{item['pred']}` | `{safe_log}` |"
            )

    _emit_table("Standard-Log Misclassifications", misclassified_std)
    _emit_table("Ambiguous-Log Misclassifications", misclassified_amb)
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build markdown error analysis for a saved evaluation run.")
    parser.add_argument("--run", default="qlora_v1", help="Subdirectory name under results/ (default: qlora_v1)")
    parser.add_argument("--split", default="test", choices=("train", "val", "test"))
    args = parser.parse_args()

    md = build_error_analysis(args.run, args.split)
    out_path = RESULTS_DIR / args.run / "error_analysis.md"
    out_path.write_text(md, encoding="utf-8", newline="\n")
    print(f"Saved: {out_path.relative_to(ROOT_DIR)}")
    print(md)


if __name__ == "__main__":
    main()
