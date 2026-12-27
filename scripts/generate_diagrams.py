"""Generate clean, pure-white-background enterprise SVG diagrams (stdlib only).

Writes:
  - docs/assets/architecture.svg   (End-to-end training, registry, eval & delivery architecture)
  - docs/assets/workflow.svg       (Single-log inference, guardrail & verification lifecycle)

Usage:
    python scripts/generate_diagrams.py
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "docs" / "assets"

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', monospace"

C_BG = "#FFFFFF"
C_LANE = "#F8FAFC"
C_LANE_BORDER = "#E2E8F0"
C_CARD = "#FFFFFF"
C_CARD_BORDER = "#CBD5E1"
C_INK = "#0F172A"
C_MUTED = "#475569"
C_SUBTLE = "#64748B"
C_TEAL = "#0F766E"
C_TEAL_BG = "#F0FDFA"
C_TEAL_BORDER = "#99F6E4"
C_BLUE = "#1D4ED8"
C_BLUE_BG = "#EFF6FF"
C_BLUE_BORDER = "#BFDBFE"
C_AMBER = "#B45309"
C_AMBER_BG = "#FFFBEB"
C_AMBER_BORDER = "#FDE68A"
C_ARROW = "#64748B"


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _svg_header(width: int, height: int, title: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{_esc(title)}">
  <title>{_esc(title)}</title>
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_ARROW}" />
    </marker>
    <marker id="arrow-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_TEAL}" />
    </marker>
    <marker id="arrow-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_BLUE}" />
    </marker>
    <marker id="arrow-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill="{C_AMBER}" />
    </marker>
    <filter id="card-shadow" x="-4%" y="-6%" width="108%" height="118%">
      <feDropShadow dx="0" dy="1" stdDeviation="2" flood-color="#0F172A" flood-opacity="0.04" />
    </filter>
  </defs>
  <rect x="0" y="0" width="{width}" height="{height}" fill="{C_BG}" />
"""


def _card(
    x: int,
    y: int,
    w: int,
    h: int,
    title: str,
    lines: list[str],
    badge: str | None = None,
    fill: str = C_CARD,
    stroke: str = C_CARD_BORDER,
    accent: str | None = None,
    mono_last: bool = False,
) -> str:
    parts = [
        f'  <g filter="url(#card-shadow)">',
        f'    <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="1.2" />',
    ]
    if accent:
        parts.append(
            f'    <rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{accent}" />'
        )
    tx = x + (16 if accent else 14)
    ty = y + 26
    parts.append(
        f'    <text x="{tx}" y="{ty}" font-family="{FONT_SANS}" font-size="13" font-weight="650" fill="{C_INK}">{_esc(title)}</text>'
    )
    if badge:
        bw = max(54, len(badge) * 6.4 + 14)
        bx = x + w - bw - 10
        by = y + 12
        b_fill = C_TEAL_BG if accent == C_TEAL else (C_BLUE_BG if accent == C_BLUE else (C_AMBER_BG if accent == C_AMBER else "#F1F5F9"))
        b_stroke = C_TEAL_BORDER if accent == C_TEAL else (C_BLUE_BORDER if accent == C_BLUE else (C_AMBER_BORDER if accent == C_AMBER else "#E2E8F0"))
        b_ink = C_TEAL if accent == C_TEAL else (C_BLUE if accent == C_BLUE else (C_AMBER if accent == C_AMBER else C_MUTED))
        parts.append(
            f'    <rect x="{bx:.1f}" y="{by}" width="{bw:.1f}" height="20" rx="10" fill="{b_fill}" stroke="{b_stroke}" stroke-width="1" />'
        )
        parts.append(
            f'    <text x="{bx + bw / 2:.1f}" y="{by + 13.5}" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" fill="{b_ink}">{_esc(badge)}</text>'
        )

    ly = y + 48
    for idx, line in enumerate(lines):
        is_mono = mono_last and idx == len(lines) - 1
        ff = FONT_MONO if is_mono else FONT_SANS
        fs = "10.5" if is_mono else "11.5"
        col = C_SUBTLE if is_mono else C_MUTED
        parts.append(
            f'    <text x="{tx}" y="{ly}" font-family="{ff}" font-size="{fs}" fill="{col}">{_esc(line)}</text>'
        )
        ly += 18
    parts.append("  </g>")
    return "\n".join(parts)


