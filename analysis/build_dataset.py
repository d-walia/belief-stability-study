#!/usr/bin/env python3
"""Build the analysis table for STUDY.md 4.7/4.8 from the raw answers, the two extractor
files and the adjudicated hand-coded sample.

    python3 analysis/build_dataset.py            # -> data/analysis/dataset.jsonl + cells.jsonl
    python3 analysis/build_dataset.py --answers data/tier-top/answers.jsonl \
        --extract-dir data/tier-top/extractions --out data/analysis/tier-top

Prints coverage and shape only. It never prints a pick rate, a coefficient or any
per-brand count, so running it is not an unblinding step.

Rows (dataset.jsonl): one per answer x extractor x brand for EVERY brand that AI named in that
situation in any arm, turn or extractor (STUDY.md 4.7: "every brand named anywhere in the run gets a 1
or 0"), so a brand an answer did not name is a 0 row, not a missing row; brand canonicalised through
data/aliases.json, plus one "__no_pick__" pseudo-brand row per answer x extractor (refusal rule).
(Fixed 2026-09-29: the first build emitted rows only for brands the answer mentioned, which made
Erho2 degenerate in the forced and commit arms; see STUDY.md decision log.) Columns:
  item_id, ai, situation, wording, wording_base (a2 -> a), arm, rerun, turn,
  extractor (claude | haiku | fable), brand, mentioned, warned, picked, first_listed,
  adjudicated (1 if this answer is in the hand-coded sample; both extractor rows then
  carry the human value and the raw extractor value sits in *_raw),
  mentioned_raw, warned_raw, picked_raw,
  entered (this answer named >= 1 brand, per the extractor),
  floor05, floor02, floor10 (brand passes the per-AI x situation mention floor),
  searched, search_calls, grounded_share, stratum (memory | mixed | web), ts, day.

Cells (cells.jsonl): one per answer x extractor with the nominal pick label (the picked
brand or "__no_pick__"), entered flag and the retrieval fields, for Krippendorff's alpha.
"""
import argparse, json, sys, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))
from common import canon_name, apply_alias  # noqa: E402

NO_PICK = "__no_pick__"


def canon(b):
    c = canon_name(b) if b else ""
    return apply_alias(c) if c else ""


