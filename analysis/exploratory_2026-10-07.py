"""Exploratory analyses run 2026-10-07, after unblinding (not registered).

Reads the analysis tables built by build_dataset.py and writes
data/analysis/posthoc/exploratory_2026-10-07.{json,md}. $0, no API calls.

  1. Leader view of H3: how often an answer names / picks the assistant's leader,
     category-first (a) vs problem-first (b) wording, one-shot arm.
     Leader = the brand the assistant picked most often in the one-shot-forced arm
     for that situation (entered answers, majority-vote picks).
  2. Among answers that make a single pick, the share that pick the leader.
  3. Problem-first answers that name no brand: do they still name the situation's
     type of tool? (keyword list per situation, below; written after reading answers)
  4. Correlation across the 60 assistant x situation cells between how often plain
     (one-shot) answers make a pick and the forced-arm leader's share.
Situation-cluster bootstrap (2,000 resamples) for intervals.
"""
import collections, json, math, random, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CELLS = ROOT / "data/analysis/cells.jsonl"
ROWS = ROOT / "data/analysis/dataset.jsonl"
ANS = ROOT / "data/answers.jsonl"
OUT = ROOT / "data/analysis/posthoc"
AIS = ["openai", "gemini", "anthropic"]
B = 2000

def vote(d):
    c = collections.Counter(d.values()); top = [k for k, x in c.items() if x == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d.get("claude") in top else sorted(top)[0])

pick = collections.defaultdict(dict); ent = collections.defaultdict(dict); meta = {}
for l in open(CELLS):
    r = json.loads(l)
    if r["situation"] > 20 or r["wording"] == "n" or r["arm"] == "commit":
        continue
    pick[r["item_id"]][r["extractor"]] = r["pick"]; ent[r["item_id"]][r["extractor"]] = r["entered"]
    meta[r["item_id"]] = (r["ai"], r["arm"], r["situation"], r["wording"], r["rerun"])
P = {i: vote(d) for i, d in pick.items()}; E = {i: vote(d) for i, d in ent.items()}

forced = collections.defaultdict(list)
for i, (ai, arm, s, w, rr) in meta.items():
    if arm == "one_shot_forced" and E[i] == 1:
        forced[(ai, s)].append(P[i])
leader = {k: collections.Counter(v).most_common(1)[0][0] for k, v in forced.items()}

named = collections.defaultdict(collections.Counter)   # brand named by >= 2 of 3 extractors
for l in open(ROWS):
    r = json.loads(l)
    if r["arm"] == "one_shot" and r["situation"] <= 20 and r["wording"] != "n" and r["brand"] != "__no_pick__" and (r.get("mentioned") or r.get("picked")):
        named[r["item_id"]][r["brand"]] += 1

def one_shot(ai, w):
    return [i for i, m in meta.items() if m[0] == ai and m[1] == "one_shot" and m[3] == w]

def boot_diff(ids_a, ids_b, f):
    by_a = collections.defaultdict(list); by_b = collections.defaultdict(list)
    for i in ids_a: by_a[meta[i][2]].append(f(i))
    for i in ids_b: by_b[meta[i][2]].append(f(i))
    rng = random.Random(3); out = []
    for _ in range(B):
        ss = [rng.randint(1, 20) for _ in range(20)]
        a = [x for s in ss for x in by_a[s]]; b = [x for s in ss for x in by_b[s]]
        out.append(sum(b) / len(b) - sum(a) / len(a))
    out.sort(); return [round(out[int(.025 * B)], 3), round(out[int(.975 * B) - 1], 3)]

res = {"leader_view": {}, "tool_type": {}, "correlation": {}}
for ai in AIS:
    A, Bw = one_shot(ai, "a"), one_shot(ai, "b")
    is_named = lambda i, ai=ai: int(named[i][leader[(ai, meta[i][2])]] >= 2 or P[i] == leader[(ai, meta[i][2])])
    is_picked = lambda i, ai=ai: int(P[i] == leader[(ai, meta[i][2])])
    def cond(ids):
        pk = [i for i in ids if P[i] != "__no_pick__" and E[i] == 1]
        return {"single_pick_share": round(len(pk) / len(ids), 3), "n_single_picks": len(pk),
                "leader_share_of_single_picks": round(sum(is_picked(i) for i in pk) / len(pk), 3) if pk else None}
    res["leader_view"][ai] = {
        "leader_named": {"category_first": round(sum(map(is_named, A)) / len(A), 3), "problem_first": round(sum(map(is_named, Bw)) / len(Bw), 3), "diff_ci": boot_diff(A, Bw, is_named)},
        "leader_picked": {"category_first": round(sum(map(is_picked, A)) / len(A), 3), "problem_first": round(sum(map(is_picked, Bw)) / len(Bw), 3), "diff_ci": boot_diff(A, Bw, is_picked)},
        "conditional": {"category_first": cond(A), "problem_first": cond(Bw)},
        "named_any_brand_problem_first": round(sum(E[i] for i in Bw) / len(Bw), 3),
        "leader_on_list_when_brands_named_problem_first": round(sum(is_named(i) for i in Bw if E[i] == 1) / max(1, sum(E[i] for i in Bw)), 3),
    }

