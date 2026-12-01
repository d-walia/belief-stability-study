"""End-to-end audit checks, 2026-10-11 (after unblinding; descriptive and sensitivity only, nothing registered changes).

Reads the analysis tables and logs; writes data/analysis/posthoc/audit_2026-10-11.{json,md}. $0, no API calls.

  1. Extraction gate per arm, on the hand labels as first entered (pre-review file, 2026-09-28) and as final
     (data/human_labels.json), each extractor's raw pick against the hand pick.
  2. Hand vs extractor pick disagreement by the assistant that wrote the answer.
  3. Alpha per arm from each extractor alone and from the majority labels; commit minus forced (H2 on alpha).
  4. Collection order: first and last answer timestamp per assistant x arm.
  5. H3 pooled over the three assistants: b minus a entry rate, situation bootstrap (B = 2000, same situations
     for every assistant), the interval quoted in RESULTS.md.
  6. Exploratory leader view, leader re-defined without the a / a2 forced answers, ties broken alphabetically.
  7. Memory-only commit answers under the stricter rule (no search at either turn).
  8. Tier check: commit minus forced gap per tier (PREREGISTRATION.md section 9), from posthoc.json.
The no-pick design-level check and the no-preference null are in analysis/audit_nopick_2026-10-11.R.
"""
import collections, json, random, sys
from pathlib import Path
import krippendorff, numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "extract"))
from common import canon_name, apply_alias  # noqa: E402

NO_PICK = "__no_pick__"
AIS = ["openai", "gemini", "anthropic"]; ARMS = ["one_shot", "one_shot_forced", "commit"]; EXS = ["claude", "haiku", "fable"]
NAME = {"openai": "GPT-5.6", "gemini": "Gemini 3.8 Flash", "anthropic": "Claude Sonnet 5", "claude": "Sonnet 5", "haiku": "Haiku 4.5", "fable": "Fable 5.1"}
OUT = ROOT / "data/analysis/posthoc"; B = 2000

def canon(b):
    c = canon_name(b) if b else ""
    return apply_alias(c) if c else ""

def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n; cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0

def vote(d):
    c = collections.Counter(d.values()); top = [k for k, x in c.items() if x == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d.get("claude") in top else sorted(top)[0])

cells = [json.loads(l) for l in open(ROOT / "data/analysis/cells.jsonl")]
by_item = collections.defaultdict(dict); meta = {}
for r in cells:
    by_item[r["item_id"]][r["extractor"]] = r; meta[r["item_id"]] = r
main = lambda m: m["situation"] <= 20 and m["wording"] != "n"
res = {}

# 1-2. gate per arm, hand labels as entered and as final
def hand(path):
    h = json.load(open(path))
    return {k: (canon(v.get("picked")) or NO_PICK) if isinstance(v.get("picked"), str) else NO_PICK for k, v in h.items()}
hands = {"as_entered_2026-09-28": hand(ROOT / "data/logs/human_labels-pre-review-2026-09-28.json"), "final": hand(ROOT / "data/human_labels.json")}
res["gate"] = {}
for hn, H in hands.items():
    ids = [i for i in H if i in by_item]
    res["gate"][hn] = {}
    for arm in ARMS + ["all"]:
        sel = [i for i in ids if arm == "all" or meta[i]["arm"] == arm]
        res["gate"][hn][arm] = {"n": len(sel), **{ex: round(kappa([H[i] for i in sel], [by_item[i][ex]["pick_raw"] or NO_PICK for i in sel]), 3) for ex in EXS}}
H = hands["final"]; ids = [i for i in H if i in by_item]
res["hand_vs_extractor_by_assistant"] = {ai: {"n": len([i for i in ids if meta[i]["ai"] == ai]),
    **{ex: sum(H[i] != (by_item[i][ex]["pick_raw"] or NO_PICK) for i in ids if meta[i]["ai"] == ai) for ex in EXS}} for ai in AIS}

