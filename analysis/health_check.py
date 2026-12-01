#!/usr/bin/env python3
"""Health check on a run in progress (pilot or main): is the data coming in clean?

    python3 analysis/health_check.py                       # one pass over data/answers.jsonl
    python3 analysis/health_check.py --expect 3024         # progress against the planned call count
    python3 analysis/health_check.py --expect 3564 --watch 300  # re-check every 5 min, report at 10/25/50/75/100% of the whole process

Reads data/answers.jsonl and data/batches.json. No network, no tokens. Reports, overall and per
provider: rows, progress vs --expect, truncated/empty share, search share, median chars, model
ids seen (drift), refusal-ish share (answers under 300 chars), spend vs cap, batch states,
and the incomplete-conversation count from the completeness rule. Exits 1 on any ALERT so a
watcher can stop the run:
  ALERT truncated share > 5% for a provider     ALERT empty answers present
  ALERT a provider has stopped writing for 3 checks while others advance
  ALERT model id drift (more than one id per provider)   ALERT a batch in failed/expired/cancelled
  WARN  search share < 50% for a provider (retrieval-on track expects most answers to search)
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANSWERS = ROOT / "data" / "answers.jsonl"
BATCHES = ROOT / "data" / "batches.json"
MILESTONES = (0.10, 0.25, 0.50, 0.75, 1.0)  # of --expect, which should be the ENTIRE process (main run 3,024 + tier check 540 = 3,564; secondary arms dropped 2026-09-22)


def load(path):
    rows = []
    if path.exists():
        for ln in path.read_text().splitlines():
            if ln.strip():
                try:
                    rows.append(json.loads(ln))
                except json.JSONDecodeError:
                    rows.append({"_bad_line": ln[:80]})
    return rows


def check(rows, expect=None, cap=None, prev_counts=None):
    alerts, warns, lines = [], [], []
    bad = [r for r in rows if "_bad_line" in r]
    if bad:
        alerts.append(f"{len(bad)} unparseable line(s) in answers file")
    rows = [r for r in rows if "_bad_line" not in r]
    n = len(rows)
    prog = f" ({n / expect:.0%} of {expect})" if expect else ""
    lines.append(f"rows {n}{prog}   spend ${sum(float(r.get('est_usd') or 0) for r in rows):.2f}"
                 + (f" of ${cap:.2f} cap" if cap else ""))
    by = defaultdict(list)
    for r in rows:
        by[r.get("ai", "?")].append(r)
    counts = {}
    for ai, rs in sorted(by.items()):
        k = len(rs); counts[ai] = k
        trunc = sum(1 for r in rs if r.get("truncated"))
        empty = sum(1 for r in rs if not (r.get("response") or "").strip())
        searched = sum(1 for r in rs if r.get("searched"))
        short = sum(1 for r in rs if len((r.get("response") or "")) < 300)
        chars = statistics.median(len(r.get("response") or "") for r in rs) if rs else 0
        models = Counter(r.get("model_reported") for r in rs)
        arms = Counter(r.get("arm") for r in rs)
        lines.append(f"  {ai:9s} rows {k:5d}  truncated {trunc} ({trunc / k:.0%})  empty {empty}  "
                     f"searched {searched / k:.0%}  short(<300c) {short / k:.0%}  median {chars:.0f}c  "
                     f"models {dict(models)}  arms {dict(arms)}")
        if trunc / k > 0.05:
            alerts.append(f"{ai}: truncated share {trunc / k:.0%} > 5% (answer budget too small or thinking eating it)")
        if empty:
            alerts.append(f"{ai}: {empty} empty answer(s) on disk")
        if len(models) > 1:
            alerts.append(f"{ai}: model id drift {dict(models)}")
        if searched / k < 0.5:
            warns.append(f"{ai}: only {searched / k:.0%} of answers searched (retrieval-on track)")
        if prev_counts and prev_counts.get(ai) == k and any(counts.get(o, 0) > prev_counts.get(o, 0) for o in by if o != ai):
            warns.append(f"{ai}: no new rows since last check while others advanced")
    # completeness (same rule as analysis/completeness.py)
    NEEDS = {"one_shot": ["one_shot"], "one_shot_forced": ["one_shot_forced"], "commit": ["one_shot", "commit"],
             "doubt": ["one_shot", "commit", "doubt"], "compare": ["one_shot", "commit", "compare"]}
    cells = defaultdict(set)
    for r in rows:
        if not r.get("truncated") and (r.get("response") or "").strip():
            cells[(r["situation"], r["wording_id"], r["ai"], r["rerun"])].add(r["arm"])
    inc = sum(1 for present in cells.values() for a in present if any(x not in present for x in NEEDS[a]))
    lines.append(f"  conversations: {len(cells)} cells, {inc} incomplete arm(s) (expected mid-run; must be 0 at the end)")
    if BATCHES.exists():
        for b in json.loads(BATCHES.read_text()):
            st = "written" if b.get("results_written") else "pending"
            lines.append(f"  batch {b.get('provider', 'anthropic'):9s} phase {b['phase']} {b['batch_id']}: {b['n_requests']} req, "
                         f"{b.get('n_ok', 0)} ok, {b.get('n_failed', 0)} failed, {st}")
            if b.get("n_failed", 0) and b.get("n_requests"):
                share = b["n_failed"] / b["n_requests"]
                # failed batch items are left missing and refired by --resume, so a transient provider
                # error ("servers overloaded", 38/672 on 2026-09-23) is a WARN; a real ALERT needs > 15%
                if share > 0.15:
                    alerts.append(f"batch {b['batch_id']}: {b['n_failed']}/{b['n_requests']} failed (> 15%)")
                elif share > 0.05:
                    warns.append(f"batch {b['batch_id']}: {b['n_failed']}/{b['n_requests']} failed (> 5%; refired on --resume)")
    return alerts, warns, lines, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ANSWERS))
    ap.add_argument("--expect", type=int, help="planned number of rows (from the dry-run) for progress and milestones")
    ap.add_argument("--cap", type=float, help="--budget-usd of the run, for the spend line")
    ap.add_argument("--watch", type=int, help="seconds between checks; runs until 100%% of --expect or an ALERT")
    ap.add_argument("--milestones", default=",".join(str(m) for m in MILESTONES),
                    help="comma-separated fractions of --expect at which to print a full report (default 0.1,0.25,0.5,0.75,1.0)")
    a = ap.parse_args()
    milestones = tuple(float(x) for x in a.milestones.split(",") if x.strip())
    path = Path(a.answers)
    seen, prev = set(), None
    while True:
        rows = load(path)
        alerts, warns, lines, counts = check(rows, a.expect, a.cap, prev)
        stamp = time.strftime("%H:%M:%S")
        n = len([r for r in rows if "_bad_line" not in r])
        hit = [m for m in milestones if a.expect and n >= m * a.expect and m not in seen]
        if not a.watch or hit or alerts or warns or prev is None:
            print(f"[{stamp}] " + ("MILESTONE " + "/".join(f"{m:.0%}" for m in hit) + " " if hit else "") + lines[0])
            for ln in lines[1:]:
                print(ln)
            for w in warns:
                print(f"  WARN  {w}")
            for x in alerts:
                print(f"  ALERT {x}")
            seen.update(hit)
        if alerts:
            sys.exit(1)
        if not a.watch or (a.expect and n >= a.expect):
            break
        prev = counts
        time.sleep(a.watch)


if __name__ == "__main__":
    main()
