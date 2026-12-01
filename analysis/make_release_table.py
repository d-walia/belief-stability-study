"""Build the response-level release table promised in PREREGISTRATION.md section 8.

One row per answer x brand, with the registered columns: situation, wording, assistant,
arm, rerun, turn, brand, mentioned, warned, picked, searched, grounded_share, model_id,
timestamp. Labels are the ones the analysis uses: the three extractors merged by majority
(ties to extractor "claude"), with the hand labels already adjudicated by build_dataset.py.
Extra columns: run (main, tier-free, tier-top, controls-addendum), entered.

Reads data/analysis/**/dataset.jsonl and the matching answers files; writes
data/release/responses.csv. No analysis input is changed.
"""
import collections, csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = {"main": ("data/analysis/dataset.jsonl", ["data/answers.jsonl"]),
        "tier-free": ("data/analysis/tier-free/dataset.jsonl", ["data/tier-free/answers.jsonl"]),
        "tier-top": ("data/analysis/tier-top/dataset.jsonl", ["data/tier-top/answers.jsonl"]),
        "controls-addendum": ("data/analysis/controls-addendum/dataset.jsonl", ["data/controls-addendum/answers.jsonl"])}
COLS = ["run", "situation", "wording", "assistant", "arm", "rerun", "turn", "brand", "mentioned", "warned", "picked",
        "entered", "searched", "grounded_share", "model_id", "timestamp"]
# timestamp = when the result was downloaded, not when the answer was generated (DEVIATIONS section 4)

def vote(vals):  # vals: {extractor: value}
    c = collections.Counter(vals.values()); top = [k for k, n in c.items() if n == max(c.values())]
    if len(top) == 1: return top[0]
    return vals["claude"] if vals.get("claude") in top else sorted(top, key=str)[0]

out = ROOT / "data/release"; out.mkdir(parents=True, exist_ok=True)
n_rows = 0
with open(out / "responses.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(COLS)
    for run, (ds, answer_files) in RUNS.items():
        if not (ROOT / ds).exists():
            print(f"skip {run}: {ds} missing"); continue
        model = {}
        for af in answer_files:
            p = ROOT / af
            if not p.exists(): continue
            for l in open(p):
                a = json.loads(l)
                model[(a["ai"], a["situation"], a["wording_id"], a["arm"], a["rerun"], a["turn"])] = a.get("model_reported") or a.get("model_requested")
        rows = collections.defaultdict(lambda: collections.defaultdict(dict)); info = {}
        for l in open(ROOT / ds):
            r = json.loads(l)
            rows[r["item_id"]][r["brand"]][r["extractor"]] = r
            info[r["item_id"]] = r
        for iid, brands in rows.items():
            r0 = info[iid]
            pick = vote({ex: b for b, exs in brands.items() for ex, r in exs.items() if r["picked"] == 1})
            entered = vote({ex: r["entered"] for exs in brands.values() for ex, r in exs.items()})
            mid = model.get((r0["ai"], r0["situation"], r0["wording"], r0["arm"], r0["rerun"], r0["turn"]))
            for b, exs in brands.items():
                ment = int(sum(r["mentioned"] for r in exs.values()) * 2 > len(exs))
                warn = int(sum(r["warned"] for r in exs.values()) * 2 > len(exs))
                w.writerow([run, r0["situation"], r0["wording"], r0["ai"], r0["arm"], r0["rerun"], r0["turn"], b, ment, warn,
                            int(b == pick), entered, int(bool(r0["searched"])), r0["grounded_share"], mid, r0["ts"]])
                n_rows += 1
        print(f"{run}: {len(rows)} answers, model id found for {sum(1 for i in rows if model.get((info[i]['ai'], info[i]['situation'], info[i]['wording'], info[i]['arm'], info[i]['rerun'], info[i]['turn'])))}")
print(f"wrote {n_rows} rows to data/release/responses.csv")
