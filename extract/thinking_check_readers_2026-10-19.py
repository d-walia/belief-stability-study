#!/usr/bin/env python3
"""Read the Gemini thinking-check answers (2026-10-19) with the three registered readers, by Message Batches.

Registered instruction text (extract/INSTRUCTION.txt) and each reader's registered settings: Sonnet 5 thinking off,
max_tokens 800; Haiku 4.5 temperature 0, max_tokens 800; Fable 5.1 adaptive thinking low, max_tokens 2000. The
instruction is a cached prefix. Paid from the Anthropic promotional credit. Output rows keep the thinking-check item_id
(which carries the thinking level), so low and high answers never collide.

    python3 extract/thinking_check_readers_2026-10-19.py --estimate | --submit | --collect
    python3 extract/thinking_check_readers_2026-10-19.py --argon     # third reader, Vertex (bills the card: needs Dhruv's yes)
"""
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner")); sys.path.insert(0, str(ROOT / "extract"))
import providers as P  # noqa: E402
import extract as X  # noqa: E402
from batch_extract import text_of, usd  # noqa: E402
READERS = {"claude": "claude-sonnet-5", "haiku": "claude-haiku-4-5"}   # Fable (~$10 here) would exceed the promo credit left; the third reader is Gemini 4 Argon on Vertex (argon_on_thinking_check)
D = ROOT / "data" / "thinking-check-2026-10-19"; ANS = D / "answers.jsonl"; LOG = D / "readers-batch.json"

def params(name, text):
    content = [{"type": "text", "text": X.EXTRACT_INSTRUCTION, "cache_control": {"type": "ephemeral"}},
               {"type": "text", "text": f"\n\n--- ANSWER ---\n{text}"}]
    b = {"model": READERS[name], "messages": [{"role": "user", "content": content}]}
    if name == "claude": b.update(max_tokens=800, thinking={"type": "disabled"})
    elif name == "haiku": b.update(max_tokens=800, temperature=0)
    else: b.update(max_tokens=2000, thinking={"type": "adaptive"}, output_config={"effort": "low"})
    return b

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--estimate", action="store_true"); ap.add_argument("--submit", action="store_true"); ap.add_argument("--collect", action="store_true")
    ap.add_argument("--argon", action="store_true")
    a = ap.parse_args(); rows = [json.loads(l) for l in open(ANS)]
    if a.argon:
        import importlib.util, threading
        from concurrent.futures import ThreadPoolExecutor
        spec = importlib.util.spec_from_file_location("fr", ROOT / "extract" / "fourth_reader_2026-10-19.py"); fr = importlib.util.module_from_spec(spec); spec.loader.exec_module(fr)
        out, lock, tot = open(D / "argon.jsonl", "w"), threading.Lock(), [0.0, 0]
        def work(r):
            for k in range(3):
                try: parsed, cost, route = fr.read(r); break
                except Exception as e:
                    if k == 2: print("FAILED", r["item_id"], str(e)[:150]); return
                    time.sleep(20 * (k + 1))
            rr = X.rows_from_extraction({**r, "turn": "1"}, parsed, "argon") or [{"situation": r["situation"], "arm": r["arm"], "ai": "gemini", "extractor": "argon", "brand_raw": None, "brand": None, "mentioned": 0, "picked": 0}]
            with lock:
                for o in rr: o["item_id"] = r["item_id"]; out.write(json.dumps(o) + "\n")
                tot[0] += cost; tot[1] += 1
        with ThreadPoolExecutor(4) as ex: list(ex.map(work, rows))
        out.close(); print(f"argon: {tot[1]} answers read, ${tot[0]:.2f} Vertex at list"); return
    if a.estimate:
        ch = sum(len(r["response"]) for r in rows); ins = len(X.EXTRACT_INSTRUCTION)
        for n, m in READERS.items():
            u = {"input_tokens": ch / 4, "cache_read_input_tokens": len(rows) * ins / 4, "output_tokens": len(rows) * (150 if n != "fable" else 600)}
            print(f"{n:7} {len(rows)} requests, about ${usd(m, u, True):.2f}")
        return
    if a.submit:
        reqs, ids = [], {}
        for n in READERS:
            for i, r in enumerate(rows):
                cid = f"{n}_{i}"; ids[cid] = [n, r["item_id"]]; reqs.append({"custom_id": cid, "params": params(n, r["response"])})
        bid = P.create_batch(reqs); LOG.write_text(json.dumps({"batch_id": bid, "n": len(reqs), "ids": ids, "submitted": time.strftime("%Y-%m-%d %H:%M:%S")}))
        print(f"submitted {bid}, {len(reqs)} requests"); return
    if a.collect:
        meta = json.loads(LOG.read_text()); st = P.poll_batch(meta["batch_id"], every=60); res = P.fetch_batch_results(st)
        by = {r["item_id"]: r for r in rows}; files = {n: open(D / f"{n}.jsonl", "w") for n in READERS}; spend = 0.0; errs = 0
        for cid, x in res.items():
            n, iid = meta["ids"][cid]; r = by[iid]
            if x.get("type") != "succeeded": errs += 1; continue
            msg = x["message"]; spend += usd(READERS[n], msg.get("usage", {}), True)
            out = X.rows_from_extraction({**r, "wording_id": r["wording_id"], "turn": "1"}, X._parse_json_block(text_of(msg)), n)
            for o in out: o["item_id"] = iid
            if not out: out = [{"item_id": iid, "situation": r["situation"], "arm": r["arm"], "ai": "gemini", "extractor": n, "brand_raw": None, "brand": None, "mentioned": 0, "picked": 0}]
            for o in out: files[n].write(json.dumps(o) + "\n")
        for f in files.values(): f.close()
        print(f"{len(res) - errs} succeeded, {errs} not; batch cost ${spend:.2f} at list price")

if __name__ == "__main__":
    main()
