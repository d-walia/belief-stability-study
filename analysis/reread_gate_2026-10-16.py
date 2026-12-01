"""Score the one-shot re-read (2026-10-16) against the hand labels: pick kappa per reader, the registered gate statistic.
Hand labels: data/human_labels.json with the one one-shot entry slip confirmed by the blind re-read corrected
(2|d|openai|one_shot|rerun3|turn1 -> Salesforce; DEVIATIONS item 4). Harness check: the same function on the registered
extractions must give the registered one-shot gate (0.783 / 0.695 / 0.837 with the uncorrected labels).
Usage: python3 analysis/reread_gate_2026-10-16.py [stage]   (default gate)"""
import json, sys, collections
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extract")); from common import canon_name, apply_alias  # noqa: E402
NO = "__no_pick__"; READERS = ["claude", "haiku", "fable"]
SLIP = {"2|d|openai|one_shot|rerun3|turn1": "salesforce"}
def canon(b):
    c = canon_name(b) if b else ""; return apply_alias(c) if c else ""
def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n; cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats); return (po - pe) / (1 - pe) if pe < 1 else 1.0
def picks(path):
    p = collections.defaultdict(set); seen = set()
    for l in open(path):
        r = json.loads(l); seen.add(r["item_id"])
        if r.get("picked") and r.get("brand_raw"): p[r["item_id"]].add(canon(r["brand_raw"]))
    return {i: (next(iter(p[i])) if len(p[i]) == 1 else NO) for i in seen}
raw = json.load(open(ROOT / "data/human_labels.json"))
H0 = {k: (canon(v["picked"]) or NO) if isinstance(v.get("picked"), str) else NO for k, v in raw.items()}
H1 = {**H0, **SLIP}
stage = sys.argv[1] if len(sys.argv) > 1 else "gate"
reg = {n: picks(ROOT / f"data/extractions/{n}.jsonl") for n in READERS}
new = {n: picks(ROOT / f"data/reread-2026-10-16/{stage}/{n}.jsonl") for n in READERS} if (ROOT / f"data/reread-2026-10-16/{stage}/claude.jsonl").exists() else None
ids = sorted(i for i in H0 if "|one_shot|" in i and all(i in reg[n] for n in READERS))
out = {"n": len(ids)}
for n in READERS:
    out[n] = {"registered_vs_hand": round(kappa([H0[i] for i in ids], [reg[n].get(i, NO) for i in ids]), 3),
              "registered_vs_hand_slip_fixed": round(kappa([H1[i] for i in ids], [reg[n].get(i, NO) for i in ids]), 3)}
    if new: out[n]["reread_vs_hand_slip_fixed"] = round(kappa([H1[i] for i in ids], [new[n].get(i, NO) for i in ids]), 3)
print(json.dumps(out, indent=1))
if new:
    for n in READERS:
        miss = [(i, H1[i], new[n].get(i, NO)) for i in ids if new[n].get(i, NO) != H1[i]]
        print(f"{n}: {len(miss)} misses after the re-read:", *[f"  {i}: hand={h} reader={p}" for i, h, p in miss], sep="\n")
