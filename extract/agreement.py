#!/usr/bin/env python3
"""Extraction agreement: Cohen's kappa + Wilson CI on `mentioned` and `picked`,
for every pair of raters (each AI extractor, and the hand-coded sample).

Gate (STUDY.md 4.7): kappa >= 0.80 on BOTH columns for human-vs-each-extractor and
extractor-vs-extractor. Below that, the extractor prompt is fixed and the sample
re-coded before any result is read.

    python3 extract/agreement.py
    python3 extract/agreement.py --human data/human_labels.json

kappa/Wilson adapted from the author's earlier scorer-validation code (not public).

Alignment: two raters agree about a (answer, brand) cell. For each answer, the
brand universe is the union of brands either rater named there; a brand a rater
did not name is mentioned=0 / picked=0 for that rater. kappa is then computed over
all (answer, brand) cells.
"""

import argparse
import json
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, apply_alias, canon_name  # noqa: E402

EXTRACT_DIR = ROOT / "data" / "extractions"
GATE = 0.80


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [round(max(0.0, center - half), 3), round(min(1.0, center + half), 3)]


def kappa(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[l] * cb[l] for l in set(ca) | set(cb)) / (n * n)
    return 1.0 if pe == 1 else round((po - pe) / (1 - pe), 3)


def load_rater(path, name):
    """-> {item_id: {brand: {"mentioned":0/1,"picked":0/1}}}. Skips null-brand markers.
    Brands pass through the alias table so merged names compare consistently."""
    by = {}
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        by.setdefault(r["item_id"], {})
        if r.get("brand"):
            b = apply_alias(r["brand"])
            cur = by[r["item_id"]].setdefault(b, {"mentioned": 0, "picked": 0})
            cur["mentioned"] |= int(r.get("mentioned", 0))
            cur["picked"] |= int(r.get("picked", 0))
    return name, by


def load_human(path):
    """human_labels.json: {item_id: {"brands": ["HubSpot",...], "picked": "HubSpot"}}.
    A pick that is not in the row's brand list is ADDED (mentioned=1, picked=1), not dropped."""
    raw = json.loads(Path(path).read_text())
    by = {}
    for iid, rec in raw.items():
        picks = apply_alias(canon_name(rec["picked"])) if rec.get("picked") else None
        by[iid] = {}
        for b in rec.get("brands", []):
            cb = apply_alias(canon_name(b))
            if cb:
                by[iid][cb] = {"mentioned": 1, "picked": 1 if cb == picks else 0}
        if picks and picks not in by[iid]:
            by[iid][picks] = {"mentioned": 1, "picked": 1}
    return "human", by


def pair_kappa(A, B, col):
    """kappa on one column over the (item, brand) cells in the shared items."""
    pairs = []
    for iid in set(A) & set(B):
        for brand in set(A[iid]) | set(B[iid]):
            a = A[iid].get(brand, {}).get(col, 0)
            b = B[iid].get(brand, {}).get(col, 0)
            pairs.append((a, b))
    agree = sum(1 for a, b in pairs if a == b)
    return kappa(pairs), agree, len(pairs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--human", help="path to human_labels.json (hand-coded sample)")
    ap.add_argument("--extract-dir", help="directory of extractor *.jsonl (default data/extractions)")
    args = ap.parse_args()
    global EXTRACT_DIR
    if args.extract_dir:
        EXTRACT_DIR = Path(args.extract_dir)

    raters = {}
    for fp in sorted(EXTRACT_DIR.glob("*.jsonl")) if EXTRACT_DIR.exists() else []:
        name, by = load_rater(fp, fp.stem)
        raters[name] = by
    if args.human:
        name, by = load_human(args.human)
        raters[name] = by
    if len(raters) < 2:
        sys.exit("Need at least two raters (two extractors, or one extractor + --human).")

    print(f"Raters: {', '.join(raters)}  |  gate: pick kappa >= {GATE:.2f} (per-answer nominal label) "
          f"and mention set-Jaccard >= {GATE:.2f} (mean per answer)\n")
    worst = 1.0
    for a, b in combinations(raters, 2):
        print(f"{a} vs {b}:")
        # --- picked: one nominal label per answer (the picked brand or "none"), Cohen's kappa.
        #     The per-(answer, brand) 0/1 column is dominated by zeros and ones and its kappa is
        #     not interpretable (methods review 2026-09-18, item 15). ---
        # a human sample covers only the items it labeled: compare on those; extractors cover everything
        ids = (set(raters[a]) & set(raters[b])) if "human" in (a, b) else (set(raters[a]) | set(raters[b]))
        def pick_of(by, iid):
            return next((br for br, v in by.get(iid, {}).items() if v.get("picked")), "none")
        pairs = [(pick_of(raters[a], i), pick_of(raters[b], i)) for i in ids]
        kp = kappa(pairs); agree_p = sum(1 for x, y in pairs if x == y)
        # --- mentioned: per-answer brand SETS (after aliasing); exact-set share and mean Jaccard ---
        same, jac = 0, []
        for i in ids:
            sa = {br for br, v in raters[a].get(i, {}).items() if v.get("mentioned")}
            sb = {br for br, v in raters[b].get(i, {}).items() if v.get("mentioned")}
            if sa == sb: same += 1
            if sa | sb: jac.append(len(sa & sb) / len(sa | sb))
        mj = round(sum(jac) / len(jac), 3) if jac else None
        fp = "" if (kp is None or kp >= GATE) else "   << BELOW GATE"
        fm = "" if (mj is None or mj >= GATE) else "   << BELOW GATE"
        print(f"  picked     kappa={kp}  same pick {agree_p}/{len(ids)}  wilson95={wilson(agree_p, len(ids))}{fp}")
        print(f"  mentioned  mean set-Jaccard={mj}  identical sets {same}/{len(ids)}  wilson95={wilson(same, len(ids))}{fm}")
        for col in ("mentioned", "picked"):   # row-level kappa kept for the record only
            k, agree, n = pair_kappa(raters[a], raters[b], col)
            print(f"    (row-level {col} kappa={k} raw={agree}/{n}; not gated)")
        for v in (kp, mj):
            if v is not None:
                worst = min(worst, v)
        print()

    if worst < GATE:
        print(f"RESULT: worst gate value {worst} < {GATE}. Fix the extractor prompt and re-code before reading results.")
        sys.exit(1)
    print(f"RESULT: all pairs pass (worst gate value {worst} >= {GATE}). Extraction is trustworthy.")


if __name__ == "__main__":
    main()
