"""Side-by-side comparison table across saved evaluation runs.

Reads results/<run>/metrics.json and writes results/comparison.md.
Usage:
    python scripts/compare_runs.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "results"


def fmt_pct(val: float | None) -> str:
    return "N/A" if val is None else f"{val * 100:.1f}%"


def fmt_num(val: float | None, digits: int = 4) -> str:
    return "N/A" if val is None else f"{val:.{digits}f}"


def fmt_ms(lat: dict[str, Any] | None, key: str) -> str:
    if not lat or lat.get(key) is None:
        return "N/A"
    return f"{lat[key]:.0f} ms"


def main() -> None:
    if not RESULTS_DIR.exists():
        print("No results/ directory found yet.")
        return

    metrics_files = sorted(RESULTS_DIR.glob("*/metrics.json"))
    if not metrics_files:
        print("No results/*/metrics.json files found yet.")
        return

    rows: list[tuple[str, dict[str, Any]]] = []
    for path in metrics_files:
        name = path.parent.name
        data = json.loads(path.read_text(encoding="utf-8"))
        rows.append((name, data))

    lines = [
        "# Model Comparison (Test Set Benchmarks)",
        "",
        "| Run | Accuracy | Macro F1 | Ambiguous Acc | Valid JSON | Valid Schema | Verbatim Evidence | P50 Latency | P95 Latency |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, m in rows:
        so = m["structured_output"]
        lat = m.get("latency_ms")
        lines.append(
            f"| `{name}` | "
            f"{fmt_pct(m['overall']['accuracy'])} | "
            f"{fmt_num(m['overall']['macro_f1'])} | "
            f"{fmt_pct(m['ambiguous']['accuracy'])} | "
            f"{fmt_pct(so.get('json_valid_rate'))} | "
            f"{fmt_pct(so.get('schema_valid_rate'))} | "
            f"{fmt_pct(so.get('verbatim_quote_rate'))} | "
            f"{fmt_ms(lat, 'p50_ms')} | "
            f"{fmt_ms(lat, 'p95_ms')} |"
        )

    # Highlight QLoRA vs Base delta if both are present
    by_name = {n: m for n, m in rows}
    if "base" in by_name:
        qlora_names = [n for n in by_name if "qlora" in n.lower()]
        if qlora_names:
            q_name = qlora_names[-1]
            b = by_name["base"]
            q = by_name[q_name]
            lines.extend([
                "",
                f"## Delta: `{q_name}` vs `base`",
                "",
                f"- **Macro F1:** {(q['overall']['macro_f1'] - b['overall']['macro_f1']):+.4f}",
                f"- **Accuracy:** {(q['overall']['accuracy'] - b['overall']['accuracy']) * 100:+.1f} pp",
                f"- **Ambiguous accuracy:** {(q['ambiguous']['accuracy'] - b['ambiguous']['accuracy']) * 100:+.1f} pp",
            ])
            b_sv = b["structured_output"].get("schema_valid_rate")
            q_sv = q["structured_output"].get("schema_valid_rate")
            if b_sv is not None and q_sv is not None:
                lines.append(f"- **Valid schema rate:** {(q_sv - b_sv) * 100:+.1f} pp")
            b_ev = b["structured_output"].get("verbatim_quote_rate")
            q_ev = q["structured_output"].get("verbatim_quote_rate")
            if b_ev is not None and q_ev is not None:
                lines.append(f"- **Verbatim evidence rate:** {(q_ev - b_ev) * 100:+.1f} pp")

    lines.append("")
    md = "\n".join(lines)
    out_path = RESULTS_DIR / "comparison.md"
    out_path.write_text(md, encoding="utf-8")
    print(md)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
