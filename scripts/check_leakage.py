"""Strict data-leakage and schema checker for train / val / test splits.

Uses only the Python 3.13 standard library. Does NOT modify any data.
Exits with status code 1 if ANY check fails.

Checks performed:
  1. JSON schema validation + verbatim evidence quote verification
  2. Exact duplicate logs (raw normalized & entity-masked) within & across splits
  3. Metadata overlap (id, template_id, scenario_group) across splits
  4. Entity-pool overlap (hostnames, domains, sites, /16 IP prefixes) across splits
  5. Near-duplicate similarity across splits (strict thresholds):
       - Token-set Jaccard (masked content tokens)     < 0.45
       - Word 3-gram shingle Jaccard (masked text)     < 0.25
       - TF-IDF cosine similarity (masked tokens)      < 0.45
  6. Shared 6-word template phrases (masked text, <= 1 placeholder) across splits
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

ALLOWED_CATEGORIES = {
    "dns_failure",
    "routing_or_bgp",
    "firewall_or_acl",
    "link_or_interface",
    "dhcp_or_ip_conflict",
}

REQUIRED_FIELDS = {
    "id",
    "split",
    "log",
    "category",
    "probable_cause",
    "evidence",
    "troubleshooting_steps",
    "scenario_group",
    "template_id",
    "is_ambiguous",
}

# Strict thresholds (do NOT weaken just to make bad splits pass!)
MAX_TOKEN_JACCARD = 0.45
MAX_SHINGLE3_JACCARD = 0.25
MAX_TFIDF_COSINE = 0.45
PHRASE_NGRAM_LEN = 6

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from",
    "in", "into", "is", "it", "no", "not", "of", "on", "or", "that", "the",
    "then", "this", "to", "was", "were", "while", "with",
}

PLACEHOLDERS = {"ts", "ip", "mac", "num", "fqdn", "host", "iface", "asn", "id"}

# Known regex patterns to mask variable entities so templates cannot hide behind new IPs/dates
RE_TS = re.compile(r"\b20\d{2}-\d{2}-\d{2}[tT]\d{2}:\d{2}:\d{2}[zZ]\b")
RE_MAC = re.compile(r"\b[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}\b")
RE_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?:/\d{1,2})?\b")
RE_FQDN = re.compile(r"\b[a-z0-9-]+\.[a-z0-9-]+\.example\b", re.IGNORECASE)
RE_DOMAIN = re.compile(r"\b[a-z0-9-]+\.example\b", re.IGNORECASE)
RE_HOST = re.compile(r"\b(?:atl|ord|sfo|iad|dfw|sea|bos|mia|den|phx|slc|mke|clt)-[a-z]+-\d{2}\b", re.IGNORECASE)
RE_IFACE = re.compile(
    r"\b(?:eth\d|ens\d|enp\ds\d|em\d|eno\d|lan\d|"
    r"ge-\d/\d/\d|xe-\d/\d/\d|et-\d/\d/\d|Gi\d/\d/\d|"
    r"Hu\d/\d/\d/\d|TenGig\d/\d/\d)\b"
)
RE_ASN = re.compile(r"\bAS\d{4,6}\b")
RE_TICKET = re.compile(r"\b(?:TR|VA|TE)-\d{4,6}\b")
RE_NUM = re.compile(r"\b-?\d+(?:\.\d+)?\b")
RE_WORD = re.compile(r"[a-zA-Z][a-zA-Z0-9_/-]*")


def mask_log(text: str) -> str:
    s = RE_TS.sub(" <TS> ", text)
    s = RE_MAC.sub(" <MAC> ", s)
    s = RE_IP.sub(" <IP> ", s)
    s = RE_FQDN.sub(" <FQDN> ", s)
    s = RE_DOMAIN.sub(" <FQDN> ", s)
    s = RE_HOST.sub(" <HOST> ", s)
    s = RE_IFACE.sub(" <IFACE> ", s)
    s = RE_ASN.sub(" <ASN> ", s)
    s = RE_TICKET.sub(" <ID> ", s)
    s = RE_NUM.sub(" <NUM> ", s)
    return re.sub(r"\s+", " ", s.lower()).strip()


def tokenize_all(masked: str) -> list[str]:
    return [t.lower().strip("<>") for t in re.findall(r"<[a-z]+>|[a-z][a-z0-9_/-]*", masked)]


def tokenize_content(masked: str) -> list[str]:
    return [
        t for t in tokenize_all(masked)
        if t not in STOPWORDS and t not in PLACEHOLDERS and len(t) > 1
    ]


def extract_entities(text: str) -> dict[str, set[str]]:
    hosts = set(m.lower() for m in RE_HOST.findall(text))
    domains = set(m.lower() for m in RE_DOMAIN.findall(text))
    sites = {h.split("-")[0] for h in hosts}
    ip16 = set()
    for ip in RE_IP.findall(text):
        bare = ip.split("/")[0]
        parts = bare.split(".")
        if len(parts) == 4 and parts[0] in {"10", "172"}:
            ip16.add(f"{parts[0]}.{parts[1]}")
    return {"hosts": hosts, "domains": domains, "sites": sites, "ip16": ip16}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def shingles(tokens: list[str], k: int) -> set[tuple[str, ...]]:
    if len(tokens) < k:
        return set()
    return {tuple(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def build_tfidf(docs: list[list[str]]) -> list[dict[str, float]]:
    df: Counter[str] = Counter()
    for tokens in docs:
        df.update(set(tokens))
    n = len(docs)
    vectors: list[dict[str, float]] = []
    for tokens in docs:
        tf = Counter(tokens)
        vec: dict[str, float] = {}
        norm_sq = 0.0
        for term, cnt in tf.items():
            idf = math.log((n + 1) / (df[term] + 1)) + 1.0
            w = (1.0 + math.log(cnt)) * idf
            vec[term] = w
            norm_sq += w * w
        norm = math.sqrt(norm_sq) or 1.0
        for term in vec:
            vec[term] /= norm
        vectors.append(vec)
    return vectors


def cosine_sparse(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b[k] for k, v in a.items() if k in b)


def main() -> None:
    splits: dict[str, list[dict]] = {}
    failures: list[str] = []

    print("=== Strict Leakage & Quality Check ===")
    for name in ("train", "val", "test"):
        path = DATA_DIR / f"{name}.json"
        if not path.exists():
            print(f"[FAIL] Missing file: {path}")
            sys.exit(1)
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list) or not data:
            print(f"[FAIL] {path} must be a non-empty JSON array")
            sys.exit(1)
        splits[name] = data
        print(f"Loaded {name:5s}: {len(data)} records")

    # 1. Schema & verbatim evidence validation
    print("\n1. Schema & Verbatim Evidence Check")
    schema_errors = 0
    for name, rows in splits.items():
        for i, row in enumerate(rows):
            missing = REQUIRED_FIELDS - set(row.keys())
            if missing:
                failures.append(f"Schema error in {name}[{i}]: missing {sorted(missing)}")
                schema_errors += 1
                continue
            if row["split"] != name:
                failures.append(f"Split mismatch in {row['id']}: {row['split']} != {name}")
                schema_errors += 1
            if row["category"] not in ALLOWED_CATEGORIES:
                failures.append(f"Bad category in {row['id']}: {row['category']}")
                schema_errors += 1
            if not isinstance(row["evidence"], list) or not row["evidence"]:
                failures.append(f"Empty evidence in {row['id']}")
                schema_errors += 1
            else:
                for ev in row["evidence"]:
                    if not isinstance(ev, str) or ev not in row["log"]:
                        failures.append(f"Evidence quote not verbatim in {row['id']}: {ev!r}")
                        schema_errors += 1
            if not isinstance(row["troubleshooting_steps"], list) or not row["troubleshooting_steps"]:
                failures.append(f"Empty troubleshooting_steps in {row['id']}")
                schema_errors += 1
    print(f"   {'PASS' if schema_errors == 0 else 'FAIL'} ({schema_errors} errors)")

    # 2. Within-split exact duplicates
    print("\n2. Within-Split Exact Duplicate Check")
    within_dups = 0
    for name, rows in splits.items():
        seen = set()
        for r in rows:
            k = re.sub(r"\s+", " ", r["log"].strip().lower())
            if k in seen:
                within_dups += 1
                failures.append(f"Within-split duplicate in {name}: {r['id']}")
            seen.add(k)
    print(f"   {'PASS' if within_dups == 0 else 'FAIL'} ({within_dups} duplicates)")

    # Precompute masked forms, tokens, shingles, entities, and TF-IDF
    masked_by_split: dict[str, list[str]] = {}
    all_tokens_by_split: dict[str, list[list[str]]] = {}
    content_tokens_by_split: dict[str, list[list[str]]] = {}
    shingles3_by_split: dict[str, list[set[tuple[str, ...]]]] = {}
    entities_by_split: dict[str, dict[str, set[str]]] = {}

    flat_docs: list[list[str]] = []
    offsets: dict[str, tuple[int, int]] = {}
    for name in ("train", "val", "test"):
        start = len(flat_docs)
        m_list, all_tok_list, c_tok_list, sh_list = [], [], [], []
        ents = {"hosts": set(), "domains": set(), "sites": set(), "ip16": set()}
        for r in splits[name]:
            m = mask_log(r["log"])
            at = tokenize_all(m)
            ct = tokenize_content(m)
            m_list.append(m)
            all_tok_list.append(at)
            c_tok_list.append(ct)
            sh_list.append(shingles(at, 3))
            flat_docs.append(ct)
            e = extract_entities(r["log"])
            for ek in ents:
                ents[ek] |= e[ek]
        masked_by_split[name] = m_list
        all_tokens_by_split[name] = all_tok_list
        content_tokens_by_split[name] = c_tok_list
        shingles3_by_split[name] = sh_list
        entities_by_split[name] = ents
        offsets[name] = (start, len(flat_docs))

    tfidf_all = build_tfidf(flat_docs)
    tfidf_by_split = {name: tfidf_all[s:e] for name, (s, e) in offsets.items()}

    # 3. Cross-split metadata & entity overlap
    print("\n3. Cross-Split Metadata & Entity Pool Overlap")
    meta_errors = 0
    for s1, s2 in combinations(("train", "val", "test"), 2):
        for field in ("id", "template_id", "scenario_group"):
            overlap = {r[field] for r in splits[s1]} & {r[field] for r in splits[s2]}
            if overlap:
                meta_errors += len(overlap)
                failures.append(f"Metadata overlap ({field}) between {s1} & {s2}: {sorted(overlap)[:5]}")
        for ek in ("hosts", "domains", "sites", "ip16"):
            overlap = entities_by_split[s1][ek] & entities_by_split[s2][ek]
            if overlap:
                meta_errors += len(overlap)
                failures.append(f"Entity overlap ({ek}) between {s1} & {s2}: {sorted(overlap)[:5]}")
    print(f"   {'PASS' if meta_errors == 0 else 'FAIL'} ({meta_errors} overlaps)")

    # 4. Cross-split exact, masked-exact, and near-duplicate checks
    print("\n4. Cross-Split Exact & Near-Duplicate Similarity")
    print(f"   Thresholds: token_jaccard < {MAX_TOKEN_JACCARD}, 3-gram_jaccard < {MAX_SHINGLE3_JACCARD}, tfidf_cosine < {MAX_TFIDF_COSINE}")
    cross_exact = 0
    cross_masked_exact = 0
    max_tok_j = 0.0
    max_sh3_j = 0.0
    max_cos = 0.0
    sim_violations = 0
    top_pairs: list[tuple[float, str, str, str, str, float, float]] = []

    for s1, s2 in combinations(("train", "val", "test"), 2):
        norm1 = {re.sub(r"\s+", " ", r["log"].strip().lower()) for r in splits[s1]}
        norm2 = {re.sub(r"\s+", " ", r["log"].strip().lower()) for r in splits[s2]}
        ex = norm1 & norm2
        if ex:
            cross_exact += len(ex)
            failures.append(f"Exact cross-split duplicate logs between {s1} & {s2}: {len(ex)}")

        mex = set(masked_by_split[s1]) & set(masked_by_split[s2])
        if mex:
            cross_masked_exact += len(mex)
            failures.append(f"Masked-exact cross-split duplicates between {s1} & {s2}: {len(mex)}")

        pair_max_cos = 0.0
        pair_max_tok = 0.0
        pair_max_sh3 = 0.0
        for i, r1 in enumerate(splits[s1]):
            t1_set = set(content_tokens_by_split[s1][i])
            sh1 = shingles3_by_split[s1][i]
            v1 = tfidf_by_split[s1][i]
            for j, r2 in enumerate(splits[s2]):
                t2_set = set(content_tokens_by_split[s2][j])
                tok_j = jaccard(t1_set, t2_set)
                sh_j = jaccard(sh1, shingles3_by_split[s2][j])
                cos = cosine_sparse(v1, tfidf_by_split[s2][j])

                pair_max_tok = max(pair_max_tok, tok_j)
                pair_max_sh3 = max(pair_max_sh3, sh_j)
                pair_max_cos = max(pair_max_cos, cos)
                max_tok_j = max(max_tok_j, tok_j)
                max_sh3_j = max(max_sh3_j, sh_j)
                max_cos = max(max_cos, cos)

                if tok_j >= MAX_TOKEN_JACCARD or sh_j >= MAX_SHINGLE3_JACCARD or cos >= MAX_TFIDF_COSINE:
                    sim_violations += 1
                    failures.append(
                        f"Near-dup ({s1}:{r1['id']} [{r1['template_id']}] vs "
                        f"{s2}:{r2['id']} [{r2['template_id']}]): "
                        f"tok_j={tok_j:.3f}, sh3_j={sh_j:.3f}, cos={cos:.3f}"
                    )
                top_pairs.append((cos, s1, f"{r1['id']}({r1['template_id']})", s2, f"{r2['id']}({r2['template_id']})", tok_j, sh_j))

        print(
            f"   {s1:5s} vs {s2:5s}: max_tok_jaccard={pair_max_tok:.3f}, "
            f"max_3gram_jaccard={pair_max_sh3:.3f}, max_tfidf_cos={pair_max_cos:.3f}"
        )

    print(f"   Exact duplicates: {cross_exact} | Masked-exact duplicates: {cross_masked_exact} | Threshold violations: {sim_violations}")

    # 5. Shared long template phrases (6-grams with <= 1 placeholder token)
    print(f"\n5. Cross-Split Shared {PHRASE_NGRAM_LEN}-Word Phrase Check")
    phrase_violations = 0
    for s1, s2 in combinations(("train", "val", "test"), 2):
        def get_phrases(tok_lists: list[list[str]]) -> set[tuple[str, ...]]:
            res: set[tuple[str, ...]] = set()
            for toks in tok_lists:
                for i in range(len(toks) - PHRASE_NGRAM_LEN + 1):
                    ng = tuple(toks[i : i + PHRASE_NGRAM_LEN])
                    ph_cnt = sum(1 for t in ng if t in PLACEHOLDERS)
                    if ph_cnt <= 1:
                        res.add(ng)
            return res

        shared = sorted(get_phrases(all_tokens_by_split[s1]) & get_phrases(all_tokens_by_split[s2]))
        if shared:
            phrase_violations += len(shared)
            for ng in shared[:5]:
                failures.append(f"Shared {PHRASE_NGRAM_LEN}-gram between {s1} & {s2}: {' '.join(ng)!r}")
        print(f"   {s1:5s} vs {s2:5s}: {len(shared)} shared {PHRASE_NGRAM_LEN}-grams")

    # Show top 3 closest cross-split pairs (for honest transparency)
    print("\nClosest cross-split pairs by TF-IDF cosine (top 3):")
    seen_tmpl_pair = set()
    shown = 0
    for cos, s1, id1, s2, id2, tj, sj in sorted(top_pairs, key=lambda x: x[0], reverse=True):
        key = (s1, id1.split("(")[1], s2, id2.split("(")[1])
        if key in seen_tmpl_pair:
            continue
        seen_tmpl_pair.add(key)
        print(f"   - {s1}:{id1} vs {s2}:{id2} -> cos={cos:.3f}, tok_j={tj:.3f}, sh3_j={sj:.3f}")
        shown += 1
        if shown >= 3:
            break

    # Final verdict
    print("\n========================================")
    if failures:
        print(f"RESULT: FAIL ({len(failures)} issues found)")
        for msg in failures[:20]:
            print(f"  - {msg}")
        if len(failures) > 20:
            print(f"  ... and {len(failures) - 20} more issues")
        sys.exit(1)
    else:
        print("RESULT: PASS (all strict leakage & quality checks passed)")
        print(
            f"Headroom summary: max_tok_j={max_tok_j:.3f}/{MAX_TOKEN_JACCARD}, "
            f"max_sh3_j={max_sh3_j:.3f}/{MAX_SHINGLE3_JACCARD}, "
            f"max_cos={max_cos:.3f}/{MAX_TFIDF_COSINE}"
        )


if __name__ == "__main__":
    main()
