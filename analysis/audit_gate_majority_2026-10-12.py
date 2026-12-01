"""One-shot gate by majority vote (2026-10-12, post-hoc, third audit). Pick kappa against the final hand labels for the
three-reader majority (raw reader picks) and for the labels the analysis uses (voted picks, which apply the four-vote rule
to hand-coded answers). Output: data/analysis/posthoc/audit_gate_majority_2026-10-12.txt"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "analysis/audit_2026-10-11.py").read_text().split("# 3. alpha")[0].replace("Path(__file__).resolve().parents[1]", repr(str(ROOT)).join(["Path(", ")"]))
ns = {}; exec(src, ns)
H = ns["hands"]["final"]; by_item, meta, EXS, NO_PICK, kappa, vote = ns["by_item"], ns["meta"], ns["EXS"], ns["NO_PICK"], ns["kappa"], ns["vote"]
ids = [i for i in H if i in by_item]
print("arm | n | majority of raw reader picks | labels used in the analysis")
for arm in ns["ARMS"] + ["all"]:
    sel = [i for i in ids if arm == "all" or meta[i]["arm"] == arm]
    raw = kappa([H[i] for i in sel], [vote({e: (by_item[i][e]["pick_raw"] or NO_PICK) for e in EXS}) for i in sel])
    used = kappa([H[i] for i in sel], [vote({e: by_item[i][e]["pick"] for e in EXS}) for i in sel])
    print(f"{arm} | {len(sel)} | {raw:.3f} | {used:.3f}")
