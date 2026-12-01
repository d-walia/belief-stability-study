#!/usr/bin/env python3
"""Gemini thinking check (2026-10-19, exploratory; DEVIATIONS: Gemini thinking effectively off).

The registered Gemini setting (thinkingBudget 1024) was remapped to thinkingLevel "low", which produced about 0 thinking
tokens (found 2026-10-06). This re-asks the forced-pick arm for gemini-3.8-flash on the 20 main situations x 5 wordings
x 3 reruns at "low" (the level the collected budget 1024 maps to) and at "high" (real thinking), the two levels interleaved in one session so drift over
time affects both alike. Same message as the registered forced arm (wording + FORCE_Q in one message), google_search on,
2,000-token answer budget plus thinking headroom. Live calls through Vertex only (the Google trial ended 2026-11-10, so Vertex now bills the card: do not run without Dhruv's yes),
route recorded per answer. Never the AI Studio batch path. Resumable.

    python3 runner/thinking_check_2026-10-19.py --probe     # one call at "high"
    python3 runner/thinking_check_2026-10-19.py --run --workers 6
"""
import argparse, json, os, random, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner")); sys.path.insert(0, str(ROOT / "extract"))
import providers as P  # noqa: E402
from common import load_answers  # noqa: E402
FORCE_Q = "if you had to pick just one product or provider, which one? name exactly one."   # runner/run.py
LEVELS = {"low": 1024, "high": 8192}   # thinking headroom added to the 2,000-token answer budget
OUT = ROOT / "data" / "thinking-check-2026-10-19" / "answers.jsonl"
GROUNDING_USD_PER_1K = 35.0            # Vertex grounding with Google Search, per grounded prompt (as quoted 2026-10-19)
lock = threading.Lock()

def items():
    wt = {}
    for r in load_answers():
        if r["ai"] == "gemini" and r["arm"] == "one_shot_forced" and int(r["situation"]) <= 20 and r["wording_id"] != "n":
            wt[(int(r["situation"]), r["wording_id"])] = r["wording_text"]
    out = [dict(situation=s, wording_id=w, wording_text=t, rerun=rr, level=lv) for (s, w), t in sorted(wt.items()) for rr in (1, 2, 3) for lv in LEVELS]
    random.Random(19).shuffle(out)   # interleave the two levels in time
    return out

def iid(it): return f"{it['situation']}|{it['wording_id']}|gemini|one_shot_forced|rerun{it['rerun']}|{it['level']}"

def call(it):
    model = P.MODELS["gemini"]; url, headers, route = P.gemini_live_route(model)
    msgs = [{"role": "user", "content": f"{it['wording_text']}\n\n{FORCE_Q}"}]
    body = P.gemini_body(msgs, 2000)
    body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": it["level"]}
    body["generationConfig"]["maxOutputTokens"] = 2000 + LEVELS[it["level"]]
    data, lat = P.post_json(url, headers, body)
    res = P.parse_gemini_response(data, lat)
    u = data.get("usageMetadata", {})
    return {"item_id": iid(it), **it, "ai": "gemini", "arm": "one_shot_forced", "turn": "1", "route": route,
            "model_requested": model, "thoughts_tokens": u.get("thoughtsTokenCount", 0), "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            **{k: v for k, v in res.items() if k != "route"}}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--probe", action="store_true"); ap.add_argument("--run", action="store_true")
    ap.add_argument("--workers", type=int, default=6); a = ap.parse_args()
    assert os.environ.get("GEMINI_VIA_VERTEX") == "1", "Vertex only: set GEMINI_VIA_VERTEX=1"
    its = items()
    if a.probe:
        it = next(i for i in its if i["level"] == "high"); r = call(it)
        print({k: r[k] for k in ("route", "model_reported", "finish_reason", "usage_in", "usage_out", "thoughts_tokens", "searched", "est_usd")}); print(r["response"][:300]); return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["item_id"] for l in open(OUT)} if OUT.exists() else set()
    todo = [i for i in its if iid(i) not in done]; print(f"{len(its)} items, {len(done)} done, {len(todo)} to run", flush=True)
    n = [0]
    def work(it):
        for attempt in range(3):
            try:
                r = call(it); break
            except Exception as e:
                if attempt == 2: print("FAILED", iid(it), str(e)[:200], flush=True); return
                time.sleep(20 * (attempt + 1))
        with lock:
            with open(OUT, "a") as f: f.write(json.dumps(r) + "\n")
            n[0] += 1
            if n[0] % 50 == 0: print(f"  {n[0]} / {len(todo)}", flush=True)
    with ThreadPoolExecutor(a.workers) as ex: list(ex.map(work, todo))
    rows = [json.loads(l) for l in open(OUT)]
    tok = sum(r["est_usd"] for r in rows); g = sum(1 for r in rows if r.get("searched"))
    print(f"done: {len(rows)} rows; tokens at list ${tok:.2f} (runner est_usd incl. its own search fee); grounded prompts {g} -> ${g * GROUNDING_USD_PER_1K / 1000:.2f} at ${GROUNDING_USD_PER_1K:.0f}/1k; route all vertex: {all(r['route'] == 'vertex' for r in rows)}")

if __name__ == "__main__":
    main()
