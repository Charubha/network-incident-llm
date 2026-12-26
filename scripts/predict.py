"""Run single-log incident diagnosis using base model or a versioned QLoRA adapter.

Usage:
    python scripts/predict.py --adapter-path adapters/v1 --log "..."
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from evaluate import generate_with_optional_retry, load_model_and_tokenizer
from prompt_utils import extract_json_object, validate_output_schema


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose a single network incident log.")
    parser.add_argument("--model-name", type=str, default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--adapter-path", type=str, default=None, help="Optional path to versioned QLoRA adapter")
    parser.add_argument("--log", type=str, required=True, help="Raw network incident log text")
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--no-4bit", action="store_true")
    parser.add_argument(
        "--retry-invalid-schema",
        action="store_true",
        help="Retry once with explicit category/schema guidance if output fails validation",
    )
    args = parser.parse_args()

    adapter_dir = (
        str((ROOT_DIR / args.adapter_path).resolve())
        if (args.adapter_path and not Path(args.adapter_path).is_absolute())
        else args.adapter_path
    )

    model, tokenizer = load_model_and_tokenizer(args.model_name, adapter_dir, use_4bit=not args.no_4bit)
    raw_out, latency_ms, retried = generate_with_optional_retry(
        model,
        tokenizer,
        args.log,
        max_new_tokens=args.max_new_tokens,
        retry_invalid_schema=args.retry_invalid_schema,
    )

    parsed, err = extract_json_object(raw_out)
    print(f"Latency: {latency_ms:.1f} ms" + (" (retried once)" if retried else ""))
    if parsed is not None:
        ok, errs = validate_output_schema(parsed)
        print(f"Schema valid: {ok}" + (f" ({errs})" if errs else ""))
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
    else:
        print(f"JSON parse error: {err}")
        print(raw_out)


if __name__ == "__main__":
    main()
