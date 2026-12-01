"""Registered extraction gate (PREREGISTRATION.md section 8) recomputed on the labels the analysis uses (aliases,
two-picks = no pick, warned/picked implies mentioned), over the 400 hand-coded answers. Added 2026-10-04."""
import pandas as pd, itertools
def K(a, b):
    a, b = list(a), list(b); n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b); pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe)
c = pd.read_json("data/analysis/cells.jsonl", lines=True); c = c[c.adjudicated == 1]
ds = pd.read_json("data/analysis/dataset.jsonl", lines=True); ds = ds[(ds.adjudicated == 1) & (ds.brand != "__no_pick__")]
lab = {"human": c[c.extractor == "claude"].set_index("item_id").pick}
for ex in ["claude", "haiku", "fable"]: lab[ex] = c[c.extractor == ex].set_index("item_id").pick_raw
sets = {"human": ds[(ds.extractor == "claude") & (ds.mentioned == 1)].groupby("item_id").brand.apply(set)}
for ex in ["claude", "haiku", "fable"]: sets[ex] = ds[(ds.extractor == ex) & (ds.mentioned_raw == 1)].groupby("item_id").brand.apply(set)
ids = sorted(lab["human"].index)
def jac(a, b):
    out = []
    for i in ids:
        x, y = sets[a].get(i, set()), sets[b].get(i, set()); u = x | y
        out.append(1.0 if not u else len(x & y) / len(u))
    return sum(out) / len(out)
for a, b in [("human", "claude"), ("human", "haiku"), ("human", "fable"), ("claude", "haiku"), ("claude", "fable"), ("haiku", "fable")]:
    k = K(lab[a].loc[ids].astype(str), lab[b].loc[ids].astype(str)); j = jac(a, b)
    print(f"{a:6s} vs {b:6s}  pick kappa {k:.3f}  mentioned-set Jaccard {j:.3f}  {'PASS' if k >= .8 and j >= .8 else 'BELOW 0.80'}")
