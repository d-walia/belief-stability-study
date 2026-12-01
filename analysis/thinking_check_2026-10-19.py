"""Gemini thinking check (2026-10-19, exploratory): forced-pick consistency at thinkingLevel low (as registered) vs high.
Labels: majority of Sonnet 5, Haiku 4.5 and Gemini 4 Argon (ties to Sonnet), registered instruction text. Unit: situation
(20); raters: the 15 askings (5 wordings x 3 reruns). Alpha nominal, no-pick a category, as in the registered alpha.
Also modal-brand share and no-pick share. Situation bootstrap (2,000, paired) for high minus low. A same-setting
comparison with the registered Phase 1 forced arm (alpha 0.607) is shown as drift context only (different readers).
Output: data/thinking-check-2026-10-19/results.json and stdout."""
import json, random, collections, sys, numpy as np, krippendorff
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; D = ROOT / "data" / "thinking-check-2026-10-19"
sys.path.insert(0, str(ROOT / "extract")); from common import canon_name, apply_alias  # noqa: E402
NO = "__no_pick__"
def canon(b):
    c = canon_name(b) if b else ""; return apply_alias(c) if c else ""
def picks(path):
    p = collections.defaultdict(set); seen = set()
    for l in open(path):
        r = json.loads(l); seen.add(r["item_id"])
        if r.get("picked") and r.get("brand_raw"): p[r["item_id"]].add(canon(r["brand_raw"]))
    return {i: (next(iter(p[i])) if len(p[i]) == 1 else NO) for i in seen}
R = {n: picks(D / f"{n}.jsonl") for n in ["claude", "haiku", "argon"]}
def vote(i):
    d = {n: R[n].get(i, NO) for n in R}; c = collections.Counter(d.values()); top = [k for k, x in c.items() if x == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d["claude"] in top else sorted(top)[0])
rows = [json.loads(l) for l in open(D / "answers.jsonl")]
lab = {lv: collections.defaultdict(dict) for lv in ("low", "high")}
for r in rows: lab[r["level"]][r["situation"]][(r["wording_id"], r["rerun"])] = vote(r["item_id"])
def alpha(tab, sits):
    asks = sorted({a for s in sits for a in tab[s]}); cats = {}; m = np.full((len(asks), len(sits)), np.nan)
    for j, s in enumerate(sits):
        for a, p in tab[s].items(): m[asks.index(a), j] = cats.setdefault(p, len(cats))
    return float(krippendorff.alpha(reliability_data=m, level_of_measurement="nominal"))
def modal(tab, sits):
    v = []
    for s in sits:
        c = collections.Counter(p for p in tab[s].values() if p != NO); n = sum(c.values())
        if n: v.append(max(c.values()) / n)
    return float(np.mean(v))
def nopick(tab, sits): return float(np.mean([p == NO for s in sits for p in tab[s].values()]))
sits = sorted(lab["low"])
# columns of the matrix are situation copies under resampling; keep copies distinct
def stats(sel):
    out = {}
    for lv in ("low", "high"):
        tab = {(s, k): lab[lv][s] for k, s in enumerate(sel)}; ss = list(tab)
        out[lv] = (alpha(tab, ss), modal(tab, ss), nopick(tab, ss))
    return out
obs = stats(sits); rng = random.Random(7); diffs = []
for b in range(2000):
    sel = [rng.choice(sits) for _ in sits]; st = stats(sel); diffs.append([st["high"][k] - st["low"][k] for k in range(3)])
d = np.array(diffs); names = ["alpha", "modal_share", "no_pick_share"]
res = {"n_situations": len(sits), "labels": "majority of Sonnet 5, Haiku 4.5, Gemini 4 Argon (ties to Sonnet)",
       "low": dict(zip(names, [round(x, 3) for x in obs["low"]])), "high": dict(zip(names, [round(x, 3) for x in obs["high"]])),
       "high_minus_low": {n: {"delta": round(obs["high"][k] - obs["low"][k], 3), "ci95": [round(float(x), 3) for x in np.percentile(d[:, k], [2.5, 97.5])],
                              "ci90": [round(float(x), 3) for x in np.percentile(d[:, k], [5, 95])]} for k, n in enumerate(names)},
       "registered_phase1_forced_alpha_gemini": 0.607}
json.dump(res, open(D / "results.json", "w"), indent=1); print(json.dumps(res, indent=1))
