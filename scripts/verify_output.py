"""Deterministic post-generation schema and verbatim-evidence verifier (stdlib).

Enforces production-style guardrails on raw LLM outputs before any downstream
triage system consumes them:
  1. Parses a JSON object (tolerating fenced code blocks).
  2. Validates required keys, types, and the 5 allowed category labels.
  3. Checks every evidence quote is an exact substring of the input log.
  4. Returns action='accept' only when JSON, schema, and evidence all pass;
     otherwise returns action='flag_for_human_review' with detailed errors.

Usage:
    python scripts/verify_output.py --log "..." --output '{"category": ...}'
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prompt_utils import extract_json_object, validate_output_schema


def verify_diagnosis_output(log_text: str, raw_output: str) -> dict[str, Any]:
    """Deterministically verify model JSON, schema, and verbatim log evidence."""
    parsed, parse_err = extract_json_object(raw_output)
    if parsed is None:
        return {
            "ok": False,
            "action": "flag_for_human_review",
            "json_valid": False,
            "schema_valid": False,
            "evidence_all_verbatim": False,
            "category": None,
            "probable_cause": None,
            "verified_evidence": [],
            "dropped_quotes": [],
            "troubleshooting_steps": [],
            "errors": [parse_err or "parse_error"],
        }

    schema_ok, schema_errors = validate_output_schema(parsed)
    errors = list(schema_errors)

    verified_evidence: list[str] = []
    dropped_quotes: list[str] = []
    ev = parsed.get("evidence")
    if isinstance(ev, list):
        for quote in ev:
            if isinstance(quote, str) and quote.strip() and quote in log_text:
                verified_evidence.append(quote)
            else:
                dropped_quotes.append(str(quote))

    evidence_ok = bool(verified_evidence) and len(dropped_quotes) == 0
    if dropped_quotes:
        errors.append(f"non_verbatim_evidence:{len(dropped_quotes)}")
    elif not verified_evidence and "invalid_evidence" not in errors:
        errors.append("no_verbatim_evidence")

    ok = schema_ok and evidence_ok
    return {
        "ok": ok,
        "action": "accept" if ok else "flag_for_human_review",
        "json_valid": True,
        "schema_valid": schema_ok,
        "evidence_all_verbatim": evidence_ok,
        "category": parsed.get("category") if isinstance(parsed.get("category"), str) else None,
        "probable_cause": parsed.get("probable_cause") if isinstance(parsed.get("probable_cause"), str) else None,
        "verified_evidence": verified_evidence,
        "dropped_quotes": dropped_quotes,
        "troubleshooting_steps": (
            parsed.get("troubleshooting_steps") if isinstance(parsed.get("troubleshooting_steps"), list) else []
        ),
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify a model diagnosis JSON output against the input log.")
    parser.add_argument("--log", type=str, required=True, help="Original network incident log text")
    parser.add_argument("--output", type=str, required=True, help="Raw LLM output text")
    args = parser.parse_args()

    result = verify_diagnosis_output(args.log, args.output)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