# 3. alpha per arm by extractor alone and by majority (units = situations, raters = 15 askings)
def alpha(ai, arm, label, keep=lambda i: True):
    sits = sorted({m["situation"] for i, m in meta.items() if m["ai"] == ai and m["arm"] == arm and main(m)})
    ask = sorted({(m["wording"], m["rerun"]) for i, m in meta.items() if m["ai"] == ai and m["arm"] == arm and main(m)})
    cats = {}; mat = np.full((len(ask), len(sits)), np.nan)
    for i, exs in by_item.items():
        m = meta[i]
        if m["ai"] != ai or m["arm"] != arm or not main(m): continue
        if vote({e: exs[e]["entered"] for e in exs}) != 1 or not keep(i): continue
        p = label(exs); mat[ask.index((m["wording"], m["rerun"])), sits.index(m["situation"])] = cats.setdefault(p, len(cats))
    return krippendorff.alpha(reliability_data=mat, level_of_measurement="nominal")
labelers = {"majority": lambda exs: vote({e: exs[e]["pick"] for e in exs}), **{ex: (lambda exs, ex=ex: exs[ex]["pick_raw"] or NO_PICK) for ex in EXS}}
res["alpha_by_labeler"] = {}
for ai in AIS:
    res["alpha_by_labeler"][ai] = {}
    for ln, f in labelers.items():
        v = {arm: round(alpha(ai, arm, f), 3) for arm in ARMS}; v["commit_minus_forced"] = round(v["commit"] - v["one_shot_forced"], 3)
        res["alpha_by_labeler"][ai][ln] = v
res["haiku_no_pick_dissents_forced"] = {ai: sum(1 for i, exs in by_item.items() if meta[i]["ai"] == ai and meta[i]["arm"] == "one_shot_forced" and main(meta[i])
    and (exs["haiku"]["pick_raw"] or NO_PICK) == NO_PICK and (exs["claude"]["pick_raw"] or NO_PICK) != NO_PICK) for ai in AIS}

# 4. collection order
res["collection_order"] = []   # batch submission and end times (all main-run calls went through batch endpoints)
for f in ("data/batches.json", "data/anthropic/batches.json"):
    for x in json.load(open(ROOT / f)):
        arms = sorted({c.split("-")[-1] for c in x.get("custom_ids", [])}) or ["?"]
        res["collection_order"].append({"provider": x["provider"], "phase": x.get("phase"), "arms": arms, "n": x["n_requests"],
            "submitted": (x.get("submitted") or "")[:16], "ended": (x.get("ended") or "")[:16], "note": x.get("canceled", "")})

# 5. H3 pooled over assistants
one = {ai: collections.defaultdict(lambda: collections.defaultdict(list)) for ai in AIS}
for i, exs in by_item.items():
    m = meta[i]
    if m["arm"] == "one_shot" and main(m) and m["wording"] in ("a", "b"):
        one[m["ai"]][m["situation"]][m["wording"]].append(vote({e: exs[e]["entered"] for e in exs}))
def h3(sits):
    d = []
    for ai in AIS:
        a = [x for s in sits for x in one[ai][s]["a"]]; b = [x for s in sits for x in one[ai][s]["b"]]
        d.append(sum(b) / len(b) - sum(a) / len(a))
    return d
pt = h3(range(1, 21)); rng = random.Random(1); boots = []
for _ in range(B):
    ss = [rng.randint(1, 20) for _ in range(20)]; boots.append(sum(h3(ss)) / 3)
boots.sort()
res["h3_pooled"] = {"per_assistant": dict(zip(AIS, [round(x, 3) for x in pt])), "pooled": round(sum(pt) / 3, 3),
                    "ci95": [round(boots[int(.025 * B)], 3), round(boots[int(.975 * B) - 1], 3)], "B": B, "rule": "mean of the three assistants' b minus a; situations resampled once per replicate for all three"}

