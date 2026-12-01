"""Shortlist null for alpha (2026-10-12, post-hoc, second audit).

Each assistant picks among only a few brands per situation. Null: every real pick is moved to a brand drawn uniformly
from that assistant's shortlist for the situation (every brand it picked there in any arm), so the assistant narrows to
the same shortlist but favours no brand within it. Alpha as in audit_2026-10-11.py (units = situations, raters = the
15 askings, majority labels, entered answers). Output: data/analysis/posthoc/audit_shortlist_alpha_2026-10-12.json
"""
import json, random, collections, sys
from pathlib import Path
import krippendorff, numpy as np

ROOT = Path(__file__).resolve().parents[1]
NO_PICK = "__no_pick__"; AIS = ["openai", "gemini", "anthropic"]; REPS = 20
def vote(d):
    c = collections.Counter(d.values()); top = [k for k, x in c.items() if x == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d.get("claude") in top else sorted(top)[0])
cells = [json.loads(l) for l in open(ROOT / "data/analysis/cells.jsonl")]
by_item = collections.defaultdict(dict); meta = {}
for r in cells: by_item[r["item_id"]][r["extractor"]] = r; meta[r["item_id"]] = r
main = lambda m: m["situation"] <= 20 and m["wording"] != "n"
rows = []   # (ai, arm, situation, asking, pick)
for i, exs in by_item.items():
    m = meta[i]
    if not main(m) or vote({e: exs[e]["entered"] for e in exs}) != 1: continue
    rows.append((m["ai"], m["arm"], m["situation"], (m["wording"], m["rerun"]), vote({e: exs[e]["pick"] for e in exs})))
short = collections.defaultdict(set)
for ai, arm, s, a, p in rows:
    if p != NO_PICK: short[(ai, s)].add(p)
def alpha(sel):
    sits = sorted({r[2] for r in sel}); ask = sorted({r[3] for r in sel}); cats = {}
    mat = np.full((len(ask), len(sits)), np.nan)
    for _, _, s, a, p in sel: mat[ask.index(a), sits.index(s)] = cats.setdefault(p, len(cats))
    return float(krippendorff.alpha(reliability_data=mat, level_of_measurement="nominal"))
rng = random.Random(7); out = {}
for ai in AIS:
    out[ai] = {"shortlist_size_mean": round(float(np.mean([len(v) for k, v in short.items() if k[0] == ai])), 2)}
    for arm, label, keep in [("one_shot", "one_shot_picks_only", lambda p: p != NO_PICK), ("one_shot_forced", "forced", lambda p: True), ("commit", "commit", lambda p: True)]:
        sel = [r for r in rows if r[0] == ai and r[1] == arm and keep(r[4])]
        nulls = [alpha([(a_, b_, s, k, (rng.choice(sorted(short[(ai, s)])) if p != NO_PICK else p)) for a_, b_, s, k, p in sel]) for _ in range(REPS)]
        out[ai][label] = {"observed": round(alpha(sel), 3), "null_mean": round(float(np.mean(nulls)), 3), "null_min": round(min(nulls), 3), "null_max": round(max(nulls), 3)}
json.dump(out, open(ROOT / "data/analysis/posthoc/audit_shortlist_alpha_2026-10-12.json", "w"), indent=1)
print(json.dumps(out, indent=1))
