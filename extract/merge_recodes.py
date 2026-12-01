#!/usr/bin/env python3
"""Merge extractor A outputs into one file for ingest.

Precedence per item_id (later passes had the clarified, restated rule):
  1. extract/subagent_out/recode-sit-*.jsonl        (situations 7, 9, 20, 28: every row)
  2. extract/subagent_out/recode-anth-oneshot-*.jsonl and recode-gemini-oneshot*.jsonl
  3. extract/subagent_out/part-*.jsonl              (first pass)
Writes extract/subagent_out/merged-claude.jsonl and reports coverage. Refuses to write if any
input line fails the shape check (one line per item, <=1 pick).
"""
import json, glob, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "extract/subagent_out"
def load(pattern):
    d = {}
    for f in sorted(glob.glob(str(OUT / pattern))):
        for l in open(f):
            if not l.strip(): continue
            r = json.loads(l)
            picks = sum(1 for b in r["brands"] if b.get("picked"))
            assert picks <= 1, f"{f}: {r['item_id']} has {picks} picks"
            d[r["item_id"]] = (r, Path(f).name)
    return d
first = load("part-*.jsonl"); oneshot = {**load("recode-gemini-oneshot*.jsonl"), **load("recode-anth-oneshot-*.jsonl")}; sit = load("recode-sit-*.jsonl")
expected = {json.loads(l)["item_id"] for f in glob.glob(str(ROOT / "extract/slices/part-*.jsonl")) for l in open(f)}
merged, src = {}, collections.Counter()
for i in expected:
    for layer, name in ((sit, "situation re-code"), (oneshot, "one-shot re-code"), (first, "first pass")):
        if i in layer:
            merged[i] = layer[i][0]; src[name] += 1; break
missing = expected - set(merged)
print(f"expected {len(expected)}  merged {len(merged)}  missing {len(missing)}  sources {dict(src)}")
if missing: sys.exit("missing items: " + ", ".join(sorted(missing)[:10]))
with open(OUT / "merged-claude.jsonl", "w") as f:
    for i in sorted(merged): f.write(json.dumps({"item_id": i, "brands": merged[i]["brands"]}) + "\n")
print("wrote", OUT / "merged-claude.jsonl")