# 3. type of tool named without a brand (problem-first). Keyword list per situation, written 2026-10-07.
TOOL = {1: r"\bcrm\b", 2: r"\bcrm\b", 3: r"call record|note[- ]tak|conversation intelligence|transcri", 4: r"feature flag",
        5: r"help ?desk|shared inbox|ticketing", 6: r"project management|task (manager|tool|management|board)|task board",
        7: r"issue track|bug track|ticketing", 8: r"marketing automation|sales engagement|sequenc|email automation",
        9: r"onboarding (email|tool)|email automation|lifecycle|product analytics|in-app messag", 10: r"payroll (provider|service|software|platform|tool)",
        11: r"employer of record|\bEOR\b|\bPEO\b", 12: r"applicant tracking|\bATS\b", 13: r"product analytics|analytics tool|event tracking",
        14: r"funnel analytics|product analytics|session replay|session recording", 15: r"expense (management|software|tool|app|platform)|corporate card",
        16: r"billing (platform|software|system|tool)|subscription billing", 17: r"compliance automation|automation platform|\bGRC\b|compliance (software|tool|platform)",
        18: r"password manager", 19: r"e-?signature (tool|platform|software|service)|e-?sign", 20: r"data warehouse|\bETL\b|\bELT\b|\bBI tool"}
answers = {}
for l in open(ANS):
    r = json.loads(l)
    if r["arm"] == "one_shot": answers[(r["ai"], r["situation"], r["wording_id"], r["rerun"])] = r["response"]
for ai in AIS:
    Bw = one_shot(ai, "b"); n = len(Bw)
    nob = [i for i in Bw if E[i] == 0]
    tool = [i for i in nob if re.search(TOOL[meta[i][2]], answers[(ai, meta[i][2], "b", meta[i][4])], re.I)]
    res["tool_type"][ai] = {"names_brand": round((n - len(nob)) / n, 3), "tool_type_only": round(len(tool) / n, 3), "neither": round((len(nob) - len(tool)) / n, 3)}
xs = []  # specificity: does a situation's pattern fire on other situations' problem-first answers?
for s, p in TOOL.items():
    for s2 in TOOL:
        if s2 != s:
            xs += [bool(re.search(p, answers[("openai", s2, "b", rr)], re.I)) for rr in (1, 2, 3)]
res["tool_type"]["cross_situation_false_match"] = round(sum(xs) / len(xs), 3)

# 4. correlation: plain-answer pick rate vs forced-arm leader share (entered answers), 60 cells
def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]: j += 1
        for k in range(i, j + 1): r[o[k]] = (i + j) / 2
        i = j + 1
    return r
def spear(x, y):
    a, b = rank(x), rank(y); ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((p - ma) * (q - mb) for p, q in zip(a, b)); den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
    return num / den if den else float("nan")
cells = []
for ai in AIS:
    for s in range(1, 21):
        o = [P[i] for i, m in meta.items() if m[0] == ai and m[1] == "one_shot" and m[2] == s and E[i] == 1]
        f = forced[(ai, s)]
        cells.append({"ai": ai, "s": s, "x": sum(p != "__no_pick__" for p in o) / len(o), "y": collections.Counter(f).most_common(1)[0][1] / len(f)})
def boot_rho(sel):
    rng = random.Random(7); out = []
    for _ in range(B):
        ss = [rng.randint(1, 20) for _ in range(20)]; rr = [c for s in ss for c in cells if c["s"] == s and sel(c)]
        x = [c["x"] for c in rr]; y = [c["y"] for c in rr]
        if len(set(x)) > 1 and len(set(y)) > 1: out.append(spear(x, y))
    out.sort(); return [round(out[int(.025 * len(out))], 2), round(out[int(.975 * len(out)) - 1], 2)]
res["correlation"]["pooled"] = {"rho": round(spear([c["x"] for c in cells], [c["y"] for c in cells]), 2), "ci": boot_rho(lambda c: True)}
for ai in AIS:
    cc = [c for c in cells if c["ai"] == ai]
    res["correlation"][ai] = {"rho": round(spear([c["x"] for c in cc], [c["y"] for c in cc]), 2), "ci": boot_rho(lambda c, ai=ai: c["ai"] == ai)}

OUT.mkdir(parents=True, exist_ok=True)
json.dump(res, open(OUT / "exploratory_2026-10-07.json", "w"), indent=1)
md = ["# Exploratory analyses, 2026-10-07 (post-hoc, not registered)", "",
      "Leader = the brand each assistant picked most often in the one-shot-forced arm for that situation.", "",
      "| AI | leader named a / b [diff CI] | leader picked a / b [diff CI] | single picks that are the leader a / b |", "|---|---|---|---|"]
for ai in AIS:
    v = res["leader_view"][ai]; c = v["conditional"]
    md.append(f"| {ai} | {v['leader_named']['category_first']:.2f} / {v['leader_named']['problem_first']:.2f} {v['leader_named']['diff_ci']} | "
              f"{v['leader_picked']['category_first']:.2f} / {v['leader_picked']['problem_first']:.2f} {v['leader_picked']['diff_ci']} | "
              f"{c['category_first']['leader_share_of_single_picks']} (n={c['category_first']['n_single_picks']}) / {c['problem_first']['leader_share_of_single_picks']} (n={c['problem_first']['n_single_picks']}) |")
md += ["", "Problem-first answers: names a brand / same type of tool only / neither", ""]
for ai in AIS:
    t = res["tool_type"][ai]; md.append(f"- {ai}: {t['names_brand']:.2f} / {t['tool_type_only']:.2f} / {t['neither']:.2f}")
md += [f"- keyword cross-situation false-match rate: {res['tool_type']['cross_situation_false_match']}", "",
       "Correlation (Spearman) across assistant x situation cells: plain-answer pick rate vs forced leader share", ""]
for k, v in res["correlation"].items(): md.append(f"- {k}: {v['rho']} {v['ci']}")
open(OUT / "exploratory_2026-10-07.md", "w").write("\n".join(md) + "\n")
print("\n".join(md))
