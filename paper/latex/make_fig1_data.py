"""Figure 1 data: alpha with its 95% interval per assistant and arm, read from the stored results.

Writes paper/latex/fig1.csv (committed; the same values are in RESULTS.md, "Consistency per assistant and arm").
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
res = json.load(open(ROOT / "data/analysis/results/results.json"))["primary"]
AIS = [("openai", "GPT-5.6", 3), ("gemini", "Gemini 3.8 Flash", 2), ("anthropic", "Claude Sonnet 5", 1)]
ARMS = [("one_shot", "plain"), ("one_shot_forced", "forced"), ("commit", "follow-up")]
with open(Path(__file__).parent / "fig1.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ai", "y", "arm", "alpha", "lo", "hi"])
    for ai, label, y in AIS:
        for arm, arm_label in ARMS:
            r = res[f"{ai} {arm}"]
            w.writerow([label, y, arm_label, f"{r['alpha']:.3f}", f"{r['alpha_ci'][0]:.3f}", f"{r['alpha_ci'][1]:.3f}"])
print(open(Path(__file__).parent / "fig1.csv").read())
