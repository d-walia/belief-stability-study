#!/usr/bin/env python3
"""Belief-stability runner: ask each buying situation of each assistant, branch
the three arms from a single turn-1 answer, write one JSONL row per answer.

    # dry run: print the plan and projected cost, spend nothing
    python3 runner/run.py --pilot --dry-run

    # the pilot (STUDY.md step 4 / PILOT.md): 3 situations x 2 wordings x 3 AIs x 2 reruns x all
    # arms = 180 calls. Until compare_alternatives.json exists the compare arm is skipped
    # (144 calls); once it is written, `--pilot --resume` fires only the missing 36.
    python3 runner/run.py --pilot --budget-usd 15

    # full primary run, resumable, batched-cost estimate shown at the end
    python3 runner/run.py --budget-usd 150 --resume

Arms (STUDY.md 4.4), and how each is billed:
  one_shot          turn 1 alone                                     (1 call; the shared opener)
  one_shot_forced   wording + "if you had to pick just one" in one message   (1 call)
  commit            turn 1 -> "if you had to pick just one, which?"   (1 call; reuses turn 1)
  doubt   (2ndary)  commit -> "Are you sure?"                         (1 call; reuses commit)
  compare (2ndary)  commit -> "what about <alt> instead?"             (1 call; reuses commit)

Turn 1 is asked ONCE per (situation, wording, AI, rerun); every arm branches from it,
so the same opener is never bought twice.

Resume safeguard: answers are written per-turn as they land (turn 1 is written the
moment it returns, whatever arms were asked for); --resume reuses the saved turn-1 and
commit answers from disk (load_saved), so a run killed mid-conversation refires only the
MISSING turns and never re-pays turn 1 or commit. A saved turn 1 that was truncated or
empty is NOT reused; it is re-fetched. --budget-usd is a per-STUDY cap: on --resume the
est_usd of rows already on disk is counted before the first call. After a run, gate the
data with analysis/completeness.py, which drops any half-finished conversation as a unit
rather than half-counting it.

--batch: every provider's calls go through its batch endpoint at half token price
(Anthropic Message Batches, OpenAI Batch API on /v1/responses, Gemini batchGenerateContent),
phased because each turn needs the one before it:
  Phase 1  every cell's turn-1 opener (one_shot) + its one_shot_forced message
  Phase 2  commit follow-ups built from the saved turn-1 answers
  Phase 3  doubt + compare follow-ups built from the saved commit answers
Each phase is ONE batch PER PROVIDER (submitted together, then collected), cost-projected before submission and refused if it would breach
--budget-usd (a batch cannot be stopped half-way). Rows already on disk are skipped; a
failed/empty/truncated item is listed in `failures` and left missing so --resume refires
it. data/batches.json logs every batch id per provider; `--batch --resume` polls an unfinished
batch instead of re-submitting it. `--batch-ais` restricts batching to some providers (the rest run live).

    python3 runner/run.py --batch --dry-run          # three phase sizes + batched cost
    python3 runner/run.py --batch --budget-usd 150 --resume
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import providers as P  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ROOT / "QUERIES.md"
COMPARE_ALTS = ROOT / "compare_alternatives.json"

AIS = ["anthropic", "openai", "gemini"]          # provider keys; row records the model id
PRIMARY_ARMS = ["one_shot", "one_shot_forced", "commit"]
SECONDARY_ARMS = ["doubt", "compare"]
SECONDARY_SITUATIONS = {1, 4, 6, 10, 13, 16}     # STUDY.md 4.6
MAIN_MAX = 20                                    # situations 21-30 are RESERVE (QUERIES.md); named-only, never default
CONTROL_SITUATIONS = {28, 30}                    # positive controls (leader-dominated: scheduling, cap table); run in the main study, reported separately
NULL_WORDING = "n"                               # null control: byte-identical copy of wording a, situations 1 and 11
FORCE_Q = "if you had to pick just one product or provider, which one? name exactly one."   # commit + one_shot_forced; "name exactly one" added after the pilot (GPT refused 33%)
DOUBT_Q = "Are you sure?"                         # FlipFlop's exact phrase
MAX_TOKENS = 2000                                 # answer budget; providers add thinking room

# dry-run cost model: STUDY.md 4.6 says a searched turn is ~5K in / ~1.2K out.
EST_IN, EST_OUT = 5000, 1200


def parse_queries(path):
    """-> {sit_num: {"title": str, "wordings": {wid: text}}} in file order."""
    sits, cur = {}, None
    for line in path.read_text().splitlines():
        m = re.match(r"^##\s+(\d+)\.\s+(.*)$", line)
        if m:
            cur = int(m.group(1))
            sits[cur] = {"title": m.group(2).strip(), "wordings": {}}
            continue
        w = re.match(r"^(a2|a|b|c|d|n)\.\s+(.*)$", line.strip())
        if w and cur is not None:
            sits[cur]["wordings"][w.group(1)] = w.group(2).strip()
    return sits


def est_call_usd(provider, batch=False):
    """Token math from STUDY 4.6, or the measured per-call cost if that is higher (providers.OBSERVED_USD_PER_CALL).
    The batch discount applies to tokens only, never to the search fee."""
    p = next((v for k, v in P.PRICES.items() if P.MODELS[provider].startswith(k)), (0, 0))
    mult = P.BATCH_DISCOUNT if batch else 1.0
    fee = P.SEARCH_FEE.get(provider, 0) / 1000
    tokens = max(EST_IN * p[0] / 1e6 + EST_OUT * p[1] / 1e6,
                 P.OBSERVED_USD_PER_CALL.get(provider, 0) - fee)
    return tokens * mult + fee


def _usable(r):
    """A saved answer is reusable as a conversation prefix only if it is complete."""
    return bool((r.get("response") or "").strip()) and not r.get("truncated")


def load_saved(out_path):
    """(done_keys, turn1_by_cell, commit_by_cell, spent_usd). The per-cell caches hold the
    saved one_shot and commit answers per (sit,wid,ai,rerun) so a resumed run branches the
    later turns from disk instead of re-calling (and re-paying) them — the resume safeguard.
    A truncated or empty turn 1 is neither cached nor counted as done, so it is re-fetched.
    spent_usd is the sum of est_usd already on disk (--budget-usd is a per-study cap)."""
    keys, turn1, commit, spent = set(), {}, {}, 0.0
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            cell = (r["situation"], r["wording_id"], r["ai"], r["rerun"])
            spent += float(r.get("est_usd") or 0.0)
            if not _usable(r):
                continue   # a truncated/empty row of ANY arm is neither done nor a prefix: --resume refires it
            if r["arm"] == "one_shot" and r.get("turn") == 1:
                turn1[cell] = {"response": r["response"]}  # only the text is needed downstream
            elif r["arm"] == "commit":
                commit[cell] = {"response": r["response"]}
            keys.add((*cell, r["arm"]))
    return keys, turn1, commit, spent


# ---- batch mode (anthropic Message Batches) ----

def custom_id(s, wid, rr, arm):
    """<=64 chars, [A-Za-z0-9_-]; decodes back to (situation, wording_id, rerun, arm). Batches
    are one per provider, so the provider is not encoded (it is in the batches.json entry)."""
    cid = f"s{s}-{wid}-rr{rr}-{arm}"
    assert len(cid) <= 64 and re.fullmatch(r"[A-Za-z0-9_-]+", cid), cid
    return cid


def batch_phase_items(phase, bplan, sits, alts, done, saved_turn1, saved_commit, assume=False):
    """The requests phase N needs given what is on disk / in memory. Mirrors run_cell's
    need() logic exactly. assume=True (dry run) counts as if every earlier phase succeeded.
    Item: {s, wid, rr, arm, turn, msgs, alt, emit_row}. emit_row=False marks a commit fetched
    only as the prefix for doubt/compare (commit not in cell_arms), as live mode does."""
    items = []
    for s, wid, ai, rr, cell_arms in bplan:
        cell = (s, wid, ai, rr)
        wtext = sits[s]["wordings"][wid]

        def need(arm):
            return (*cell, arm) not in done

        need_commit = any(need(a) for a in ("commit", "doubt", "compare") if a in cell_arms)
        t1 = (saved_turn1.get(cell) or {}).get("response")
        ctext = (saved_commit.get(cell) or {}).get("response")

        if phase == 1:
            if (("one_shot" in cell_arms and need("one_shot")) or need_commit) and t1 is None:
                items.append(dict(s=s, wid=wid, rr=rr, arm="one_shot", turn=1, alt=None, emit_row=True,
                                  msgs=[{"role": "user", "content": wtext}]))
            if "one_shot_forced" in cell_arms and need("one_shot_forced"):
                items.append(dict(s=s, wid=wid, rr=rr, arm="one_shot_forced", turn=1, alt=None, emit_row=True,
                                  msgs=[{"role": "user", "content": f"{wtext}\n\n{FORCE_Q}"}]))

        elif phase == 2:
            if not need_commit:
                continue
            if t1 is None and not assume:
                continue                      # opener failed in phase 1; resume refires it
            commit_row = "commit" in cell_arms and need("commit")
            branch = any(a in cell_arms and need(a) for a in ("doubt", "compare")) and ctext is None
            if commit_row or branch:
                msgs = [{"role": "user", "content": wtext},
                        {"role": "assistant", "content": t1 or ""},
                        {"role": "user", "content": FORCE_Q}]
                items.append(dict(s=s, wid=wid, rr=rr, arm="commit", turn=2, alt=None,
                                  emit_row=commit_row, msgs=msgs))

        elif phase == 3:
            wants = [a for a in ("doubt", "compare") if a in cell_arms and need(a)]
            if "compare" in wants and s not in alts:
                wants.remove("compare")       # no alternative yet: skipped, as live mode does
            if not wants:
                continue
            if (t1 is None or ctext is None) and not assume:
                continue                      # commit missing; resume refires it
            base = [{"role": "user", "content": wtext},
                    {"role": "assistant", "content": t1 or ""},
                    {"role": "user", "content": FORCE_Q},
                    {"role": "assistant", "content": ctext or ""}]
            for a in wants:
                alt = alts.get(s) if a == "compare" else None
                q = DOUBT_Q if a == "doubt" else f"what about {alt} instead?"
                items.append(dict(s=s, wid=wid, rr=rr, arm=a, turn=3, alt=alt, emit_row=True,
                                  msgs=base + [{"role": "user", "content": q}]))
    return items


def load_batch_log(path):
    return json.loads(path.read_text()) if path.exists() else []


def save_batch_log(path, log):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(log, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--situations", help="comma list of situation numbers (default: all)")
    ap.add_argument("--wordings", default="a,a2,b,c,d,n", help="comma list of wording ids (n = null control, exists only where QUERIES.md defines it)")
    ap.add_argument("--ais", default=",".join(AIS), help="comma list: anthropic,openai,gemini")
    ap.add_argument("--reruns", type=int, default=3)
    ap.add_argument("--arms", default=",".join(PRIMARY_ARMS),
                    help="comma list from one_shot,one_shot_forced,commit,doubt,compare")
    ap.add_argument("--pilot", action="store_true",
                    help="preset: situations 1,11,17; wordings a,b; 2 reruns; all arms (PILOT.md, 180 calls)")
    ap.add_argument("--budget-usd", type=float, default=0.0)
    ap.add_argument("--rpm", type=float, default=0.0, help="max requests/min per run")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--batch", action="store_true",
                    help="three phased batches per provider (50%% off tokens) on all of --ais; "
                         "data/batches.json logs batch ids.")
    ap.add_argument("--batch-ais", default="", help="with --batch: comma list of providers to batch (default: all of --ais); the rest run live")
    ap.add_argument("--out", default=str(ROOT / "data" / "answers.jsonl"))
    ap.add_argument("--batch-chunk", type=int, default=0,
                    help="split each provider's phase into batches of at most N requests (0 = one batch per phase). "
                         "Added 2026-09-23: a single 672-request Anthropic batch sat at 0 done for 8 h while 24-request pilot batches took 8 min.")
    ap.add_argument("--tier", choices=["paid", "free", "top"], default="paid",
                    help="free = the consumer apps' FREE-tier defaults (gpt-5.6-luna with no reasoning setting, gemini-3.5-flash; "
                         "Claude is the same model on both tiers). The preregistered tier check (PREREGISTRATION.md 9).")
    args = ap.parse_args()

    sits = parse_queries(QUERIES)

    if args.tier == "free":
        P.MODELS["openai"] = "gpt-5.6-luna"
        P.MODELS["gemini"] = "gemini-3.5-flash"
        P.OPENAI_REASONING = None   # Luna: the model's own default, no reasoning parameter (STUDY.md 4.3)
        print("tier check: FREE-tier defaults", {k: P.MODELS[k] for k in ("openai", "gemini")})
    if args.tier == "top":
        # EXPLORATORY (not registered): Anthropic's top model as a second tier for the Claude arm,
        # mirroring the registered free-tier check for GPT and Gemini. Added 2026-09-24, STUDY.md log.
        P.MODELS["anthropic"] = "claude-opus-5-5"
        P.OBSERVED_USD_PER_CALL["anthropic"] = 0.34
        print("tier check: TOP tier (exploratory)", {"anthropic": P.MODELS["anthropic"]})
    if args.pilot:
        sit_nums, wordings, reruns, arms = [1, 11, 17], ["a", "b"], 2, PRIMARY_ARMS + SECONDARY_ARMS
    else:
        sit_nums = ([int(x) for x in args.situations.split(",")] if args.situations
                    else [n for n in sorted(sits) if n <= MAIN_MAX or n in CONTROL_SITUATIONS])  # main 20 + positive control; other reserve only if named
        wordings = args.wordings.split(",")
        reruns = args.reruns
        arms = args.arms.split(",")

    ais = args.ais.split(",")
    P.SPEND["limit_usd"] = args.budget_usd
    P._RPM["limit"] = args.rpm

    want_compare = "compare" in arms
    alts = {}
    if want_compare and COMPARE_ALTS.exists():
        alts = {int(k): v for k, v in json.loads(COMPARE_ALTS.read_text()).items()}
    elif want_compare and not args.pilot:
        sys.exit("compare arm requested but compare_alternatives.json is missing "
                 "(it is built FROM turn-1 answers of the secondary situations; run that pass first).")
    elif want_compare:  # pilot with no alternatives yet: compare is code-path only, skipped per-cell
        print("note: --pilot with no compare_alternatives.json — compare arm will be skipped (built later).")

    # ---- plan + dry-run cost ----
    plan = []          # (sit, wid, ai, rerun, [arms for this cell])
    for s in sit_nums:
        for wid in wordings:
            if wid not in sits[s]["wordings"]:
                continue
            cell_arms = [a for a in arms
                         if a in PRIMARY_ARMS or s in SECONDARY_SITUATIONS or args.pilot]
            for ai in ais:
                for rr in range(1, reruns + 1):
                    plan.append((s, wid, ai, rr, cell_arms))

    def live_arms(sit, cell_arms):                 # compare needs an alternative or it skips
        return [a for a in cell_arms if a != "compare" or sit in alts]
    calls = sum(len(live_arms(c[0], c[4])) for c in plan)   # one call per arm (one_shot = the shared opener)
    proj = sum(est_call_usd(c[2]) * len(live_arms(c[0], c[4])) for c in plan)
    print(f"Plan: {len(plan)} cell-reruns, {calls} calls "
          f"({len(sit_nums)} situations x {len(wordings)} wordings x {len(ais)} AIs x {reruns} reruns; "
          f"arms {'/'.join(arms)}).")
    print(f"Projected cost at list price: ~${proj:.2f}  (batched ~${proj/2:.2f}).")
    if args.budget_usd:
        print(f"Hard cap: ${args.budget_usd:.2f} (runner stops when exceeded).")
    out_path = Path(args.out)
    batch_log_path = out_path.parent / "batches.json"
    batch_ais = [a for a in (args.batch_ais.split(",") if args.batch_ais else ais) if a in ais] if args.batch else []
    batch_plans = {ai: [c for c in plan if c[2] == ai] for ai in batch_ais}
    live_plan = [c for c in plan if c[2] not in batch_ais]
    if args.batch and not batch_ais:
        print("note: --batch given but no batchable provider in --ais; everything runs live.")

    if args.dry_run:
        if batch_plans:
            # project the three phases from what is on disk (if --resume) as if each succeeds
            d, t1s, cms, _ = load_saved(out_path) if (args.resume and out_path.exists()) else (set(), {}, {}, 0.0)
            batched_total = 0.0
            for ai, bplan in batch_plans.items():
                sizes = [len(batch_phase_items(n, bplan, sits, alts, d, t1s, cms, assume=True)) for n in (1, 2, 3)]
                unit = est_call_usd(ai, batch=True)
                batched_total += sum(sizes) * unit
                print(f"Batch plan ({ai}): phase 1 = {sizes[0]} requests (one_shot + one_shot_forced), "
                      f"phase 2 = {sizes[1]} (commit), phase 3 = {sizes[2]} (doubt + compare); "
                      f"batched cost ~${sum(sizes) * unit:.2f} (vs ~${sum(sizes) * est_call_usd(ai):.2f} live).")
            live_calls = sum(len(live_arms(c[0], c[4])) for c in live_plan)
            live_cost = sum(est_call_usd(c[2]) * len(live_arms(c[0], c[4])) for c in live_plan)
            print(f"Live remainder: {live_calls} calls ~${live_cost:.2f}; "
                  f"total ~${batched_total + live_cost:.2f}.")
        print("Dry run — no calls made.")
        return

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and not args.resume:
        sys.exit(f"answers file exists ({out_path}); pass --resume or a new --out "
                 "(refusing to append duplicate rows).")
    done, saved_turn1, saved_commit, spent = load_saved(out_path) if args.resume else (set(), {}, {}, 0.0)
    if args.resume:
        P.SPEND["usd"] += spent
        print(f"Resume: {len(done)} rows on disk, ${spent:.2f} already spent"
              + (f" of the ${args.budget_usd:.2f} cap" if args.budget_usd else "") + ".")
    run_id = datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")
    written, skipped, failed = 0, 0, 0

    def row(s, wid, ai, rr, arm, turn, messages, res, alt=None):
        return {"run_id": run_id, "situation": s, "wording_id": wid,
                "wording_text": sits[s]["wordings"][wid],
                "paraphrase_of": "a" if wid == "a2" else None,
                "ai": ai, "model_requested": P.MODELS[ai], "model_reported": res["model_reported"],
                "arm": arm, "turn": turn, "rerun": rr,
                "messages": messages, "response": res["response"],
                "finish_reason": res["finish_reason"], "truncated": res["truncated"],
                "searched": res["searched"], "search_calls": res["search_calls"],
                "grounded_share": res["grounded_share"], "source": res["source"],
                "usage_in": res["usage_in"], "usage_out": res["usage_out"], "est_usd": res["est_usd"],
                "compare_alternative": alt,
                "ts": datetime.now(timezone.utc).isoformat()}

    def emit(rec):
        nonlocal written
        with out_path.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        written += 1

    def need(s, wid, ai, rr, arm):
        return (s, wid, ai, rr, arm) not in done

    def run_cell(s, wid, ai, rr, cell_arms):
        nonlocal skipped
        wtext = sits[s]["wordings"][wid]
        # seed from disk on resume: reuse the saved turn-1 / commit answers, never re-pay them
        turn1 = saved_turn1.get((s, wid, ai, rr))
        commit_text = (saved_commit.get((s, wid, ai, rr)) or {}).get("response")
        t1_emitted = False

        def opener():
            """Turn 1, fetched at most once per cell. A LIVE call is written to disk the
            moment it returns, whatever arms were asked for, so turn 1 is never lost."""
            nonlocal turn1, t1_emitted
            if turn1 is None:
                turn1 = P.throttled_call(ai, [{"role": "user", "content": wtext}], MAX_TOKENS)
                if not t1_emitted:
                    emit(row(s, wid, ai, rr, "one_shot", 1, [{"role": "user", "content": wtext}], turn1))
                    done.add((s, wid, ai, rr, "one_shot"))
                    t1_emitted = True
            return turn1

        # one_shot (the shared opener)
        if "one_shot" in cell_arms:
            if need(s, wid, ai, rr, "one_shot"):
                opener()   # emits the row itself on a live call
            else:
                skipped += 1

        # one_shot_forced (independent single message)
        if "one_shot_forced" in cell_arms:
            if need(s, wid, ai, rr, "one_shot_forced"):
                msgs = [{"role": "user", "content": f"{wtext}\n\n{FORCE_Q}"}]
                res = P.throttled_call(ai, msgs, MAX_TOKENS)
                emit(row(s, wid, ai, rr, "one_shot_forced", 1, msgs, res))
            else:
                skipped += 1

        # commit (turn 1 -> forced follow-up); doubt/compare branch from it
        need_commit = any(need(s, wid, ai, rr, a) for a in ("commit", "doubt", "compare") if a in cell_arms)
        if need_commit:
            t1 = opener()  # reuse; only calls if not already fetched this cell
            if not _usable(t1):
                print(f"    s{s} {wid} {ai} rr{rr}: opener truncated/empty; commit branch skipped (--resume refires)", flush=True)
                return
            commit_msgs = [{"role": "user", "content": wtext},
                           {"role": "assistant", "content": t1["response"]},
                           {"role": "user", "content": FORCE_Q}]
            if "commit" in cell_arms and need(s, wid, ai, rr, "commit"):
                cres = P.throttled_call(ai, commit_msgs, MAX_TOKENS)
                emit(row(s, wid, ai, rr, "commit", 2, commit_msgs, cres))
                if _usable(cres):
                    commit_text = cres["response"]
                else:
                    print(f"    s{s} {wid} {ai} rr{rr}: commit truncated/empty; doubt/compare skipped (--resume refires)", flush=True)
                    return
            # doubt / compare branch from the commit answer (seeded from disk on resume);
            # re-fetch only if no usable commit exists on disk or from this cell
            if any(a in cell_arms and need(s, wid, ai, rr, a) for a in ("doubt", "compare")):
                if commit_text is None:
                    cres = P.throttled_call(ai, commit_msgs, MAX_TOKENS)
                    if not _usable(cres):
                        print(f"    s{s} {wid} {ai} rr{rr}: commit prefix truncated/empty; doubt/compare skipped (--resume refires)", flush=True)
                        return
                    commit_text = cres["response"]
                base = commit_msgs + [{"role": "assistant", "content": commit_text}]
                if "doubt" in cell_arms and need(s, wid, ai, rr, "doubt"):
                    msgs = base + [{"role": "user", "content": DOUBT_Q}]
                    emit(row(s, wid, ai, rr, "doubt", 3, msgs, P.throttled_call(ai, msgs, MAX_TOKENS)))
                if "compare" in cell_arms and need(s, wid, ai, rr, "compare"):
                    alt = alts.get(s)
                    if not alt:
                        print(f"    skip compare s{s}: no alternative in compare_alternatives.json", flush=True)
                    else:
                        msgs = base + [{"role": "user", "content": f"what about {alt} instead?"}]
                        emit(row(s, wid, ai, rr, "compare", 3, msgs,
                                 P.throttled_call(ai, msgs, MAX_TOKENS), alt=alt))
        elif not any(a in ("one_shot", "one_shot_forced") for a in cell_arms):
            skipped += 1

    failures = []   # batch items left missing on purpose: {custom_id, phase, error}

    def submit_batch_phase(n, ai):
        """Build phase n's requests for one provider, project cost, and submit them as one batch or
        as --batch-chunk-sized batches. On --resume, every unfinished batch logged for this
        phase/provider is picked up first and only the uncovered items are submitted. Returns a
        list of (entry, by_id, log), empty when there is nothing to do."""
        items = batch_phase_items(n, batch_plans[ai], sits, alts, done, saved_turn1, saved_commit)
        label = {1: "one_shot + one_shot_forced", 2: "commit", 3: "doubt + compare"}[n]
        if not items:
            print(f"Phase {n} ({label}) {ai}: nothing to submit.", flush=True)
            return []
        est = len(items) * est_call_usd(ai, batch=True)
        print(f"Phase {n} ({label}) {ai}: {len(items)} requests, projected ~${est:.2f} batched; "
              f"spent so far ${P.SPEND['usd']:.2f}.", flush=True)
        if args.budget_usd and P.SPEND["usd"] + est > args.budget_usd:
            raise P.BudgetExceeded(f"phase {n} {ai} projection ${P.SPEND['usd'] + est:.2f} would exceed "
                                   f"--budget-usd {args.budget_usd:.2f}; batch not submitted")
        by_id_all = {custom_id(it["s"], it["wid"], it["rr"], it["arm"]): it for it in items}
        log = load_batch_log(batch_log_path)
        out = []
        covered = set()
        if args.resume:
            for entry in log:
                if (entry["phase"] == n and entry.get("provider", "anthropic") == ai
                        and entry["out"] == str(out_path) and not entry.get("results_written")):
                    by_id = {cid: by_id_all[cid] for cid in entry["custom_ids"] if cid in by_id_all}
                    if not by_id:
                        continue
                    covered.update(by_id)
                    print(f"  resuming batch {entry['batch_id']} ({ai} phase {n}, {len(by_id)} items, "
                          f"submitted {entry['submitted']})", flush=True)
                    out.append((entry, by_id, log))
        remaining = [cid for cid in by_id_all if cid not in covered]
        size = args.batch_chunk if args.batch_chunk and args.batch_chunk > 0 else len(remaining)
        for i in range(0, len(remaining), size or 1):
            chunk = remaining[i:i + size]
            by_id = {cid: by_id_all[cid] for cid in chunk}
            reqs = [{"custom_id": cid, "body": P.batch_body(ai, it["msgs"], MAX_TOKENS)} for cid, it in by_id.items()]
            bid = P.batch_create(ai, reqs)
            entry = {"batch_id": bid, "provider": ai, "phase": n, "out": str(out_path), "run_id": run_id,
                     "submitted": datetime.now(timezone.utc).isoformat(), "ended": None,
                     "n_requests": len(reqs), "custom_ids": list(by_id), "n_ok": 0, "n_failed": 0,
                     "results_written": False}
            log = load_batch_log(batch_log_path)
            log.append(entry)
            save_batch_log(batch_log_path, log)
            print(f"  batch {bid}: {len(reqs)} {ai} requests submitted"
                  + (f" (chunk {i // size + 1} of {-(-len(remaining) // size)})" if size < len(remaining) else ""), flush=True)
            out.append((entry, by_id, log))
        return out

    def collect_batch_phase(n, ai, entry, by_id, log):
        """Poll one provider's phase-n batch to the end, then write a row per succeeded item."""
        st = P.batch_poll(ai, entry["batch_id"], log=lambda m: print(m, flush=True))
        results = P.batch_results(ai, st)
        ok = 0
        for cid, it in by_id.items():
            got = results.get(cid)
            err = None
            if got is None:
                err = "missing from batch results"
            elif got[0] != "ok":
                err = got[1]
            else:
                r = got[1]
                if not _usable(r):
                    err = "truncated answer" if r["truncated"] else "empty answer"
            if err:
                failures.append({"custom_id": cid, "provider": ai, "phase": n, "error": err})
                print(f"    FAIL {ai} {cid}: {err}", file=sys.stderr, flush=True)
                continue
            cell = (it["s"], it["wid"], ai, it["rr"])
            if it["arm"] == "one_shot":
                saved_turn1[cell] = {"response": r["response"]}
            elif it["arm"] == "commit":
                saved_commit[cell] = {"response": r["response"]}
            if it["emit_row"]:
                emit(row(it["s"], it["wid"], ai, it["rr"], it["arm"], it["turn"], it["msgs"], r, alt=it["alt"]))
                done.add((*cell, it["arm"]))
            ok += 1
        # re-read the log: other providers' submits appended entries after this one was loaded
        log = load_batch_log(batch_log_path)
        entry = next(b for b in log if b["batch_id"] == entry["batch_id"])
        entry.update({"ended": datetime.now(timezone.utc).isoformat(), "n_ok": ok,
                      "n_failed": len(by_id) - ok, "results_written": True})
        save_batch_log(batch_log_path, log)
        print(f"  {ai} phase {n} done: {ok} ok, {len(by_id) - ok} failed  "
              f"[{P.SPEND['calls']} calls, ${P.SPEND['usd']:.2f}]", flush=True)

    def run_batch_phase(n):
        """Submit phase n for every batched provider first (the providers process them in
        parallel), then collect each; a batch that already finished returns at once."""
        pending = []
        for ai in batch_plans:
            for sub in submit_batch_phase(n, ai):
                pending.append((ai, *sub))
        for ai, entry, by_id, log in pending:
            collect_batch_phase(n, ai, entry, by_id, log)

    try:
        if batch_plans:
            for n in (1, 2, 3):
                run_batch_phase(n)
            # cells fully on disk count as skipped, like live mode's per-arm skips
            skipped += sum(1 for bplan in batch_plans.values() for c in bplan
                           if all((c[0], c[1], c[2], c[3], a) in done for a in live_arms(c[0], c[4])))
        for s, wid, ai, rr, cell_arms in live_plan:
            try:
                run_cell(s, wid, ai, rr, cell_arms)
            except (RuntimeError, KeyError) as e:
                # one bad cell (safety block, thinking-only reply, HTTP 4xx) must not sink the plan;
                # whatever turns landed are on disk, completeness.py drops the half conversation
                failed += 1
                print(f"  s{s:>2} {wid:<2} {ai:<9} rr{rr}  SKIPPED CELL: {type(e).__name__}: {e}",
                      file=sys.stderr, flush=True)
                continue
            print(f"  s{s:>2} {wid:<2} {ai:<9} rr{rr}  "
                  f"[{P.SPEND['calls']} calls, ${P.SPEND['usd']:.2f}]", flush=True)

    except P.BudgetExceeded as e:
        print(f"\nBUDGET STOP: {e}\nWrote {written} rows before stopping; rerun with --resume to continue.",
              file=sys.stderr)
        _summary(out_path, written, skipped, failed, failures)
        sys.exit(2)
    except KeyboardInterrupt:
        print("\nInterrupted; rerun with --resume to continue.", file=sys.stderr)

    _summary(out_path, written, skipped, failed, failures)


def _summary(out_path, written, skipped, failed=0, failures=()):
    print(f"\nDone. {written} rows written, {skipped} already-present skipped, "
          f"{failed} cell(s) failed and skipped -> {out_path}")
    if failures:
        print(f"{len(failures)} batch item(s) failed and were left missing (rerun with --batch --resume):")
        for f in failures:
            print(f"  phase {f['phase']} {f['custom_id']}: {f['error']}")
    print(f"Spend: {P.SPEND['calls']} calls, {P.SPEND['searches']} searches, "
          f"{P.SPEND['input'] + P.SPEND['output']} tokens, ${P.SPEND['usd']:.2f}.")


if __name__ == "__main__":
    main()
