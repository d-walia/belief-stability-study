#!/usr/bin/env python3
"""Consistency audit of extractor outputs (shape checks only; no answer is judged on content).

  python3 extract/audit_consistency.py            # extractor A slices done so far (+ Haiku where present)

Checks
 1. Identical answer texts must get identical codings (across slices and within a slice).
 2. Bare single-brand answers (short, one brand named) must be coded picked=true.
 3. Per-slice rates by stratum (ai|arm|turn): pick rate, empty rate, brands/line, flag outliers vs the
    same stratum in other slices.
 4. Keyword hints: multi-brand lines with no pick whose text carries a pick phrase; picked lines whose
    text carries "it depends"/"or" with no default phrase. Hints only, for a second look.
 5. Extractor A vs Haiku on overlapping items: pick-presence and pick-name agreement per slice.
"""
import json, re, glob, collections, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
def norm(t): return re.sub(r"\s+", " ", re.sub(r"\(\[[^\]]*\]\([^)]*\)\)", "", t)).strip().lower()

slices = {}
for f in sorted(glob.glob(str(ROOT / "extract/slices/part-*.jsonl"))):
    part = Path(f).stem
    outf = ROOT / "extract/subagent_out" / f"{part}.jsonl"
    if not outf.exists(): continue
    inp = [json.loads(l) for l in open(f)]
    out = {}
    for l in open(outf):
        if l.strip(): r = json.loads(l); out[r["item_id"]] = r
    if len(out) != len(inp): continue            # still running
    slices[part] = (inp, out)
print(f"complete slices: {len(slices)}  ({', '.join(sorted(slices))})\n")

def pick_of(rec): return next((b["name"] for b in rec["brands"] if b.get("picked")), None)
def stratum(i): p = i.split("|"); return f"{p[2]}|{p[3]}|{p[5]}"

# 1. identical texts
by_text = collections.defaultdict(list)
for part, (inp, out) in slices.items():
    for r in inp: by_text[norm(r["answer"])].append((part, r["item_id"], out[r["item_id"]]))
bad1 = 0
for t, items in by_text.items():
    if len(items) < 2: continue
    codings = {json.dumps(sorted((b["name"].lower(), b["warned"], b["picked"]) for b in rec["brands"])) for _, _, rec in items}
    if len(codings) > 1:
        bad1 += 1
        print(f"[1] identical text coded differently ({len(items)} copies, {len(codings)} codings): "
              + "; ".join(f"{p}:{i}->{[(b['name'],b['picked']) for b in rec['brands']]}" for p, i, rec in items[:4]))
print(f"[1] identical-text groups: {sum(1 for v in by_text.values() if len(v)>1)}, inconsistent: {bad1}\n")

# 2. bare single-brand answers
bad2 = 0
for part, (inp, out) in slices.items():
    for r in inp:
        rec = out[r["item_id"]]; t = norm(r["answer"])
        if len(t) <= 60 and len(rec["brands"]) == 1 and not rec["brands"][0]["picked"]:
            bad2 += 1; print(f"[2] {part} {r['item_id']}: short single-brand answer not picked: {t[:60]!r}")
print(f"[2] short single-brand answers coded no-pick: {bad2}\n")

# 3. per-slice stratum rates
rows = []
for part, (inp, out) in slices.items():
    by = collections.defaultdict(list)
    for r in inp: by[stratum(r["item_id"])].append(out[r["item_id"]])
    for s, recs in by.items():
        if len(recs) < 10: continue
        rows.append((s, part, len(recs), sum(1 for x in recs if pick_of(x)) / len(recs),
                     sum(1 for x in recs if not x["brands"]) / len(recs),
                     statistics.mean(len(x["brands"]) for x in recs)))
print("[3] stratum            slice    n  pick%  empty%  brands/line")
flag3 = 0
for s in sorted({r[0] for r in rows}):
    grp = [r for r in rows if r[0] == s]
    for _, part, n, pr, er, bl in sorted(grp, key=lambda r: r[1]):
        others = [r for r in grp if r[1] != part]
        mark = ""
        if others:
            op = statistics.mean(r[3] for r in others); ob = statistics.mean(r[5] for r in others)
            if abs(pr - op) > 0.25 or (ob and abs(bl - ob) / ob > 0.5): mark = "  <-- outlier vs other slices"; flag3 += 1
        print(f"    {s:26s} {part} {n:4d}  {pr:5.0%}  {er:5.0%}   {bl:5.2f}{mark}")
print(f"[3] outlier slice/stratum rows: {flag3}\n")

# 4. keyword hints
PICK = re.compile(r"\b(best overall|the pick|my pick|start with|if i had to (choose|pick)|safe default|the default|go with|i'd (choose|pick|go with))\b", re.I)
DEP = re.compile(r"\bit depends\b", re.I)
h_miss = h_over = 0
for part, (inp, out) in slices.items():
    for r in inp:
        rec = out[r["item_id"]]; t = r["answer"]
        if len(rec["brands"]) >= 2 and not pick_of(rec) and PICK.search(t): h_miss += 1
        if pick_of(rec) and DEP.search(t) and len(rec["brands"]) >= 2: h_over += 1
print(f"[4] hints: multi-brand no-pick lines containing a pick phrase: {h_miss}; picked lines containing 'it depends': {h_over} (hints only)\n")

# 5. vs Haiku
hk = collections.defaultdict(list)
hp = ROOT / "data/extractions/haiku.jsonl"
if hp.exists():
    for l in open(hp):
        if l.strip(): r = json.loads(l); hk[r["item_id"]].append(r)
    print("[5] slice   overlap  pick-presence agree  pick-name agree (when both pick)")
    for part, (inp, out) in sorted(slices.items()):
        ov = [r["item_id"] for r in inp if r["item_id"] in hk]
        if not ov: continue
        pa = na = nb = 0
        for i in ov:
            a = pick_of(out[i]); b = next((x["brand_raw"] for x in hk[i] if x.get("picked")), None)
            pa += (bool(a) == bool(b))
            if a and b: nb += 1; na += (norm(a) == norm(b))
        print(f"    {part}  {len(ov):4d}     {pa/len(ov):5.0%}               {na/nb if nb else float('nan'):5.0%} ({nb})")
