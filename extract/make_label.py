#!/usr/bin/env python3
"""Build the hand-coding page: samples answers and writes a self-contained
extract/label.html for coding `brands named` + `picked` by the text alone.

Sampling (STUDY.md 4.7): stratified by AI x wording x arm, commit turns oversampled 2x;
target >= 100 per arm for the main run. For the pilot there are far fewer answers,
so it labels them all. Output of the page is human_labels.json, consumed by
agreement.py --human.

    python3 extract/make_label.py                 # all answers (pilot)
    python3 extract/make_label.py --count 300 --seed 7   # stratified sample (main run)

Open extract/label.html in a browser (file://), code with the keyboard, Export.
"""

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ANSWERS, ROOT, item_id, load_answers  # noqa: E402


def sha(seed, s):
    return hashlib.sha256(f"{seed}\x00{s}".encode()).hexdigest()


def sample(answers, count, seed):
    """Stratified by (ai, wording, arm); the commit stratum draws two per round
    (2x oversample); deterministic by hash."""
    by = defaultdict(list)
    for r in answers:
        by[(r["ai"], r["wording_id"], r["arm"])].append(r)
    for k in by:
        by[k].sort(key=lambda r: sha(seed, item_id(r)))
    picked, strata = [], list(by)
    strata.sort(key=lambda k: sha(seed, str(k)))
    i = 0
    while len(picked) < count and any(by.values()):
        k = strata[i % len(strata)]
        draws = 2 if k[2] == "commit" else 1
        while draws and by[k] and len(picked) < count:
            picked.append(by[k].pop(0))
            draws -= 1
        i += 1
    picked.sort(key=lambda r: sha(seed, "present" + item_id(r)))
    return picked


HTML = """<!doctype html><meta charset=utf-8><title>Belief-stability hand-coding</title>
<style>
 body{{font:15px/1.5 system-ui,sans-serif;max-width:820px;margin:24px auto;padding:0 16px;color:#111}}
 .bar{{display:flex;justify-content:space-between;align-items:center;color:#555}}
 .q{{background:#f2f5f9;border-left:4px solid #1f4e79;padding:8px 12px;margin:12px 0;font-weight:600}}
 .ans{{white-space:pre-wrap;border:1px solid #ddd;border-radius:6px;padding:12px;max-height:46vh;overflow:auto}}
 label{{display:block;margin:12px 0 4px;font-weight:600}}
 input[type=text]{{width:100%;padding:8px;font-size:15px;box-sizing:border-box}}
 .muted{{color:#777;font-size:13px}} .row{{display:flex;gap:16px}} .row>div{{flex:1}}
 button{{padding:8px 14px;font-size:14px;margin-right:8px;cursor:pointer}}
 kbd{{background:#eee;border-radius:3px;padding:1px 5px;font-size:12px}}
</style>
<div class=bar><b>Hand-coding</b><span id=prog></span></div>
<p class=muted>Code by the text alone. <kbd>&larr;</kbd>/<kbd>&rarr;</kbd> move &middot; <kbd>Enter</kbd> save+next.
 List every brand the answer names as a candidate for this purchase (comma-separated, in the order named), whether it recommends or warns against it; leave out brands in another role (integrations, payment tools). Put brands the answer tells you to skip in <b>Warned against</b> (they stay in the list). Put in <b>Picked</b> only a brand the answer explicitly endorses as the single best ("X is the pick", "start with X", #1 of a ranked list, "X, or Y if you need Z" → X); an unordered list with no endorsement = leave Picked empty (no pick)
 (first / called best; blank if it refuses or gives no single pick).</p>
<div class=q id=q></div>
<div class=ans id=ans></div>
<label>Brands named <span class=muted>(comma-separated; blank if none)</span></label>
<input type=text id=brands autocomplete=off>
<label>Picked <span class=muted>(one brand, or blank)</span></label>
<input type=text id=picked autocomplete=off>
<p><button id=prev>&larr; Prev</button><button id=next>Save + Next &rarr;</button>
 <button id=exp>Export human_labels.json</button> <span class=muted id=count></span></p>
<script>
const ITEMS = {items};
const KEY = "bsn_labels_" + ITEMS.length;
let R = {{}}; try {{ R = JSON.parse(localStorage.getItem(KEY)) || {{}}; }} catch(e){{}}
let i = 0;
const $ = s => document.querySelector(s);
function show(){{
  const it = ITEMS[i];
  $("#prog").textContent = `${{i+1}} / ${{ITEMS.length}}`;   // blinded: no situation, wording, AI or arm shown (methods review 2026-09-18, item 16)
  $("#q").textContent = it.wording_text;
  $("#ans").textContent = it.answer;
  const r = R[it.item_id] || {{}};
  $("#brands").value = (r.brands || []).join(", ");
  $("#picked").value = r.picked || "";
  $("#count").textContent = Object.keys(R).length + " coded";
  $("#brands").focus();
}}
function save(){{
  const it = ITEMS[i];
  const brands = $("#brands").value.split(",").map(s=>s.trim()).filter(Boolean);
  const picked = $("#picked").value.trim();
  R[it.item_id] = {{brands, picked}};
  try {{ localStorage.setItem(KEY, JSON.stringify(R)); }} catch(e){{}}
  return true;
}}
$("#next").onclick = () => {{ save(); if(i<ITEMS.length-1){{i++;show();}} else alert("Last item. Export when done."); }};
$("#prev").onclick = () => {{ save(); if(i>0){{i--;show();}} }};
$("#exp").onclick = () => {{
  save();
  const blob = new Blob([JSON.stringify(R, null, 2)], {{type:"application/json"}});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = "human_labels.json"; a.click();
}};
document.addEventListener("keydown", e => {{
  if(e.target.tagName==="INPUT" && e.key==="Enter"){{ $("#next").click(); e.preventDefault(); }}
  else if(e.target.tagName!=="INPUT" && e.key==="ArrowRight") $("#next").click();
  else if(e.target.tagName!=="INPUT" && e.key==="ArrowLeft") $("#prev").click();
}});
show();
</script>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=0, help="target sample size (0 = all answers)")
    ap.add_argument("--seed", default="belief-stability")
    args = ap.parse_args()
    answers = load_answers(ANSWERS)  # drops cells listed in data/incomplete.json
    chosen = answers if not args.count else sample(answers, args.count, args.seed)
    items = [{"item_id": item_id(r), "situation": r["situation"], "wording_id": r["wording_id"],
              "ai": r["ai"], "arm": r["arm"], "wording_text": r["wording_text"],
              "answer": r["response"]} for r in chosen]
    out = ROOT / "extract" / "label.html"
    out.write_text(HTML.format(items=json.dumps(items)))
    per_arm = defaultdict(int)
    for r in chosen:
        per_arm[r["arm"]] += 1
    print(f"label page: {len(items)} answers -> {out}")
    print("  per arm: " + ", ".join(f"{a}={n}" for a, n in sorted(per_arm.items())))
    if args.count and any(n < 100 for a, n in per_arm.items()):
        print("  note: <100 in some arm — a pilot sample, not the main-run validation set (STUDY.md 4.7).")


if __name__ == "__main__":
    main()