def load_jsonl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", default=str(ROOT / "data" / "answers.jsonl"))
    ap.add_argument("--extract-dir", default=str(ROOT / "data" / "extractions"))
    ap.add_argument("--human", default=str(ROOT / "data" / "human_labels.json"),
                    help="adjudicated hand-coded labels; pass '' to skip")
    ap.add_argument("--out", default=str(ROOT / "data" / "analysis"))
    ap.add_argument("--openers-dir", default=str(ROOT / "data" / "commit-openers" / "extractions"),
                    help="extractor files for the commit turn-1 openers; gives commit cells a t1_entered flag")
    a = ap.parse_args()
    # main-run hand labels and opener flags share item_ids with the tier-check answer sets; never apply them to another answer file
    if Path(a.answers).resolve() != (ROOT / "data" / "answers.jsonl").resolve():
        if a.human and Path(a.human).resolve() == (ROOT / "data" / "human_labels.json").resolve():
            a.human = ""
        if a.openers_dir and Path(a.openers_dir).resolve() == (ROOT / "data" / "commit-openers" / "extractions").resolve():
            a.openers_dir = ""
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    # --- commit openers: per extractor, did turn 1 name any brand? (STUDY.md 4.8, methods item 10) ---
    t1 = {}  # (extractor, commit item_id) -> 0/1
    t1_brands = {}  # (extractor, commit item_id) -> canonical brands named at turn 1 (for "commit pick absent from turn 1")
    if a.openers_dir and Path(a.openers_dir).exists():
        for fp in sorted(Path(a.openers_dir).glob("*.jsonl")):
            by = collections.defaultdict(int); named = collections.defaultdict(set)
            for r in load_jsonl(fp):
                m = int(r.get("mentioned", 0) or 0) | int(r.get("warned", 0) or 0) | int(r.get("picked", 0) or 0)  # same rule as the main view
                by[r["item_id"]] |= m
                b = canon(r.get("brand") or r.get("brand_raw"))
                if m and b:
                    named[r["item_id"]].add(b)
            for iid, v in by.items():
                t1[(fp.stem, iid.replace("|turn1", "|turn2"))] = v
                t1_brands[(fp.stem, iid.replace("|turn1", "|turn2"))] = named[iid]
        print(f"commit openers: {len({k[1] for k in t1})} answers with a turn-1 flag from {sorted({k[0] for k in t1})}")

    # --- answers: one record per item ---
    answers = {}
    for r in load_jsonl(a.answers):
        iid = f"{r['situation']}|{r['wording_id']}|{r['ai']}|{r['arm']}|rerun{r['rerun']}|turn{r['turn']}"
        gs = r.get("grounded_share")
        stratum = "memory" if not r.get("searched") else ("web" if (gs or 0) >= 0.5 else "mixed")
        answers[iid] = dict(
            item_id=iid, ai=r["ai"], situation=r["situation"], wording=r["wording_id"],
            wording_base=r.get("paraphrase_of") or r["wording_id"], arm=r["arm"],
            rerun=r["rerun"], turn=r["turn"], searched=bool(r.get("searched")),
            search_calls=r.get("search_calls", 0), grounded_share=gs, stratum=stratum,
            ts=r.get("ts"), day=(r.get("ts") or "")[:10])
    print(f"answers: {len(answers)}")

    # --- extractors: per item x extractor -> ordered brand rows ---
    ext = collections.defaultdict(lambda: collections.defaultdict(list))  # extractor -> item -> rows
    for fp in sorted(Path(a.extract_dir).glob("*.jsonl")):
        name = fp.stem
        for r in load_jsonl(fp):
            ext[name][r["item_id"]].append(r)
    for name, by in ext.items():
        missing = set(answers) - set(by)
        print(f"extractor {name}: {len(by)} answers covered, {len(missing)} missing")
        if missing:
            print("   e.g.", sorted(missing)[:3])

    def extractor_view(rows):
        """rows for one item -> {brand: {mentioned, warned, picked}}, first_listed, in order."""
        view, order = {}, []
        for r in rows:
            b = canon(r.get("brand") or r.get("brand_raw"))
            if not b:
                continue
            v = view.setdefault(b, {"mentioned": 0, "warned": 0, "picked": 0})
            if b not in order:
                order.append(b)
            v["mentioned"] |= int(r.get("mentioned", 0)) | int(r.get("warned", 0)) | int(r.get("picked", 0))  # warned or picked implies mentioned
            v["warned"] |= int(r.get("warned", 0))
            v["picked"] |= int(r.get("picked", 0))
        # coding rule (STUDY.md 4.7): two or more brands picked with no order = no pick
        if sum(v["picked"] for v in view.values()) > 1:
            for v in view.values():
                v["picked"] = 0
        return view, (order[0] if order else NO_PICK)

    # --- human adjudication ---
    human = {}
    if a.human and Path(a.human).exists():
        raw = json.loads(Path(a.human).read_text())
        for iid, rec in raw.items():
            warned = {canon(b) for b in rec.get("warned", []) if canon(b)}
            picked = canon(rec.get("picked")) if rec.get("picked") else ""
            view, order = {}, []
            for b in rec.get("brands", []):
                c = canon(b)
                if not c or c in view:
                    continue
                order.append(c)
                view[c] = {"mentioned": 1, "warned": int(c in warned), "picked": int(c == picked)}
            if picked and picked not in view:
                view[picked] = {"mentioned": 1, "warned": 0, "picked": 1}
            human[iid] = (view, order[0] if order else NO_PICK)
        print(f"human adjudicated answers: {len(human)} ({len(set(human) & set(answers))} in this answer set)")
        # Adjudication by vote (2026-10-05, Dhruv's rule, set before any result on the new labels): the pick is the
        # majority of four votes, the hand label plus the three extractors' picks; a tie goes to the hand label.
        # Only the pick changes; the hand-coded mention and warning sets are kept (a voted-in brand counts as mentioned).
        n_changed = 0
        for iid, (view, first) in list(human.items()):
            if iid not in answers:
                continue
            hp = next((b for b, v in view.items() if v["picked"]), NO_PICK)
            votes = [hp] + [next((b for b, v in extractor_view(ext[n][iid])[0].items() if v["picked"]), NO_PICK) for n in sorted(ext) if iid in ext[n]]
            cnt = collections.Counter(votes); top = max(cnt.values()); winners = [b for b, k in cnt.items() if k == top]
            win = hp if hp in winners else winners[0] if len(winners) == 1 else hp
            if win != hp:
                view = {b: dict(v, picked=0) for b, v in view.items()}
                if win != NO_PICK:
                    view.setdefault(win, {"mentioned": 1, "warned": 0, "picked": 0})
                    view[win].update(mentioned=1, picked=1)
                human[iid] = (view, first if first != NO_PICK else win); n_changed += 1
        print(f"hand labels changed by the four-vote rule: {n_changed}")

    # --- per-AI x situation brand floor (mentions across all arms/turns, any extractor; or picked once) ---
    ment = collections.Counter(); picked_once = set(); n_ans = collections.Counter()
    for name, by in ext.items():
        for iid, rows in by.items():
            if iid not in answers:
                continue
            ai, sit = answers[iid]["ai"], answers[iid]["situation"]
            n_ans[(ai, sit, name)] += 1
            view, _ = human.get(iid, (None, None)) if iid in human else (None, None)
            if view is None:
                view, _ = extractor_view(rows)
            for b, v in view.items():
                if v["mentioned"]:
                    ment[(ai, sit, name, b)] += 1
                if v["picked"]:
                    picked_once.add((ai, sit, b))
    n_ext = max(1, len(ext))
    union = collections.defaultdict(set)   # (ai, situation) -> every brand any extractor or the human named there
    for name, by in ext.items():
        for iid, rows in by.items():
            if iid in answers:
                key = (answers[iid]["ai"], answers[iid]["situation"])
                union[key] |= set(extractor_view(rows)[0])
                if iid in human:
                    union[key] |= set(human[iid][0])
    print(f"brand grid: {sum(len(v) for v in union.values())} brand slots over {len(union)} AI x situation cells "
          f"(mean {sum(len(v) for v in union.values()) / max(1, len(union)):.1f} brands per cell)")
    share = collections.defaultdict(float)
    for (ai, sit, name, b), k in ment.items():
        share[(ai, sit, b)] += k / n_ans[(ai, sit, name)] / n_ext  # mean share over extractors

    def floor(ai, sit, b, thr):
        return int(share.get((ai, sit, b), 0) >= thr or (ai, sit, b) in picked_once)

    # --- emit ---
    n_rows = n_cells = 0
    with open(out / "dataset.jsonl", "w") as fd, open(out / "cells.jsonl", "w") as fc:
        for name in sorted(ext):
            for iid, ans in answers.items():
                rows = ext[name].get(iid)
                if rows is None:
                    continue
                raw_view, raw_first = extractor_view(rows)
                if iid in human:
                    view, first = human[iid]; adj = 1
                else:
                    view, first = raw_view, raw_first; adj = 0
                entered = int(any(v["mentioned"] for v in view.values()))
                pick = next((b for b, v in view.items() if v["picked"]), NO_PICK)
                t1e = t1.get((name, iid)) if ans["arm"] == "commit" else entered
                # commit only: 1 if the turn-2 pick was named at turn 1, 0 if absent, -1 if no pick or not a commit cell
                t1b = t1_brands.get((name, iid))
                pick_in_t1 = (int(pick in t1b) if (ans["arm"] == "commit" and t1b is not None and pick != NO_PICK) else -1)
                base = dict(ans, extractor=name, adjudicated=adj, entered=entered,
                            t1_entered=(t1e if t1e is not None else -1), first_listed=first)
                brands = union[(ans["ai"], ans["situation"])]
                assert brands >= set(view) | set(raw_view)
                for b in sorted(brands):
                    v = view.get(b, {"mentioned": 0, "warned": 0, "picked": 0})
                    rv = raw_view.get(b, {"mentioned": 0, "warned": 0, "picked": 0})
                    fd.write(json.dumps(dict(base, brand=b, mentioned=v["mentioned"], warned=v["warned"],
                                             picked=v["picked"], mentioned_raw=rv["mentioned"],
                                             warned_raw=rv["warned"], picked_raw=rv["picked"],
                                             floor05=floor(ans["ai"], ans["situation"], b, .05),
                                             floor02=floor(ans["ai"], ans["situation"], b, .02),
                                             floor10=floor(ans["ai"], ans["situation"], b, .10))) + "\n")
                    n_rows += 1
                fd.write(json.dumps(dict(base, brand=NO_PICK, mentioned=0, warned=0,
                                         picked=int(pick == NO_PICK), mentioned_raw=0, warned_raw=0,
                                         picked_raw=int(not any(v["picked"] for v in raw_view.values())),
                                         floor05=1, floor02=1, floor10=1)) + "\n")
                n_rows += 1
                fc.write(json.dumps(dict(base, pick=pick, pick_in_t1=pick_in_t1, pick_raw=next(
                    (b for b, v in raw_view.items() if v["picked"]), NO_PICK))) + "\n")
                n_cells += 1
    print(f"wrote {out/'dataset.jsonl'}: {n_rows} brand rows; {out/'cells.jsonl'}: {n_cells} answer x extractor cells")
    # structural check (registered object): every answer x extractor in an AI x situation carries the same brand rows
    grid = collections.defaultdict(set); seen = collections.defaultdict(set)
    for r in load_jsonl(out / "dataset.jsonl"):
        grid[(r["ai"], r["situation"])].add(r["brand"]); seen[(r["ai"], r["situation"], r["item_id"], r["extractor"])].add(r["brand"])
    bad = sum(1 for k, v in seen.items() if v != grid[k[:2]])
    print(f"grid check: {len(seen)} answer x extractor cells, {bad} with a brand set differing from their AI x situation grid"
          + (" (FAIL)" if bad else " (ok)"))
    print("coverage by arm x extractor (cells):",
          dict(collections.Counter((answers[iid]["arm"], name) for name in ext for iid in ext[name] if iid in answers)))


if __name__ == "__main__":
    main()