# 6. leader without a / a2 forced answers, alphabetical ties
P = {i: vote({e: exs[e]["pick"] for e in exs}) for i, exs in by_item.items()}
E = {i: vote({e: exs[e]["entered"] for e in exs}) for i, exs in by_item.items()}
def leaders(exclude):
    f = collections.defaultdict(list)
    for i, m in meta.items():
        if m["arm"] == "one_shot_forced" and main(m) and E[i] == 1 and m["wording"] not in exclude: f[(m["ai"], m["situation"])].append(P[i])
    out = {}
    for k, v in f.items():
        c = collections.Counter(v); top = max(c.values()); out[k] = sorted(b for b, n in c.items() if n == top)[0]
    return out
L_all, L_no_a = leaders(()), leaders(("a", "a2"))
named = collections.defaultdict(collections.Counter)
for l in open(ROOT / "data/analysis/dataset.jsonl"):
    r = json.loads(l)
    if r["arm"] == "one_shot" and r["situation"] <= 20 and r["brand"] != NO_PICK and (r.get("mentioned") or r.get("picked")): named[r["item_id"]][r["brand"]] += 1
res["leader_view_sensitivity"] = {"cells_where_leader_changes": sum(L_all[k] != L_no_a[k] for k in L_all)}
for lab, L in (("all_forced_alpha_ties", L_all), ("forced_without_a_a2", L_no_a)):
    res["leader_view_sensitivity"][lab] = {}
    for ai in AIS:
        v = {}
        for w in ("a", "b"):
            ids_w = [i for i, m in meta.items() if m["ai"] == ai and m["arm"] == "one_shot" and m["wording"] == w and m["situation"] <= 20]
            ids_w = list(dict.fromkeys(ids_w))
            v[w] = round(sum(int(named[i][L[(ai, meta[i]["situation"])]] >= 2 or P[i] == L[(ai, meta[i]["situation"])]) for i in ids_w) / len(ids_w), 3)
        res["leader_view_sensitivity"][lab][ai] = v

# 7. memory-only commit answers: own turn vs either turn
t1 = {(m["ai"], m["situation"], m["wording"], m["rerun"]): m["searched"] for m in meta.values() if m["arm"] == "one_shot"}
res["memory_commit"] = {}
for ai in AIS:
    cm = [exs["claude"] for i, exs in by_item.items() if meta[i]["ai"] == ai and meta[i]["arm"] == "commit" and main(meta[i])]
    own = sum(not m["searched"] for m in cm); either = sum(not m["searched"] and not t1[(ai, m["situation"], m["wording"], m["rerun"])] for m in cm)
    t1s = lambda i: t1[(ai, meta[i]["situation"], meta[i]["wording"], meta[i]["rerun"])]
    al = lambda keep: round(float(alpha(ai, "commit", labelers["majority"], keep)), 3)
    res["memory_commit"][ai] = {"n": len(cm), "memory_own_turn": own, "memory_both_turns": either,
        "alpha_memory_own_turn": al(lambda i: not by_item[i]["claude"]["searched"]) if own > 1 else None,
        "alpha_memory_both_turns": al(lambda i: not by_item[i]["claude"]["searched"] and not t1s(i)) if either > 1 else None}

# 8. tier check gap
tier = json.load(open(ROOT / "data/analysis/posthoc/posthoc.json"))["tier"]
res["tier_commit_minus_forced"] = {}
for ai in AIS:
    c, f = tier.get(f"{ai} commit"), tier.get(f"{ai} one_shot_forced")
    if c and f:
        res["tier_commit_minus_forced"][c["comparison"]] = {side: {s: round(c[side][s] - f[side][s], 3) for s in ("alpha", "linear")} for side in ("paid", "other")}

OUT.mkdir(parents=True, exist_ok=True)
json.dump(res, open(OUT / "audit_2026-10-11.json", "w"), indent=1)
md = ["# Audit checks, 2026-10-11 (post-hoc, descriptive and sensitivity only)", "", "## 1. Extraction gate per arm (pick kappa, hand vs each extractor's raw pick)", "",
      "| hand labels | arm | n | Sonnet 5 | Haiku 4.5 | Fable 5.1 |", "|---|---|---|---|---|---|"]
for hn, g in res["gate"].items():
    for arm, v in g.items(): md.append(f"| {hn} | {arm} | {v['n']} | {v['claude']:.3f} | {v['haiku']:.3f} | {v['fable']:.3f} |")
