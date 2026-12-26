"""Prepare instruction-tuning (SFT) JSONL files and a reproducible manifest.

Reads:
  - data/train.json
  - data/val.json
  - data/test.json

Writes:
  - data/sft/train.jsonl
  - data/sft/val.jsonl
  - data/sft/test.jsonl
  - data/sft/manifest.json   (SHA-256 hashes, counts, and prompt hash)
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DATA_DIR = ROOT_DIR / "data"
SFT_DIR = DATA_DIR / "sft"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prompt_utils import CATEGORIES, SYSTEM_PROMPT, build_messages, build_target_json, build_user_prompt


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def convert_split(split: str) -> dict:
    src_path = DATA_DIR / f"{split}.json"
    if not src_path.exists():
        raise FileNotFoundError(f"Missing input split: {src_path}")

    rows = json.loads(src_path.read_text(encoding="utf-8"))
    out_path = SFT_DIR / f"{split}.jsonl"
    cat_counts: Counter[str] = Counter()
    amb_count = 0

    with out_path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            if row["category"] not in CATEGORIES:
                raise ValueError(f"Unknown category in {row['id']}: {row['category']}")
            for quote in row["evidence"]:
                if quote not in row["log"]:
                    raise ValueError(f"Evidence not verbatim in {row['id']}: {quote!r}")

            cat_counts[row["category"]] += 1
            amb_count += int(bool(row.get("is_ambiguous", False)))

            item = {
                "id": row["id"],
                "split": split,
                "category": row["category"],
                "is_ambiguous": bool(row.get("is_ambiguous", False)),
                "log": row["log"],
                "system": SYSTEM_PROMPT,
                "user": build_user_prompt(row["log"]),
                "target_json": build_target_json(row),
                "messages": build_messages(row["log"], row),
            }
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    return {
        "source_file": str(src_path.relative_to(ROOT_DIR)).replace("\\", "/"),
        "source_sha256": sha256_file(src_path),
        "sft_file": str(out_path.relative_to(ROOT_DIR)).replace("\\", "/"),
        "sft_sha256": sha256_file(out_path),
        "num_examples": len(rows),
        "num_ambiguous": amb_count,
        "category_counts": {cat: cat_counts[cat] for cat in CATEGORIES},
    }


def main() -> None:
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "system_prompt_sha256": sha256_text(SYSTEM_PROMPT),
        "categories": CATEGORIES,
        "splits": {},
    }

    print("=== Preparing Instruction-Tuning (SFT) JSONL Data ===")
    for split in ("train", "val", "test"):
        info = convert_split(split)
        manifest["splits"][split] = info
        print(
            f"  [{split:5s}] {info['num_examples']:3d} rows "
            f"({info['num_ambiguous']:2d} ambiguous) -> {info['sft_file']} "
            f"(sha256={info['sft_sha256'][:12]}...)"
        )

    manifest_path = SFT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Saved manifest: data/sft/manifest.json")


if __name__ == "__main__":
    main()
