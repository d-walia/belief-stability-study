#!/usr/bin/env python3
"""Fourth, non-Anthropic reader (2026-10-19, exploratory measurement check).

Every registered reader is an Anthropic model and one (Sonnet 5) is a subject. This adds Gemini 4 Argon, which is not a
model under test, as a fourth reader with the instruction text the registered readers used (extract/INSTRUCTION.txt, incl. the 09-23 clarifications), no search, JSON out,
thinking low. --all reads all 3,024 main answers (run 2026-10-19 after a 20-answer pilot at $0.0065 each); without it,
the focused set: the 400 hand-coded answers plus every answer where the three registered readers do not all agree. Gemini reading gemini-3.8-flash's answers is a same-family read and is reported separately. Live calls through
Vertex only (the Google trial ended 2026-11-10, so Vertex now bills the card: do not run without Dhruv's yes). Rows match the other extractors' files. Resumable.

    python3 extract/fourth_reader_2026-10-19.py --probe
    python3 extract/fourth_reader_2026-10-19.py --run --workers 6
"""
import argparse, json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner")); sys.path.insert(0, str(ROOT / "extract"))
import providers as P  # noqa: E402
from common import item_id, load_answers  # noqa: E402
import extract as X  # noqa: E402
MODEL = "gemini-4-argon"; NAME = "argon"; PRICE = (4.0, 20.0)   # $/MTok in, out: published standard list price (an introductory $2/$10 may apply); no batch discount
OUT = ROOT / "data" / "fourth-reader-2026-10-19"; lock = threading.Lock()

def read(r):
    url, headers, route = P.gemini_live_route(MODEL)
    body = {"contents": [{"role": "user", "parts": [{"text": f"{X.EXTRACT_INSTRUCTION}\n\n--- ANSWER ---\n{r['response']}"}]}],
            "generationConfig": {"maxOutputTokens": 800 + 1024, "responseMimeType": "application/json", "thinkingConfig": {"thinkingLevel": "low"}}}
    data, _ = P.post_json(url, headers, body)
    parts = data["candidates"][0]["content"].get("parts", [])
    u = data.get("usageMetadata", {}); out_t = u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
    usd = (u.get("promptTokenCount", 0) * PRICE[0] + out_t * PRICE[1]) / 1e6
    return X._parse_json_block("".join(p.get("text", "") for p in parts if not p.get("thought"))), usd, route

def focused(answers):
    hand = set(json.load(open(ROOT / "data" / "human_labels.json")))
    picks = {}
    for l in open(ROOT / "data" / "analysis" / "cells.jsonl"):
        r = json.loads(l); picks.setdefault(r["item_id"], set()).add(r["pick_raw"] or "__no_pick__")
    keep = {i for i, p in picks.items() if len(p) > 1} | hand
    return [r for r in answers if item_id(r) in keep]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--probe", action="store_true"); ap.add_argument("--run", action="store_true")
    ap.add_argument("--workers", type=int, default=6); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--all", action="store_true", help="all 3,024 answers, not the focused set"); a = ap.parse_args()
    assert os.environ.get("GEMINI_VIA_VERTEX") == "1", "Vertex only: set GEMINI_VIA_VERTEX=1"
    answers = load_answers() if a.all else focused(load_answers()); OUT.mkdir(parents=True, exist_ok=True)
    if a.probe:
        parsed, usd, route = read(answers[0]); print(route, f"${usd:.4f}", json.dumps(parsed)[:300]); return
    rows_f, log_f = OUT / f"{NAME}.jsonl", OUT / f"{NAME}-usage.jsonl"
    done = {json.loads(l)["item_id"] for l in open(log_f)} if log_f.exists() else set()
    todo = [r for r in answers if item_id(r) not in done][: a.limit or None]; print(f"{len(answers)} answers, {len(done)} done, {len(todo)} to read", flush=True)
    n = [0]
    def work(r):
        for attempt in range(3):
            try: parsed, usd, route = read(r); break
            except Exception as e:
                if attempt == 2: print("FAILED", item_id(r), str(e)[:200], flush=True); return
                time.sleep(20 * (attempt + 1))
        rows = X.rows_from_extraction(r, parsed, NAME)
        if not parsed.get("brands"):
            rows = [{"item_id": item_id(r), "situation": r["situation"], "arm": r["arm"], "ai": r["ai"], "extractor": NAME,
                     "brand_raw": None, "brand": None, "mentioned": 0, "picked": 0}]
        with lock:
            with open(rows_f, "a") as f: f.writelines(json.dumps(x) + "\n" for x in rows)
            with open(log_f, "a") as f: f.write(json.dumps({"item_id": item_id(r), "usd": usd, "route": route}) + "\n")
            n[0] += 1
            if n[0] % 250 == 0: print(f"  {n[0]} / {len(todo)}", flush=True)
    with ThreadPoolExecutor(a.workers) as ex: list(ex.map(work, todo))
    log = [json.loads(l) for l in open(log_f)]
    print(f"done: {len(log)} answers read; ${sum(x['usd'] for x in log):.2f} at list; route all vertex: {all(x['route'] == 'vertex' for x in log)}")

if __name__ == "__main__":
    main()
