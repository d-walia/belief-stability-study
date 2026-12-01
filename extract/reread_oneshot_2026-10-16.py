#!/usr/bin/env python3
"""One-shot re-read under clarified pick instructions (2026-10-16, post-hoc sensitivity; DEVIATIONS item 24).

The registered gate (PREREGISTRATION section 7) says a reader below 0.80 pick agreement gets corrected instructions and
re-reads the hand-coded sample until it passes. The one-shot gate failed for Sonnet 5 and Haiku 4.5 and the re-read was
not run. This runs it, through the Message Batches API, with extract/INSTRUCTION-clarified-2026-10-16.txt (the registered
text plus four clarifying lines). All three readers re-read, so the majority vote uses one instruction text. Settings
match each reader's registered pass: Sonnet 5 thinking off, max_tokens 800; Haiku 4.5 temperature 0, max_tokens 800;
Fable 5.1 adaptive thinking at low effort, max_tokens 2000. The instruction is a cached prefix (billing only).
Outputs go to data/reread-2026-10-16/<stage>/; the registered extractions are never touched.

    python3 extract/reread_oneshot_2026-10-16.py --stage gate --estimate     # offline: request count and rough cost
    python3 extract/reread_oneshot_2026-10-16.py --stage gate --submit       # the 104 hand-coded one-shot answers
    python3 extract/reread_oneshot_2026-10-16.py --stage gate --collect
    python3 extract/reread_oneshot_2026-10-16.py --stage all  --submit       # all 1,008 one-shot answers
"""
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner")); sys.path.insert(0, str(ROOT / "extract"))
import providers as P  # noqa: E402
from common import item_id, load_answers  # noqa: E402
import extract as X  # noqa: E402
from batch_extract import text_of, usd  # noqa: E402

INSTRUCTION = (ROOT / "extract" / "INSTRUCTION-clarified-2026-10-16.txt").read_text()
READERS = {"claude": "claude-sonnet-5", "haiku": "claude-haiku-4-5", "fable": "claude-fable-5-1"}
OUT = ROOT / "data" / "reread-2026-10-16"


def params(name, text):
    content = [{"type": "text", "text": INSTRUCTION, "cache_control": {"type": "ephemeral"}},
               {"type": "text", "text": f"\n\n--- ANSWER ---\n{text}"}]
    body = {"model": READERS[name], "messages": [{"role": "user", "content": content}]}
    if name == "claude":
        body.update(max_tokens=800, thinking={"type": "disabled"})
    elif name == "haiku":
        body.update(max_tokens=800, temperature=0)
    else:
        body.update(max_tokens=2000, thinking={"type": "adaptive"}, output_config={"effort": "low"})
    return body


def select(stage):
    answers = [r for r in load_answers() if r["arm"] == "one_shot"]
    if stage == "gate":
        hand = json.load(open(ROOT / "data" / "human_labels.json"))
        answers = [r for r in answers if item_id(r) in hand]
    return answers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["gate", "all"], required=True)
    ap.add_argument("--estimate", action="store_true"); ap.add_argument("--submit", action="store_true"); ap.add_argument("--collect", action="store_true")
    a = ap.parse_args()
    answers = select(a.stage); d = OUT / a.stage; d.mkdir(parents=True, exist_ok=True); log = d / "batch.json"
    if a.estimate:
        chars = sum(len(r["response"]) for r in answers); ins = len(INSTRUCTION)
        for name, model in READERS.items():
            u = {"input_tokens": chars / 4, "cache_read_input_tokens": len(answers) * ins / 4, "output_tokens": len(answers) * (150 if name != "fable" else 600)}
            print(f"{name:7} {model:18} {len(answers)} requests, about ${usd(model, u, True):.2f} at batch list price")
        return
    if a.submit:
        reqs, ids = [], {}
        for name in READERS:
            for r in answers:
                cid = f"{name}_{item_id(r).replace('|', '_')}"; ids[cid] = [name, item_id(r)]
                reqs.append({"custom_id": cid, "params": params(name, r["response"])})
        bid = P.create_batch(reqs)
        log.write_text(json.dumps({"batch_id": bid, "n": len(reqs), "ids": ids, "submitted": time.strftime("%Y-%m-%d %H:%M:%S")}))
        print(f"submitted batch {bid} with {len(reqs)} requests -> {log}")
        return
    if a.collect:
        meta = json.loads(log.read_text()); st = P.poll_batch(meta["batch_id"], every=60)
        results = P.fetch_batch_results(st); by_id = {item_id(r): r for r in answers}
        files = {n: open(d / f"{n}.jsonl", "w") for n in READERS}; spend = 0.0; errs = 0; n_ok = 0
        for cid, res in results.items():
            name, iid = meta["ids"][cid]; r = by_id[iid]
            if res.get("type") != "succeeded":
                errs += 1; print("  not succeeded:", cid, res.get("type")); continue
            msg = res["message"]; spend += usd(READERS[name], msg.get("usage", {}), True); n_ok += 1
            parsed = X._parse_json_block(text_of(msg))
            for row in X.rows_from_extraction(r, parsed, name): files[name].write(json.dumps(row) + "\n")
            if not parsed.get("brands"):
                files[name].write(json.dumps({"item_id": iid, "situation": r["situation"], "arm": r["arm"], "ai": r["ai"],
                                              "extractor": name, "brand_raw": None, "brand": None, "mentioned": 0, "picked": 0}) + "\n")
        for f in files.values(): f.close()
        print(f"{n_ok} succeeded, {errs} not; batch cost ${spend:.2f} by list price -> {d}")


if __name__ == "__main__":
    main()
