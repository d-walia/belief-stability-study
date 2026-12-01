"""Shortlist null sensitivity for alpha, shortlist sizes and modal-brand share (2026-10-12, post-hoc, third audit).
Output: data/analysis/posthoc/audit_shortlist_sensitivity_alpha_2026-10-12.txt"""
import json, random, collections, numpy as np, krippendorff
from pathlib import Path
ROOT=str(Path(__file__).resolve().parents[1])
NO="__no_pick__"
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
cnt=collections.defaultdict(collections.Counter); cnt_arm=collections.defaultdict(collections.Counter)
for ai,arm,s,a,p in rows:
    if p!=NO: cnt[(ai,s)][p]+=1; cnt_arm[(ai,arm,s)][p]+=1
def alpha(sel):
    sits=sorted({r[2] for r in sel}); ask=sorted({r[3] for r in sel}); cats={}
    mat=np.full((len(ask),len(sits)),np.nan)
    for _,_,s,a,p in sel: mat[ask.index(a),sits.index(s)]=cats.setdefault(p,len(cats))
    return float(krippendorff.alpha(reliability_data=mat,level_of_measurement="nominal"))
rng=random.Random(5)
def sl(mode,ai,arm,s):
    if mode=="uniform": return {b:1 for b in cnt[(ai,s)]}
    if mode=="trim2": return {b:1 for b,k in cnt[(ai,s)].items() if k>=2} or {b:1 for b in cnt[(ai,s)]}
    if mode=="heldout":
        o="commit" if arm=="one_shot_forced" else "one_shot_forced"
        return {b:1 for b in cnt_arm[(ai,o,s)]}
    if mode=="freq_arm": return dict(cnt_arm[(ai,arm,s)])
# shortlist sizes and modal share
for ai in ["openai","gemini","anthropic"]:
    ks={m:np.mean([len(sl(m,ai,"one_shot_forced",s)) for (a,s) in cnt if a==ai]) for m in ["uniform","trim2"]}
    ms=[];k1=[]
    for arm in ["one_shot_forced","commit"]:
        for s in range(1,21):
            c=cnt_arm[(ai,arm,s)]; n=sum(c.values())
            if n: ms.append(max(c.values())/n); k1.append(sum(1 for v in cnt[(ai,s)].values() if v==1))
    print(ai,"shortlist mean",{k:round(v,2) for k,v in ks.items()},"modal share forced+commit mean %.2f, share>0.5: %.2f; singletons per sit %.2f"%(np.mean(ms),np.mean([x>0.5 for x in ms]),np.mean(k1)))
for ai in ["openai","gemini","anthropic"]:
    for arm in ["one_shot_forced","commit"]:
        sel=[r for r in rows if r[0]==ai and r[1]==arm]
        out=f"{ai} {arm} obs {alpha(sel):.3f}"
        for mode in ["uniform","trim2","heldout","freq_arm"]:
            ns=[]; kept=0
            for _ in range(20):
                new=[]
                for a_,b_,s,k,p in sel:
                    if p==NO: new.append((a_,b_,s,k,p)); continue
                    w=sl(mode,ai,arm,s)
                    if not w: new.append((a_,b_,s,k,p)); kept+=1; continue
                    bs=sorted(w); new.append((a_,b_,s,k,rng.choices(bs,[w[b] for b in bs])[0]))
                ns.append(alpha(new))
            out+=f" | {mode} {np.mean(ns):.3f} [{min(ns):.3f},{max(ns):.3f}]"+(f" kept{kept//20}" if kept else "")
        print(out)
