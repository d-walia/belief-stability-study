"""Situation-bootstrap interval on the observed-minus-null alpha gap (2026-10-14, post-hoc, fourth audit T2).

The shortlist check (APPENDIX A4) compares observed alpha with 20 draws of a no-favourite null on the same 20
situations. That says nothing about situations beyond these 20. Here each of B situation resamples (with
replacement, resampled situations kept as separate units) recomputes observed alpha and the mean of K null draws
on the SAME resampled situations; the gap's percentile interval is reported. Null: uniform over the shortlist
taken from the other forcing arm ("heldout", the strictest no-favourite null in A4). Same labels and alpha as
audit_shortlist_sensitivity_2026-10-12.py. Seeded per replicate.
Usage: python3 analysis/audit_shortlist_gap_2026-10-14.py [B] [K]   (defaults 2000, 20)
Output: data/analysis/posthoc/audit_shortlist_gap_2026-10-14.json and .txt (stdout)."""
import json, random, sys, collections, numpy as np, krippendorff
from pathlib import Path
ROOT=str(Path(__file__).resolve().parents[1]); NO="__no_pick__"
B=int(sys.argv[1]) if len(sys.argv)>1 else 2000; K=int(sys.argv[2]) if len(sys.argv)>2 else 20
def vote(d):
    c=collections.Counter(d.values()); top=[k for k,x in c.items() if x==max(c.values())]
    return top[0] if len(top)==1 else (d["claude"] if d.get("claude") in top else sorted(top)[0])
cells=[json.loads(l) for l in open(ROOT+"/data/analysis/cells.jsonl")]
by=collections.defaultdict(dict); meta={}
for r in cells: by[r["item_id"]][r["extractor"]]=r; meta[r["item_id"]]=r
rows=[]
for i,exs in by.items():
    m=meta[i]
    if not(m["situation"]<=20 and m["wording"]!="n") or vote({e:exs[e]["entered"] for e in exs})!=1: continue
    rows.append((m["ai"],m["arm"],m["situation"],(m["wording"],m["rerun"]),vote({e:exs[e]["pick"] for e in exs})))
cnt_arm=collections.defaultdict(collections.Counter)
for ai,arm,s,a,p in rows:
    if p!=NO: cnt_arm[(ai,arm,s)][p]+=1
def alpha_mat(sel):
    """sel: list of (unit, asking, pick); units may repeat under resampling (unit = (situation, copy))."""
    units=sorted({r[0] for r in sel}); ask=sorted({r[1] for r in sel}); cats={}
    mat=np.full((len(ask),len(units)),np.nan)
    for u,a,p in sel: mat[ask.index(a),units.index(u)]=cats.setdefault(p,len(cats))
    return float(krippendorff.alpha(reliability_data=mat,level_of_measurement="nominal"))
out={"B":B,"K":K,"null":"heldout (uniform over the other forcing arm's shortlist)","cells":{}}
for ai in ["openai","gemini","anthropic"]:
    for arm in ["one_shot_forced","commit"]:
        o="commit" if arm=="one_shot_forced" else "one_shot_forced"
        bysit=collections.defaultdict(list)
        for a_,b_,s,k,p in rows:
            if a_==ai and b_==arm: bysit[s].append((k,p))
        sits=sorted(bysit)
        def draw(sel_units, rng):
            new=[]
            for (s,c),k,p in sel_units:
                if p==NO: new.append(((s,c),k,p)); continue
                bs=sorted(cnt_arm[(ai,o,s)])
                new.append(((s,c),k,rng.choice(bs) if bs else p))
            return new
        def stats(chosen, seed):
            rng=random.Random(seed)
            sel=[((s,c),k,p) for c,s in enumerate(chosen) for k,p in bysit[s]]
            obs=alpha_mat(sel); nulls=[alpha_mat(draw(sel,rng)) for _ in range(K)]
            return obs, float(np.mean(nulls))
        obs0,null0=stats(sits,5)       # full data: harness check against A4
        gaps=[]; 
        for b in range(B):
            rng=random.Random(1000+b); chosen=[rng.choice(sits) for _ in sits]
            o_,n_=stats(chosen,2000+b); gaps.append(o_-n_)
        g=np.array(gaps); lo,hi=np.percentile(g,[2.5,97.5])
        out["cells"][f"{ai} {arm}"]={"obs":round(obs0,3),"null_mean":round(null0,3),"gap":round(obs0-null0,3),
            "gap_boot_mean":round(float(g.mean()),3),"ci95":[round(float(lo),3),round(float(hi),3)],"excludes_0":bool(lo>0)}
        print(f"{ai:9} {arm:16} obs {obs0:.3f} null {null0:.3f} gap {obs0-null0:+.3f} 95% [{lo:+.3f}, {hi:+.3f}] {'excludes 0' if lo>0 else 'covers 0'}",flush=True)
json.dump(out,open(ROOT+"/data/analysis/posthoc/audit_shortlist_gap_2026-10-14.json","w"),indent=1)