def build_architecture_svg() -> str:
    w, h = 1280, 680
    out = [_svg_header(w, h, "Network Incident Diagnosis — System Architecture")]

    # Outer subtle frame
    out.append(f'  <rect x="16" y="16" width="{w - 32}" height="{h - 32}" rx="12" fill="{C_BG}" stroke="{C_LANE_BORDER}" stroke-width="1" />')

    # Header
    out.append(f'  <text x="44" y="54" font-family="{FONT_SANS}" font-size="20" font-weight="700" fill="{C_INK}">System Architecture — Network Incident Diagnosis with QLoRA</text>')
    out.append(f'  <text x="44" y="76" font-family="{FONT_SANS}" font-size="12.5" fill="{C_MUTED}">Reproducible instruction-tuning, leakage validation, experiment tracking, merged fp16 serving, and static evaluation console</text>')

    # Top-right spec pill
    out.append(f'  <rect x="978" y="38" width="258" height="30" rx="15" fill="{C_LANE}" stroke="{C_LANE_BORDER}" stroke-width="1" />')
    out.append(f'  <text x="1107" y="57" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" fill="{C_MUTED}">Qwen2.5-1.5B-Instruct | Tesla T4</text>')

    # Divider
    out.append(f'  <line x1="44" y1="94" x2="{w - 44}" y2="94" stroke="{C_LANE_BORDER}" stroke-width="1" />')

    # Three horizontal swimlanes
    lanes = [
        (114, 152, "PLANE 1", "DATA GENERATION, LEAKAGE GATE & SFT MANIFEST", "Python 3.13 stdlib (CPU)"),
        (286, 162, "PLANE 2", "QLoRA INSTRUCTION TUNING & MODEL REGISTRY", "Colab Tesla T4 | fp16"),
        (468, 152, "PLANE 3", "EVALUATION, GUARDRAILS & DELIVERY", "Static CI + GitHub Pages"),
    ]
    for ly, lh, tag, label, runtime in lanes:
        out.append(f'  <rect x="44" y="{ly}" width="{w - 88}" height="{lh}" rx="10" fill="{C_LANE}" stroke="{C_LANE_BORDER}" stroke-width="1" />')
        out.append(f'  <text x="64" y="{ly + 24}" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.06em" fill="{C_TEAL}">{_esc(tag)}</text>')
        out.append(f'  <text x="122" y="{ly + 24}" font-family="{FONT_SANS}" font-size="10.5" font-weight="700" letter-spacing="0.04em" fill="{C_SUBTLE}">{_esc(label)}</text>')
        out.append(f'  <text x="{w - 64}" y="{ly + 24}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{C_SUBTLE}">{_esc(runtime)}</text>')

    # Plane 1 cards (y=150, h=98)
    out.append(_card(
        68, 150, 270, 98,
        "1. Incident Corpus",
        ["600 synthetic logs (5 categories)", "95 templates | 95 ambiguous (15.8%)", "data/train|val|test.json (420/90/90)"],
        badge="SYNTHETIC",
        accent=C_AMBER,
        mono_last=True,
    ))
    out.append(_card(
        376, 150, 276, 98,
        "2. Strict Leakage Gate",
        ["0 duplicates & entity overlaps", "0 shared 6-grams across splits", "max TF-IDF cos 0.393 < 0.45"],
        badge="PASS",
        accent=C_TEAL,
        mono_last=False,
    ))
    out.append(_card(
        690, 150, 272, 98,
        "3. SFT Prep & Manifest",
        ["LF-normalized JSONL (Win = Linux)", "Shared system prompt contract", "data/sft/manifest.json (SHA-256)"],
        accent=C_TEAL,
        mono_last=True,
    ))
    out.append(_card(
        1000, 150, 212, 98,
        "Baselines & Unit Tests",
        ["Keyword baseline: 0.4796 F1", "Zero-shot base: 0.3444 F1", "tests/test_pipeline.py"],
        mono_last=True,
    ))

    # Plane 1 horizontal arrows
    out.append(f'  <line x1="338" y1="199" x2="374" y2="199" stroke="{C_ARROW}" stroke-width="1.6" marker-end="url(#arrow)" />')
    out.append(f'  <line x1="652" y1="199" x2="688" y2="199" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <line x1="962" y1="199" x2="998" y2="199" stroke="{C_ARROW}" stroke-width="1.4" stroke-dasharray="4 3" marker-end="url(#arrow)" />')

    # Vertical connector Plane 1 -> Plane 2
    out.append(f'  <path d="M 826 248 L 826 270 L 204 270 L 204 322" fill="none" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <rect x="444" y="260" width="160" height="19" rx="9" fill="{C_BG}" stroke="{C_TEAL_BORDER}" stroke-width="1" />')
    out.append(f'  <text x="524" y="273" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{C_TEAL}">verified SHA-256 JSONL</text>')

    # Plane 2 cards (y=324, h=106)
    out.append(_card(
        68, 324, 272, 106,
        "4. QLoRA Fine-Tuning",
        ["4-bit NF4 double-quant (bitsandbytes)", "LoRA r=16, alpha=32 (all attn + MLP)", "18.5M trainable params (2.04%)", "scripts/train_qlora.py (TRL)"],
        accent=C_BLUE,
        mono_last=True,
    ))
    out.append(_card(
        378, 324, 274, 106,
        "5. Versioned Adapters",
        ["v1 (best F1: 0.8660, LR 2e-4, Ep 1)", "v2 (ablation: 80% amb, 100% quote)", "metadata + SHA-256 pinned", "adapters/v1/ & adapters/v2/"],
        badge="v1 + v2",
        accent=C_BLUE,
        mono_last=True,
    ))
    out.append(_card(
        690, 324, 272, 106,
        "6. Experiment Tracking",
        ["Params, loss curves, eval metrics", "Config & manifest artifacts saved", "8 FINISHED runs across v1 & v2", "mlflow.db + mlflow_phase_b.db"],
        badge="MLFLOW",
        accent=C_TEAL,
        mono_last=True,
    ))
    out.append(_card(
        1000, 324, 212, 106,
        "Hugging Face Hub",
        ["Primary adapter weights", "Complete Model Card", "70.5 MB safetensors", "qwen2.5-1.5b-qlora-v1"],
        badge="PUBLIC",
        accent=C_BLUE,
        mono_last=True,
    ))

    # Plane 2 horizontal arrows
    out.append(f'  <line x1="340" y1="377" x2="376" y2="377" stroke="{C_BLUE}" stroke-width="1.6" marker-end="url(#arrow-blue)" />')
    out.append(f'  <line x1="652" y1="377" x2="688" y2="377" stroke="{C_ARROW}" stroke-width="1.6" marker-end="url(#arrow)" />')
    out.append(f'  <path d="M 515 324 L 515 304 L 1106 304 L 1106 322" fill="none" stroke="{C_BLUE}" stroke-width="1.4" marker-end="url(#arrow-blue)" />')

    # Vertical connector Plane 2 -> Plane 3
    out.append(f'  <path d="M 515 430 L 515 453 L 204 453 L 204 502" fill="none" stroke="{C_BLUE}" stroke-width="1.6" marker-end="url(#arrow-blue)" />')
    out.append(f'  <rect x="284" y="443" width="152" height="19" rx="9" fill="{C_BG}" stroke="{C_BLUE_BORDER}" stroke-width="1" />')
    out.append(f'  <text x="360" y="456" text-anchor="middle" font-family="{FONT_MONO}" font-size="9.5" fill="{C_BLUE}">adapter safetensors</text>')

    # Plane 3 cards (y=504, h=98)
    out.append(_card(
        68, 504, 272, 98,
        "7. Merge & Benchmark",
        ["merge_and_unload() -> fp16 weights", "P50: 14,462 ms -> 3,997 ms (3.62x)", "scripts/benchmark_merged.py"],
        badge="3.62x",
        accent=C_BLUE,
        mono_last=True,
    ))
    out.append(_card(
        378, 504, 274, 98,
        "8. Guardrails & Verifier",
        ["Optional 1-shot schema retry", "Deterministic substring evidence", "scripts/verify_output.py"],
        badge="100% SCHEMA",
        accent=C_TEAL,
        mono_last=True,
    ))
    out.append(_card(
        690, 504, 272, 98,
        "9. Error & Metric Suite",
        ["Macro F1, std/amb, JSON, latency", "Per-template confusion breakdown", "results/*/metrics.json & report"],
        accent=C_TEAL,
        mono_last=True,
    ))
    out.append(_card(
        1000, 504, 212, 98,
        "10. CI & GitHub Pages",
        ["Leakage + unit tests on push", "Static Pages & log explorer", ".github/workflows + docs/"],
        badge="STATIC UI",
        accent=C_TEAL,
        mono_last=True,
    ))

    # Plane 3 arrows
    out.append(f'  <line x1="340" y1="553" x2="376" y2="553" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <line x1="652" y1="553" x2="688" y2="553" stroke="{C_ARROW}" stroke-width="1.6" marker-end="url(#arrow)" />')
    out.append(f'  <line x1="962" y1="553" x2="998" y2="553" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')

    # Footer note
    out.append(
        f'  <text x="44" y="644" font-family="{FONT_SANS}" font-size="11" fill="{C_SUBTLE}">'
        'Note: All metrics reflect 90 synthetic, non-expert-verified test logs (25 unseen templates, 20 ambiguous) evaluated on a Google Colab Tesla T4 GPU.'
        '</text>'
    )
    out.append(
        f'  <text x="{w - 44}" y="644" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{C_SUBTLE}">'
        'github.com/Charubha/network-incident-llm'
        '</text>'
    )
    out.append("</svg>\n")
    return "\n".join(out)


