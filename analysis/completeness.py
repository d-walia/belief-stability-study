#!/usr/bin/env python3
"""Conversation-completeness gate for the belief-stability run.

    python3 analysis/completeness.py [data/answers.jsonl]

A batched, resumable run can leave a conversation half-finished (turn 1 saved, the
follow-up lost when a batch expired or a call failed). Such a row set must be DROPPED
as a unit, never half-counted (STUDY.md 4.7, PILOT.md checks 10-12). This script reads
the answers file and reports, per cell (situation, wording, AI, rerun), which arms are
present and which conversations are incomplete:

  commit   needs the one_shot turn-1 answer (t1) AND the commit answer (t2)
  doubt    needs commit AND the doubt answer
  compare  needs commit AND the compare answer

It prints the incomplete list and a per-arm complete/incomplete count, writes
`data/incomplete.json` (the cells the analysis must exclude), and exits 1 if any
conversation is incomplete so it can gate the pipeline. Refire the missing turns with
`runner/run.py --resume` (turn 1 is reused from disk, not re-paid), then re-run this.

No network, no tokens — pure bookkeeping over the local file.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ROOT / "data" / "answers.jsonl"

# arm -> the arms that must also be present for it to count as a complete conversation
NEEDS = {"one_shot": ["one_shot"],
         "one_shot_forced": ["one_shot_forced"],
         "commit": ["one_shot", "commit"],
         "doubt": ["one_shot", "commit", "doubt"],
         "compare": ["one_shot", "commit", "compare"]}


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not path.exists():
        sys.exit(f"no answers file at {path}")
    cells = defaultdict(set)   # (sit,wid,ai,rr) -> set of arms present
    for line in path.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("truncated") or not (r.get("response") or "").strip():
                continue   # a cut-off or empty turn is absent, not present (methods review 2026-09-18, item 24)
            cells[(r["situation"], r["wording_id"], r["ai"], r["rerun"])].add(r["arm"])

    complete = defaultdict(int)
    incomplete = []            # (cell, arm, missing arms)
    for cell, present in sorted(cells.items()):
        for arm in present:
            missing = [a for a in NEEDS[arm] if a not in present]
            if missing:
                incomplete.append({"situation": cell[0], "wording_id": cell[1], "ai": cell[2],
                                   "rerun": cell[3], "arm": arm, "missing": missing})
            else:
                complete[arm] += 1

    print(f"{len(cells)} cells in {path.name}")
    for arm in ("one_shot", "one_shot_forced", "commit", "doubt", "compare"):
        inc = sum(1 for x in incomplete if x["arm"] == arm)
        if complete[arm] or inc:
            print(f"  {arm:16s} complete {complete[arm]:4d}   incomplete {inc}")
    out = path.parent / "incomplete.json"      # next to the answers file (the test suite passes a temp path)
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(incomplete, indent=2))
    if incomplete:
        print(f"\n{len(incomplete)} incomplete conversation-arm(s) -> data/incomplete.json (excluded from analysis)")
        print("Refire: python3 runner/run.py --resume   (turn 1 is reused from disk, not re-paid)")
        sys.exit(1)
    print("\nAll conversations complete.")


if __name__ == "__main__":
    main()
