"""Lightweight stdlib unit tests for prompts, metrics, and artifact integrity.

Run:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from metrics import classification_metrics, evaluate_predictions, percentile
from prompt_utils import (
    CATEGORIES,
    SYSTEM_PROMPT,
    build_messages,
    build_target_json,
    extract_json_object,
    validate_output_schema,
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PromptUtilsTests(unittest.TestCase):
    def test_extract_json_plain_and_fenced(self) -> None:
        raw = '{"category": "dns_failure", "probable_cause": "c", "evidence": ["e"], "troubleshooting_steps": ["s"]}'
        parsed, err = extract_json_object(raw)
        self.assertIsNone(err)
        self.assertEqual(parsed["category"], "dns_failure")

        fenced = f"Here is the diagnosis:\n```json\n{raw}\n```"
        parsed2, err2 = extract_json_object(fenced)
        self.assertIsNone(err2)
        self.assertEqual(parsed2, parsed)

    def test_extract_json_errors(self) -> None:
        obj, err = extract_json_object("   ")
        self.assertIsNone(obj)
        self.assertEqual(err, "empty_output")

        obj, err = extract_json_object("no braces here")
        self.assertIsNone(obj)
        self.assertEqual(err, "no_json_object_found")

        obj, err = extract_json_object("{bad json}")
        self.assertIsNone(obj)
        self.assertTrue(err.startswith("json_decode_error"))

    def test_validate_output_schema(self) -> None:
        valid = {
            "category": "routing_or_bgp",
            "probable_cause": "Peer withdrew prefix.",
            "evidence": ["UPDATE withdraw"],
            "troubleshooting_steps": ["Check neighbor policy."],
        }
        ok, errs = validate_output_schema(valid)
        self.assertTrue(ok)
        self.assertEqual(errs, [])

        bad = dict(valid, category="tls_failure")
        ok, errs = validate_output_schema(bad)
        self.assertFalse(ok)
        self.assertTrue(any(e.startswith("invalid_category") for e in errs))

        missing = {"category": "dns_failure"}
        ok, errs = validate_output_schema(missing)
        self.assertFalse(ok)
        self.assertEqual(len(errs), 3)

    def test_build_messages_and_target(self) -> None:
        rec = {
            "category": "firewall_or_acl",
            "probable_cause": "ACL denied TCP 443.",
            "evidence": ["DENY tcp 443"],
            "troubleshooting_steps": ["Inspect ACL rule order."],
        }
        msgs = build_messages("ERR DENY tcp 443", rec)
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "assistant"])
        self.assertEqual(msgs[2]["content"], build_target_json(rec))


class MetricsTests(unittest.TestCase):
    def test_percentile(self) -> None:
        self.assertEqual(percentile([], 50), 0.0)
        self.assertEqual(percentile([42.0], 95), 42.0)
        self.assertEqual(percentile([10.0, 20.0, 30.0, 40.0], 50), 25.0)
        self.assertAlmostEqual(percentile([0.0, 100.0], 95), 95.0)

    def test_classification_metrics_perfect(self) -> None:
        m = classification_metrics(CATEGORIES, CATEGORIES)
        self.assertEqual(m["accuracy"], 1.0)
        self.assertEqual(m["macro_f1"], 1.0)
        self.assertEqual(m["correct"], len(CATEGORIES))

    def test_evaluate_predictions_json_and_verbatim(self) -> None:
        records = [
            {
                "id": "T-1",
                "log": "dns lookup SERVFAIL for api.internal",
                "gold_category": "dns_failure",
                "is_ambiguous": False,
                "raw_output": json.dumps({
                    "category": "dns_failure",
                    "probable_cause": "DNS resolver returned SERVFAIL.",
                    "evidence": ["SERVFAIL for api.internal"],
                    "troubleshooting_steps": ["Check upstream DNS."],
                }),
                "latency_ms": 100.0,
            },
            {
                "id": "T-2",
                "log": "link eth0 down no carrier",
                "gold_category": "link_or_interface",
                "is_ambiguous": True,
                "raw_output": json.dumps({
                    "category": "tls_failure",
                    "probable_cause": "Bad guess.",
                    "evidence": ["hallucinated quote"],
                    "troubleshooting_steps": ["Check cert."],
                }),
                "latency_ms": 200.0,
            },
        ]
        res = evaluate_predictions(records)
        self.assertEqual(res["num_examples"], 2)
        self.assertEqual(res["overall"]["accuracy"], 0.5)
        self.assertEqual(res["structured_output"]["json_valid_rate"], 1.0)
        self.assertEqual(res["structured_output"]["schema_valid_rate"], 0.5)
        self.assertEqual(res["structured_output"]["verbatim_quote_rate"], 0.5)
        self.assertEqual(res["structured_output"]["all_evidence_verbatim_rate"], 0.5)
        self.assertEqual(res["latency_ms"]["p50_ms"], 150.0)


class ManifestAndArtifactIntegrityTests(unittest.TestCase):
    def test_sft_manifest_hashes_match_files_and_lf(self) -> None:
        manifest_path = ROOT_DIR / "data" / "sft" / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(
            manifest["system_prompt_sha256"],
            hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        )
        for split, info in manifest["splits"].items():
            sft_path = ROOT_DIR / info["sft_file"]
            self.assertNotIn(b"\r\n", sft_path.read_bytes(), f"{split} JSONL should use LF endings")
            self.assertEqual(_sha256_file(sft_path), info["sft_sha256"])

    def test_qlora_v1_metadata_matches_manifest(self) -> None:
        manifest = json.loads((ROOT_DIR / "data" / "sft" / "manifest.json").read_text(encoding="utf-8"))
        meta = json.loads((ROOT_DIR / "adapters" / "v1" / "run_metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["dataset_manifest_sha256"]["train"], manifest["splits"]["train"]["sft_sha256"])
        self.assertEqual(meta["dataset_manifest_sha256"]["val"], manifest["splits"]["val"]["sft_sha256"])
        self.assertEqual(meta["dataset_manifest_sha256"]["system_prompt"], manifest["system_prompt_sha256"])


if __name__ == "__main__":
    unittest.main()