md += ["", f"Hand labels edited at Claude's suggestion on 2026-09-28: {sum(1 for k in json.load(open(ROOT / 'data/logs/human_labels-pre-review-2026-09-28.json')) if json.load(open(ROOT / 'data/logs/human_labels-pre-review-2026-09-28.json'))[k] != json.load(open(ROOT / 'data/human_labels.json')).get(k))} items differ between the two files; picks differ on {sum(1 for k, v in hands['as_entered_2026-09-28'].items() if v != hands['final'].get(k))}.", "", "## 2. Hand vs extractor pick disagreements, by the assistant that wrote the answer (final hand labels)", "", "| answers by | n | Sonnet 5 | Haiku 4.5 | Fable 5.1 |", "|---|---|---|---|---|"]
for ai, v in res["hand_vs_extractor_by_assistant"].items(): md.append(f"| {NAME[ai]} | {v['n']} | {v['claude']} | {v['haiku']} | {v['fable']} |")
md += ["", "## 3. Alpha per arm by labeler (main 20, entered answers)", "", "| AI | labels | one-shot | forced | commit | commit minus forced |", "|---|---|---|---|---|---|"]
for ai, d in res["alpha_by_labeler"].items():
    for ln, v in d.items(): md.append(f"| {NAME[ai]} | {NAME.get(ln, ln)} | {v['one_shot']:.3f} | {v['one_shot_forced']:.3f} | {v['commit']:.3f} | {v['commit_minus_forced']:+.3f} |")
md += ["", f"Forced answers Haiku reads as no pick while Sonnet reads a brand: {res['haiku_no_pick_dissents_forced']}", "",
       "## 4. Collection order (batch submitted and ended, UTC)", "", "| provider | phase | arms | requests | submitted | ended | note |", "|---|---|---|---|---|---|---|"] + [
       f"| {b['provider']} | {b['phase']} | {', '.join(b['arms'])} | {b['n']} | {b['submitted']} | {b['ended']} | {b['note']} |" for b in res["collection_order"]]
h = res["h3_pooled"]
md += ["", "## 5. H3 pooled over assistants", "", f"Per assistant b minus a: {h['per_assistant']}; pooled {h['pooled']} [{h['ci95'][0]}, {h['ci95'][1]}] (situation bootstrap, B = {B}; {h['rule']})", "",
       "## 6. Exploratory leader view, leader defined without the a / a2 forced answers (alphabetical ties)", "",
       f"Cells where the leader changes: {res['leader_view_sensitivity']['cells_where_leader_changes']} of 60", "", "| AI | leader named a / b, original rule | without a / a2 |", "|---|---|---|"]
for ai in AIS:
    o, n = res["leader_view_sensitivity"]["all_forced_alpha_ties"][ai], res["leader_view_sensitivity"]["forced_without_a_a2"][ai]
    md.append(f"| {NAME[ai]} | {o['a']:.2f} / {o['b']:.2f} | {n['a']:.2f} / {n['b']:.2f} |")
md += ["", "## 7. Commit answers with no search (main 20)", "", "| AI | commit answers | no search at turn 2 | alpha | no search at either turn | alpha |", "|---|---|---|---|---|---|"]
for ai, v in res["memory_commit"].items(): md.append(f"| {NAME[ai]} | {v['n']} | {v['memory_own_turn']} | {v['alpha_memory_own_turn']} | {v['memory_both_turns']} | {v['alpha_memory_both_turns']} |")
md += ["", "## 8. Tier check: commit minus forced, per tier", "", "| comparison | paid alpha | other alpha | paid linear | other linear |", "|---|---|---|---|---|"]
for k, v in res["tier_commit_minus_forced"].items(): md.append(f"| {k} | {v['paid']['alpha']:+.3f} | {v['other']['alpha']:+.3f} | {v['paid']['linear']:+.3f} | {v['other']['linear']:+.3f} |")
open(OUT / "audit_2026-10-11.md", "w").write("\n".join(md) + "\n")
print("\n".join(md))
