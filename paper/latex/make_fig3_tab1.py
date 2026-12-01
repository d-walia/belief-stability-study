"""Figure 3 data and Table 1, read from the stored results (the same values are in RESULTS.md).

Usage: python3 make_fig3_tab1.py [--data <data dir>]     (default: ../../data, which is not in git)

Writes fig3.csv (follow-up minus same-message: the linear measure for one answer with its 95% interval, and alpha)
and tab1.tex (alpha, the linear measure for one answer and for the average of 15 answers, each with its 95% interval).
"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).parent
args = sys.argv[1:]
DATA = Path(args[args.index("--data") + 1]) if "--data" in args else HERE.parent.parent / "data"
res = json.load(open(DATA / "analysis" / "results" / "results.json"))
AIS = [("openai", "GPT-5.6", 3), ("gemini", "Gemini 3.8 Flash", 2), ("anthropic", "Claude Sonnet 5", 1)]
ARMS = [("one_shot", "Plain"), ("one_shot_forced", "Same message"), ("commit", "Follow-up")]

with open(HERE / "fig3.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ai", "y", "d", "lo", "hi", "dalpha"])
    for ai, label, y in AIS:
        c = res["contrasts"][f"{ai} commit one_shot_forced"]
        assert c["a"] == "commit" and c["b"] == "one_shot_forced"
        w.writerow([label, y, f"{c['d_erho2']:.3f}", f"{c['d_erho2_ci'][0]:.3f}", f"{c['d_erho2_ci'][1]:.3f}", f"{c['d_alpha']:.3f}"])

num = lambda v, ci: f"{v:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]"
rows = [r"\begin{tabular}{llccc}", r"\toprule",
        r" & & & \multicolumn{2}{c}{Linear measure} \\ \cmidrule(lr){4-5}",
        r"Assistant & Format & Alpha & One answer & Average of 15 answers \\", r"\midrule"]
for i, (ai, label, _) in enumerate(AIS):
    for arm, arm_label in ARMS:
        r = res["primary"][f"{ai} {arm}"]
        rows.append(f"{label} & {arm_label} & {num(r['alpha'], r['alpha_ci'])} & {num(r['erho2_single'], r['erho2_single_ci'])} & "
                    f"{num(r['erho2_design'], r['erho2_design_ci'])} \\\\")
    if i < len(AIS) - 1:
        rows.append(r"\addlinespace")
rows += [r"\bottomrule", r"\end{tabular}"]
(HERE / "tab1.tex").write_text("% Table 1: built by make_fig3_tab1.py from results.json. Do not edit.\n" + "\n".join(rows) + "\n")
print(open(HERE / "fig3.csv").read()); print(open(HERE / "tab1.tex").read())
