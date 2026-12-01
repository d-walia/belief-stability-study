"""Summary results tables for the Zenodo deposit: aggregate numbers only (the values printed in the paper).

No answer text, no per-answer or per-brand rows. Reads the stored analysis outputs and writes
zenodo/package/summary-results.csv and summary-results.md.  python3 zenodo/make_summary_tables.py
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "zenodo/package"; OUT.mkdir(parents=True, exist_ok=True)
r = json.load(open(ROOT / "data/analysis/results/results.json"))
ph = json.load(open(ROOT / "data/analysis/posthoc/posthoc.json"))
npk = json.load(open(ROOT / "data/analysis/posthoc/audit_nopick_2026-10-11.json"))
au = json.load(open(ROOT / "data/analysis/posthoc/audit_2026-10-11.json"))
AIS = [("openai", "GPT-5.6"), ("gemini", "Gemini 3.8 Flash"), ("anthropic", "Claude Sonnet 5")]
ARMS = [("one_shot", "plain question"), ("one_shot_forced", "one pick asked"), ("commit", "pick asked in a second turn")]
import collections
_c = collections.defaultdict(dict)
for l in open(ROOT / "data/analysis/cells.jsonl"):
    x = json.loads(l)
    if x["situation"] <= 20 and x["wording"] != "n": _c[x["item_id"]][x["extractor"]] = x
def _vote(d):
    c = collections.Counter(d.values()); top = [k for k, n in c.items() if n == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d.get("claude") in top else sorted(top, key=str)[0])
def nopick_rate(ai, arm):
    v = [_vote({e: x["pick"] for e, x in d.items()}) for d in _c.values() if d["claude"]["ai"] == ai and d["claude"]["arm"] == arm and _vote({e: x["entered"] for e, x in d.items()}) == 1]
    return sum(p == "__no_pick__" for p in v) / len(v)
f3 = lambda x: "" if x is None else f"{x:.3f}"
ci = lambda v: "" if not v else f"[{v[0]:.3f}, {v[1]:.3f}]"
rows = [["table", "assistant", "arm_or_test", "measure", "value", "ci95_low", "ci95_high", "note"]]
md = ["# Summary results", "", "Aggregate values only, as reported in the paper. Main 20 situations; 5 wordings x 3 reruns per situation; intervals from 2,000 situation bootstraps.", "",
      "## 1. Consistency per assistant and way of asking", "",
      "| Assistant | Way of asking | Alpha [95% CI] | Linear, one answer [95% CI] | Linear, 15 askings [95% CI] | No-pick rate (answers in the category) |", "|---|---|---|---|---|---|"]
for ai, an in AIS:
    for arm, arn in ARMS:
        p = r["primary"][f"{ai} {arm}"]; nop = nopick_rate(ai, arm)
        md.append(f"| {an} | {arn} | {f3(p['alpha'])} {ci(p['alpha_ci'])} | {f3(p['erho2_single'])} {ci(p['erho2_single_ci'])} | {f3(p['erho2_design'])} {ci(p['erho2_design_ci'])} | {nop:.2f} |")
        for m, v, c in (("alpha", p["alpha"], p["alpha_ci"]), ("linear_single", p["erho2_single"], p["erho2_single_ci"]), ("linear_15_askings", p["erho2_design"], p["erho2_design_ci"])):
            rows.append(["consistency", an, arn, m, f3(v), f3(c[0]), f3(c[1]), "reached by a shortlist with no favourite (APPENDIX A4)" if m == "linear_15_askings" and arm != "one_shot" else ""])
        rows.append(["consistency", an, arn, "no_pick_rate", f"{nop:.3f}", "", "", "share of entered answers"])
md += ["", "The 15-asking values for the two arms that ask for a pick are reached by a shortlist with no favourite (APPENDIX A4), so they cannot show a favourite. Gemini's and Claude's plain-question values are matched by a null with the same no-pick answers (section 3)."]
md += ["", "## 2. H2: pick asked in a second turn minus pick asked directly (single answers; threshold 0.10)", "",
       "| Assistant | Alpha difference (p) | Linear difference [95% CI] (p) | Equivalent within 0.10 (90% CI): alpha / linear |", "|---|---|---|---|"]
for ai, an in AIS:
    c = r["contrasts"][f"{ai} commit one_shot_forced"]; e = ph["h2"][ai]
    md.append(f"| {an} | {c['d_alpha']:+.3f} ({c['p_alpha']:.2f}) | {c['d_erho2']:+.3f} {ci(c['d_erho2_ci'])} ({c['p_erho2']:.2f}) | {'yes' if e['alpha']['equivalent_at_0.10'] else 'no'} / {'yes' if e['linear']['equivalent_at_0.10'] else 'no'} |")
    rows.append(["H2", an, "commit minus forced", "alpha_difference", f"{c['d_alpha']:+.3f}", "", "", f"p={c['p_alpha']:.3f}"])
    rows.append(["H2", an, "commit minus forced", "linear_single_difference", f"{c['d_erho2']:+.3f}", f3(c["d_erho2_ci"][0]), f3(c["d_erho2_ci"][1]), f"p={c['p_erho2']:.3f}"])
md += ["", "## 3. H1: plain question, 15 askings (registered line 0.45 or lower)", "",
       "| Assistant | Registered (no pick counted) | No-pick answers left out | Same no-picks, random brands (mean of 20) |", "|---|---|---|---|"]
for ai, an in AIS:
    h = r["h1"][ai]; n = npk[ai]
    md.append(f"| {an} | {h['linear_design5']:.3f} | {n['without']['design']:.3f} | {n['null_design']['mean']:.3f} |")
    rows += [["H1", an, "plain question", "linear_15_askings_registered", f3(h["linear_design5"]), "", "", "supported" if h["supported"] else "not supported"],
             ["H1", an, "plain question", "linear_15_askings_without_no_pick", f3(n["without"]["design"]), "", "", ""],
             ["H1", an, "plain question", "no_preference_null_mean", f3(n["null_design"]["mean"]), "", "", "20 replicates"]]
h3 = au["h3_pooled"]
md += ["", "## 4. H3: problem-first minus category-first wording, share of plain answers that name a product in the category", "",
       "| Assistant | Difference [95% CI] |", "|---|---|"]
for ai, an in AIS:
    v = r["h3"][ai]; md.append(f"| {an} | {v['diff_b_minus_a']:+.3f} {ci(v['diff_ci'])} |")
    rows.append(["H3", an, "b minus a", "entry_rate_difference", f"{v['diff_b_minus_a']:+.3f}", f3(v["diff_ci"][0]), f3(v["diff_ci"][1]), ""])
md.append(f"| Pooled (mean of three) | {h3['pooled']:+.3f} [{h3['ci95'][0]:.3f}, {h3['ci95'][1]:.3f}] |")
rows.append(["H3", "pooled", "b minus a", "entry_rate_difference", f"{h3['pooled']:+.3f}", f3(h3["ci95"][0]), f3(h3["ci95"][1]), "mean of the three assistants"])
with open(OUT / "summary-results.csv", "w", newline="") as fh: csv.writer(fh).writerows(rows)
(OUT / "summary-results.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
