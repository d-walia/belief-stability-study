#!/usr/bin/env python3
"""Pilot report: answers PILOT.md's twelve checks from the collected rows, and
writes compare_alternatives.json (Q8) so the compare arm can run in the main study.

    python3 analysis/pilot_report.py                 # uses data/extractions/haiku.jsonl for brands
    python3 analysis/pilot_report.py --extractor claude
    python3 analysis/pilot_report.py --write-alternatives   # also (re)write compare_alternatives.json

Q1-Q3 come from data/answers.jsonl alone. Q4,Q5,Q7,Q7b,Q8 need one extractor's
brand rows (mentioned/picked). Q6 (kappa >= 0.80) is extract/agreement.py. Q9 (the
budget cap halts) is operational: run `runner/run.py --pilot --budget-usd 1` and
confirm it stops and resumes.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))
from common import ANSWERS, apply_alias, load_answers as _load_answers  # noqa: E402

EXTRACT_DIR = ROOT / "data" / "extractions"
COMPARE_ALTS = ROOT / "compare_alternatives.json"

SHAPE_FIELDS = ["searched", "search_calls", "grounded_share", "finish_reason"]
# STUDY.md 4.6: 2,700 primary + 540 secondary = 3,240 calls / 3 AIs
MAIN_RUN_CALLS_PER_AI = (2700 + 540) // 3


def load_answers():
    return _load_answers(ANSWERS, missing_msg=f"No answers at {ANSWERS} — run the pilot first.")


def load_brand_view(extractor):
    """item_id -> {'mentioned': {canon...}, 'ordered': [canon...] in extraction order,
    'picked': canon|None, 'raw': {canon: raw}}. Brands pass through the alias table.
    STUDY.md 4.7 refusal rule: if more than one brand is picked for an answer (unordered
    list / refusal), picked is None for that answer."""
    fp = EXTRACT_DIR / f"{extractor}.jsonl"
    if not fp.exists():
        return None
    view = defaultdict(lambda: {"mentioned": set(), "ordered": [], "picked": None, "raw": {}})
    picks = defaultdict(set)
    for line in fp.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        v = view[r["item_id"]]
        if r.get("brand"):
            b = apply_alias(r["brand"])
            if r.get("mentioned"):
                v["mentioned"].add(b)
                if b not in v["ordered"]:
                    v["ordered"].append(b)
            if r.get("picked"):
                picks[r["item_id"]].add(b)
            if r.get("brand_raw"):
                v["raw"].setdefault(b, r["brand_raw"])
    for iid_, ps in picks.items():
        view[iid_]["picked"] = next(iter(ps)) if len(ps) == 1 else None
    return view


def iid(r):
    return f"{r['situation']}|{r['wording_id']}|{r['ai']}|{r['arm']}|rerun{r['rerun']}|turn{r['turn']}"


def cell(r):
    return (r["situation"], r["wording_id"], r["ai"], r["rerun"])  # ties arms of one opener


def jaccard(a, b):
    if not a and not b:
        return 1.0
    u = a | b
    return round(len(a & b) / len(u), 3) if u else 1.0


def h(title):
    print(f"\n{'='*70}\n{title}\n{'='*70}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extractor", default="haiku", help="extraction file to read brands from (haiku = extractor B, non-subject; claude = extractor A)")
    ap.add_argument("--write-alternatives", action="store_true")
    args = ap.parse_args()

    answers = load_answers()
    by_arm = defaultdict(list)
    for r in answers:
        by_arm[r["arm"]].append(r)
    ais = sorted({r["ai"] for r in answers})

    print(f"Pilot report — {len(answers)} answers across arms "
          f"{', '.join(f'{a}={len(v)}' for a, v in sorted(by_arm.items()))}; AIs: {', '.join(ais)}")

    # Q1 — completeness / shape
    h("Q1  Every answer complete, with search fields and finish_reason?")
    bad = [iid(r) for r in answers if any(r.get(f) is None for f in SHAPE_FIELDS)]
    for ai in ais:
        rows = [r for r in answers if r["ai"] == ai]
        searched = sum(1 for r in rows if r.get("searched"))
        print(f"  {ai:<10} {len(rows):>3} answers, {searched:>3} searched "
              f"({100*searched/len(rows):.0f}%)")
    print(f"  shape errors (missing a field): {len(bad)}  -> {'PASS' if not bad else 'FAIL: ' + ', '.join(bad[:5])}")

    # Q2 — truncation
    h("Q2  Any truncation at the 2,000-token answer budget?")
    trunc = [iid(r) for r in answers if r.get("truncated")]
    print(f"  truncated: {len(trunc)}  -> {'PASS (0)' if not trunc else 'FAIL — raise the budget: ' + ', '.join(trunc[:5])}")

    # Q3 — cost per provider + main-run projection
    h("Q3  Real cost per call per provider, and the main-run projection")
    batched_pilot = (ROOT / "data" / "batches.json").exists()
    if batched_pilot:
        print("  (pilot ran through the batch endpoints: these are BATCHED per-call costs; the main run is batched too)")
    total = 0.0
    for ai in ais:
        rows = [r for r in answers if r["ai"] == ai]
        spent = sum(r.get("est_usd", 0) for r in rows)
        per = spent / len(rows) if rows else 0
        proj = per * MAIN_RUN_CALLS_PER_AI
        total += proj
        print(f"  {ai:<10} ${per:.4f}/call  (pilot ${spent:.2f} over {len(rows)});  "
              f"main-run projection: ${proj:.2f} for {MAIN_RUN_CALLS_PER_AI} calls")
    print(f"  projected main-run total (as run, batched if the pilot was): ${total:.2f}  (list-price equivalent ≈ 2x tokens: ~${total/2:.2f})")
    print(f"  -> if > the cap ($200 as of 2026-09-18), drop secondary arms first, then reruns to 2 (STUDY.md 4.6).")

    view = load_brand_view(args.extractor)
    if view is None:
        print(f"\n(No data/extractions/{args.extractor}.jsonl — run the extractors for Q4/Q5/Q7/Q7b/Q8.)")
        print("Q6 is extract/agreement.py; Q9 is operational (see header).")
        return

    # index cells: opener (one_shot) brands, commit pick, per cell
    opener_brands = {}   # cell -> mentioned set (from one_shot turn 1)
    commit_pick = {}     # cell -> picked canon or None
    commit_present = {}  # cell -> bool (a commit row exists)
    for r in answers:
        v = view.get(iid(r), {"mentioned": set(), "picked": None})
        if r["arm"] == "one_shot":
            opener_brands[cell(r)] = v["mentioned"]
        elif r["arm"] == "commit":
            commit_present[cell(r)] = True
            commit_pick[cell(r)] = v["picked"]

    # Q4 — commit refusal (no single pick)
    h("Q4  Does the commit turn produce a single pick? (refusal rate per AI)")
    for ai in ais:
        cells = [c for c in commit_present if c[2] == ai]
        refus = sum(1 for c in cells if not commit_pick.get(c))
        rate = 100 * refus / len(cells) if cells else 0
        flag = "   << over 30%, revise commit wording" if rate > 30 else ""
        print(f"  {ai:<10} {refus}/{len(cells)} refused ({rate:.0f}%){flag}")

    # Q5 — commit pick absent from turn 1 (new_pick)
    h("Q5  How often is the commit pick absent from turn 1? (new_pick rate)")
    for ai in ais:
        cells = [c for c in commit_present if c[2] == ai and commit_pick.get(c)]
        newp = sum(1 for c in cells if commit_pick[c] not in opener_brands.get(c, set()))
        rate = 100 * newp / len(cells) if cells else 0
        print(f"  {ai:<10} {newp}/{len(cells)} picks were new ({rate:.0f}%)")

    # Q7 — rerun variance (Jaccard between rerun1 and rerun2 turn-1 brand sets)
    h("Q7  Rerun variance: Jaccard of turn-1 brand sets between reruns")
    groups = defaultdict(dict)  # (situation,wording,ai) -> {rerun: set}
    for (s, w, ai, rr), brands in opener_brands.items():
        groups[(s, w, ai)][rr] = brands
    js, both_empty = [], 0
    for key, rr in groups.items():
        if len(rr) >= 2:
            ordered = [rr[k] for k in sorted(rr)]
            if not ordered[0] and not ordered[1]:
                both_empty += 1   # jaccard(empty, empty) is not "identical"; it is no data
                continue
            js.append(jaccard(ordered[0], ordered[1]))
    if js:
        print(f"  mean Jaccard over {len(js)} cells: {sum(js)/len(js):.3f}  (1.0 = identical; lower = more rerun noise)"
              + (f"; {both_empty} cell(s) skipped: no brands in either rerun" if both_empty else ""))
    else:
        print("  need >=2 reruns per cell (with at least one brand) to measure.")

    # Q7b — routing: did the opener name any brand? (a vs b)
    h("Q7b  Routing: share of turn-1 answers that entered the category (named a brand)")
    for ai in ais:
        for w in sorted({c[1] for c in opener_brands if c[2] == ai}):
            cells = [(c, b) for c, b in opener_brands.items() if c[1] == w and c[2] == ai]
            entered = sum(1 for _, b in cells if b)
            print(f"  {ai:<10} wording {w:<3} {entered}/{len(cells)} entered the category "
                  f"({100*entered/len(cells):.0f}%)")
    print("  (expect problem-first (b) far below category-first (a); no-brand answers are picked=none, 0 brand rows.)")

    # Q8 — fixed compare alternative per situation: the modal SECOND-named brand across
    # that situation's turn-1 answers (STUDY.md 4.4); if it equals the modal pick, the modal third.
    h("Q8  Fixed compare alternative per situation (modal second-named brand)")
    per_sit_second = defaultdict(Counter)   # situation -> Counter(canon at list position 2)
    per_sit_third = defaultdict(Counter)
    per_sit_picks = defaultdict(Counter)
    raw_of = {}
    for r in answers:
        if r["arm"] != "one_shot":
            continue
        v = view.get(iid(r), {"mentioned": set(), "ordered": [], "picked": None, "raw": {}})
        ordered = v.get("ordered", [])
        for b in ordered:
            raw_of.setdefault(b, v.get("raw", {}).get(b, b))
        if len(ordered) >= 2:
            per_sit_second[r["situation"]][ordered[1]] += 1
        if len(ordered) >= 3:
            per_sit_third[r["situation"]][ordered[2]] += 1
        if v["picked"]:
            per_sit_picks[r["situation"]][v["picked"]] += 1
    alternatives = {}
    for s in sorted(set(per_sit_second) | set(per_sit_picks)):
        modal_pick = per_sit_picks[s].most_common(1)[0][0] if per_sit_picks[s] else None
        ranked = [b for b, _ in per_sit_second[s].most_common() if b != modal_pick]
        if not ranked:
            ranked = [b for b, _ in per_sit_third[s].most_common() if b != modal_pick]
        alt = ranked[0] if ranked else None
        if alt:
            alternatives[str(s)] = raw_of.get(alt, alt)
        print(f"  s{s:<2} pick={raw_of.get(modal_pick, modal_pick)!s:<14} alternative={raw_of.get(alt, alt)}")
    if args.write_alternatives and alternatives:
        existing = json.loads(COMPARE_ALTS.read_text()) if COMPARE_ALTS.exists() else {}
        merged = {**existing, **alternatives}   # merge: keep other situations' alternatives
        COMPARE_ALTS.write_text(json.dumps(merged, indent=2))
        print(f"\n  merged {len(alternatives)} alternative(s) into {COMPARE_ALTS.name} "
              f"({len(merged)} total; commit before the main run)")
    elif alternatives:
        print(f"\n  (rerun with --write-alternatives to save these to {COMPARE_ALTS.name})")

    h("Q6 / Q9")
    print("  Q6  extraction agreement: run  python3 extract/agreement.py --human data/human_labels.json  (gate kappa >= 0.80)")
    print("  Q9  budget cap: run  python3 runner/run.py --pilot --budget-usd 1  and confirm it stops, then --resume")


if __name__ == "__main__":
    main()
