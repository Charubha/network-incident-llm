"""Publish a versioned QLoRA adapter directory to Hugging Face Hub.

Reads auth from HF_TOKEN environment variable or cached `hf auth login`.
Supports --dry-run to inspect exact files and sizes before uploading.

Usage:
    # Preview what will be uploaded (no login or upload needed):
    python scripts/publish_adapter.py --adapter-path adapters/v1 --repo-id Charubha/qwen2.5-1.5b-network-incident-qlora-v1 --dry-run

    # Upload after running `pip install huggingface_hub` and setting HF_TOKEN (or `hf auth login`):
    python scripts/publish_adapter.py --adapter-path adapters/v1 --repo-id Charubha/qwen2.5-1.5b-network-incident-qlora-v1
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

REQUIRED_FILES = (
    "adapter_config.json",
    "adapter_model.safetensors",
    "README.md",
    "run_metadata.json",
)


def inspect_adapter_dir(adapter_dir: Path) -> list[tuple[str, int]]:
    if not adapter_dir.exists() or not adapter_dir.is_dir():
        raise FileNotFoundError(f"Adapter directory not found: {adapter_dir}")

    missing = [name for name in REQUIRED_FILES if not (adapter_dir / name).exists()]
    if missing:
        raise FileNotFoundError(f"Missing required adapter files in {adapter_dir}: {', '.join(missing)}")

    files = sorted(p for p in adapter_dir.iterdir() if p.is_file())
    return [(p.name, p.stat().st_size) for p in files]


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload a versioned QLoRA adapter to Hugging Face Hub.")
    parser.add_argument("--adapter-path", type=str, default="adapters/v1")
    parser.add_argument("--repo-id", type=str, required=True, help="e.g. Charubha/qwen2.5-1.5b-network-incident-qlora-v1")
    parser.add_argument("--private", action="store_true", help="Create/keep the Hub repo private")
    parser.add_argument("--commit-message", type=str, default=None)
    parser.add_argument("--dry-run", action="store_true", help="Validate and list files without uploading")
    args = parser.parse_args()

    adapter_dir = Path(args.adapter_path) if Path(args.adapter_path).is_absolute() else (ROOT_DIR / args.adapter_path)
    files = inspect_adapter_dir(adapter_dir)
    total_mb = sum(size for _, size in files) / (1024 * 1024)

    print(f"Adapter directory: {adapter_dir}")
    print(f"Target HF repo   : {args.repo_id} (private={args.private})")
    print("Files to upload:")
    for name, size in files:
        print(f"  - {name:30s} {size / (1024 * 1024):6.2f} MB")
    print(f"Total size       : {total_mb:.2f} MB")

    if args.dry_run:
        print("\n[dry-run] Validation passed. No files were uploaded.")
        return

    try:
        from huggingface_hub import HfApi
    except ImportError as exc:
        print("\nInstall huggingface_hub first: pip install huggingface_hub", file=sys.stderr)
        raise SystemExit(1) from exc

    token = os.environ.get("HF_TOKEN")
    api = HfApi(token=token)
    api.create_repo(repo_id=args.repo_id, repo_type="model", private=args.private, exist_ok=True)

    commit_msg = args.commit_message or f"Upload {adapter_dir.name} QLoRA adapter and model card"
    api.upload_folder(
        folder_path=str(adapter_dir),
        repo_id=args.repo_id,
        repo_type="model",
        commit_message=commit_msg,
    )
    print(f"\nUploaded successfully: https://huggingface.co/{args.repo_id}")


if __name__ == "__main__":
    main()