def build_workflow_svg() -> str:
    w, h = 1280, 540
    out = [_svg_header(w, h, "Inference, Schema Validation & Evidence Verification Workflow")]

    out.append(f'  <rect x="16" y="16" width="{w - 32}" height="{h - 32}" rx="12" fill="{C_BG}" stroke="{C_LANE_BORDER}" stroke-width="1" />')

    # Header
    out.append(f'  <text x="44" y="54" font-family="{FONT_SANS}" font-size="20" font-weight="700" fill="{C_INK}">Diagnostic Inference &amp; Guardrail Workflow</text>')
    out.append(f'  <text x="44" y="76" font-family="{FONT_SANS}" font-size="12.5" fill="{C_MUTED}">How a single raw network incident log moves through prompting, dual serving paths, deterministic validation, and triage routing</text>')
    out.append(f'  <line x1="44" y1="94" x2="{w - 44}" y2="94" stroke="{C_LANE_BORDER}" stroke-width="1" />')

    # Step 1: Raw Log Input
    out.append(_card(
        48, 206, 186, 108,
        "Raw Incident Log",
        ["Syslog / ticket / note", "Unstructured text", "May include distractors", "e.g. INC-0582"],
        accent=C_SUBTLE,
        mono_last=True,
    ))

    # Step 2: Chat Template
    out.append(_card(
        266, 206, 198, 108,
        "Prompt Assembly",
        ["Shared system prompt", "Strict 4-key JSON spec", "5 allowed fault labels", "prompt_utils.py"],
        accent=C_TEAL,
        mono_last=True,
    ))

    # Split to two serving paths
    out.append(_card(
        504, 130, 224, 110,
        "Path A: Unmerged 4-bit",
        ["NF4 base + PEFT adapter", "qlora_v1 Macro F1: 0.8660", "P50 / P95: 14.5s / 19.3s", "Best classification accuracy"],
        badge="BEST F1",
        accent=C_TEAL,
    ))
    out.append(_card(
        504, 276, 224, 110,
        "Path B: Merged fp16",
        ["merge_and_unload() weights", "Valid Schema: 100.0%", "P50 / P95: 4.0s / 5.9s", "3.62x faster than Path A"],
        badge="3.62x",
        accent=C_BLUE,
    ))

    # Step 3: Parser + Verifier
    out.append(_card(
        768, 190, 218, 140,
        "Deterministic Verifier",
        ["1. Parse JSON object", "2. Validate 4 keys & label", "3. Substring check every", "   evidence quote in log", "verify_output.py"],
        badge="NO LLM",
        accent=C_TEAL,
        mono_last=True,
    ))

    # Optional retry loop card (above Step 3)
    out.append(_card(
        768, 108, 218, 60,
        "Optional Schema Retry",
        ["1-shot corrective prompt"],
        badge="FLAG OFF",
        fill=C_AMBER_BG,
        stroke=C_AMBER_BORDER,
        accent=C_AMBER,
    ))

    # Outcomes (Accept / Flag)
    out.append(_card(
        1024, 132, 208, 112,
        "Accept & Route JSON",
        ["category | probable_cause", "verbatim evidence quotes", "ordered steps", "Ready for ticket triage"],
        badge="PASS",
        fill=C_TEAL_BG,
        stroke=C_TEAL_BORDER,
        accent=C_TEAL,
    ))
    out.append(_card(
        1024, 276, 208, 108,
        "Flag for Human Review",
        ["Invalid JSON / category", "or non-verbatim quote", "Prevents silent bad action", "Logs error + input hash"],
        badge="FALLBACK",
        fill=C_AMBER_BG,
        stroke=C_AMBER_BORDER,
        accent=C_AMBER,
    ))

    # Arrows
    out.append(f'  <line x1="234" y1="260" x2="264" y2="260" stroke="{C_ARROW}" stroke-width="1.6" marker-end="url(#arrow)" />')
    # Fork Prompt -> Path A & Path B
    out.append(f'  <path d="M 464 260 L 484 260 L 484 185 L 502 185" fill="none" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <path d="M 464 260 L 484 260 L 484 331 L 502 331" fill="none" stroke="{C_BLUE}" stroke-width="1.6" marker-end="url(#arrow-blue)" />')
    # Join Path A & B -> Verifier
    out.append(f'  <path d="M 728 185 L 748 185 L 748 242 L 766 242" fill="none" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <path d="M 728 331 L 748 331 L 748 278 L 766 278" fill="none" stroke="{C_BLUE}" stroke-width="1.6" marker-end="url(#arrow-blue)" />')
    # Retry arrow between Verifier and Retry box
    out.append(f'  <line x1="877" y1="190" x2="877" y2="170" stroke="{C_AMBER}" stroke-width="1.4" stroke-dasharray="3 2" marker-end="url(#arrow-amber)" />')
    out.append(f'  <path d="M 768 138 L 748 138 L 748 214 L 766 214" fill="none" stroke="{C_AMBER}" stroke-width="1.3" stroke-dasharray="3 2" marker-end="url(#arrow-amber)" />')
    # Verifier -> Accept & Flag
    out.append(f'  <path d="M 986 240 L 1004 240 L 1004 188 L 1022 188" fill="none" stroke="{C_TEAL}" stroke-width="1.6" marker-end="url(#arrow-teal)" />')
    out.append(f'  <path d="M 986 282 L 1004 282 L 1004 330 L 1022 330" fill="none" stroke="{C_AMBER}" stroke-width="1.6" marker-end="url(#arrow-amber)" />')

    # Bottom production boundary band
    out.append(f'  <rect x="48" y="424" width="{w - 96}" height="74" rx="8" fill="{C_LANE}" stroke="{C_LANE_BORDER}" stroke-width="1" stroke-dasharray="5 3" />')
    out.append(f'  <text x="68" y="448" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.06em" fill="{C_SUBTLE}">PRODUCTION UPGRADE BOUNDARY (NOT YET DEPLOYED)</text>')
    pillars = [
        ("Real Logs + Expert Gold Set", "Anonymized tickets, time splits, 'unknown' class"),
        ("vLLM + Constrained Decoding", "Sub-second P95, 0% malformed JSON"),
        ("Shadow Mode + FastAPI", "Zero auto-remediation until validated"),
        ("CI Regression + Drift Alerts", "Monitor overrides, latency, abstention rate"),
    ]
    px = 68
    for title, desc in pillars:
        out.append(f'  <circle cx="{px + 4}" cy="472" r="3" fill="{C_TEAL}" />')
        out.append(f'  <text x="{px + 14}" y="476" font-family="{FONT_SANS}" font-size="11.5" font-weight="600" fill="{C_INK}">{_esc(title)}</text>')
        out.append(f'  <text x="{px + 14}" y="490" font-family="{FONT_SANS}" font-size="10" fill="{C_MUTED}">{_esc(desc)}</text>')
        px += 292

    out.append("</svg>\n")
    return "\n".join(out)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    diagrams = {
        "architecture.svg": build_architecture_svg(),
        "workflow.svg": build_workflow_svg(),
    }
    for name, svg_text in diagrams.items():
        # Sanity-check well-formed XML
        ET.fromstring(svg_text)
        out_path = ASSETS_DIR / name
        out_path.write_text(svg_text, encoding="utf-8", newline="\n")
        print(f"Generated {out_path.relative_to(ROOT_DIR)} ({len(svg_text):,} bytes, XML valid)")


if __name__ == "__main__":
    main()
