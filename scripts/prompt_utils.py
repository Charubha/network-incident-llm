"""Shared prompt, schema, and JSON-parsing helpers.

Single source of truth used by prepare_sft.py, train_qlora.py, evaluate.py,
and predict.py so training and inference prompts never drift out of sync.
"""

from __future__ import annotations

import json
import re
from typing import Any

CATEGORIES = [
    "dns_failure",
    "routing_or_bgp",
    "firewall_or_acl",
    "link_or_interface",
    "dhcp_or_ip_conflict",
]

REQUIRED_OUTPUT_KEYS = (
    "category",
    "probable_cause",
    "evidence",
    "troubleshooting_steps",
)

SYSTEM_PROMPT = (
    "You are a senior network reliability engineer. "
    "Given a single network incident log or engineer note, diagnose the root cause "
    "strictly from the evidence inside the log.\n"
    "Respond ONLY with a valid JSON object containing exactly these keys:\n"
    '- "category": one of ["dns_failure", "routing_or_bgp", "firewall_or_acl", '
    '"link_or_interface", "dhcp_or_ip_conflict"]\n'
    '- "probable_cause": concise one-sentence root-cause diagnosis\n'
    '- "evidence": non-empty list of exact quotes copied verbatim from the input log\n'
    '- "troubleshooting_steps": non-empty list of ordered troubleshooting actions\n'
    "Do not include markdown fences or extra commentary outside the JSON object."
)


def build_user_prompt(log_text: str) -> str:
    return f"Diagnose the following network incident log and return only valid JSON:\n\n{log_text.strip()}"


def build_target_json(record: dict[str, Any]) -> str:
    target = {
        "category": record["category"],
        "probable_cause": record["probable_cause"],
        "evidence": record["evidence"],
        "troubleshooting_steps": record["troubleshooting_steps"],
    }
    return json.dumps(target, ensure_ascii=False)


def build_category_retry_prompt(log_text: str, bad_output: str, errors: list[str]) -> str:
    allowed = ", ".join(f'"{c}"' for c in CATEGORIES)
    err_summary = "; ".join(errors) if errors else "invalid_json"
    return (
        f"Your previous response failed schema validation ({err_summary}).\n"
        f"Previous output:\n{bad_output.strip()}\n\n"
        f"Re-diagnose the incident log below and respond ONLY with a valid JSON object using "
        f'exactly keys "category", "probable_cause", "evidence", "troubleshooting_steps". '
        f'"category" MUST be one of [{allowed}]. '
        f'"evidence" MUST contain exact quotes copied verbatim from the log.\n\n'
        f"{log_text.strip()}"
    )


def build_messages(log_text: str, record: dict[str, Any] | None = None) -> list[dict[str, str]]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(log_text)},
    ]
    if record is not None:
        messages.append({"role": "assistant", "content": build_target_json(record)})
    return messages


def extract_json_object(raw_text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Parse a JSON object from model output, tolerating fenced code blocks.

    Returns (parsed_dict, error_message).
    """
    text = raw_text.strip()
    if not text:
        return None, "empty_output"

    # Strip optional ```json ... ``` wrapper
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        candidate = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            return None, "no_json_object_found"
        candidate = text[start : end + 1]

    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError as exc:
        return None, f"json_decode_error: {exc.msg}"

    if not isinstance(obj, dict):
        return None, "json_not_object"
    return obj, None


def validate_output_schema(obj: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verify required keys, types, and allowed category label."""
    errors: list[str] = []
    for key in REQUIRED_OUTPUT_KEYS:
        if key not in obj:
            errors.append(f"missing_key:{key}")

    if "category" in obj:
        if not isinstance(obj["category"], str) or obj["category"] not in CATEGORIES:
            errors.append(f"invalid_category:{obj.get('category')!r}")

    if "probable_cause" in obj:
        if not isinstance(obj["probable_cause"], str) or not obj["probable_cause"].strip():
            errors.append("invalid_probable_cause")

    if "evidence" in obj:
        ev = obj["evidence"]
        if not isinstance(ev, list) or not ev or not all(isinstance(x, str) and x.strip() for x in ev):
            errors.append("invalid_evidence")

    if "troubleshooting_steps" in obj:
        steps = obj["troubleshooting_steps"]
        if not isinstance(steps, list) or not steps or not all(isinstance(x, str) and x.strip() for x in steps):
            errors.append("invalid_troubleshooting_steps")

    return len(errors) == 0, errors
