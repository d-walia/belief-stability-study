#!/usr/bin/env python3
"""Third extractor through the Anthropic Message Batches API with the shared instruction as a cached
prefix. Same instruction file, same settings as the live Sonnet/Haiku passes (Sonnet and Haiku: thinking off, no sampling
parameters, max_tokens 800; Fable: adaptive thinking at low effort, max_tokens 2000); only delivery (batch) and billing (prompt cache) differ.

    source ~/.zshrc
    python3 extract/batch_extract.py --probe                       # one live request, prints parse + usage
    python3 extract/batch_extract.py --submit                      # -> data/logs/<name>-batch.json
    python3 extract/batch_extract.py --collect                     # poll, then write data/extractions/<name>.jsonl

Defaults: --model claude-fable-5-1 --name fable --answers data/answers.jsonl --extract-dir data/extractions.
"""
import argparse, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner")); sys.path.insert(0, str(ROOT / "extract"))
import providers as P  # noqa: E402
from common import item_id, load_answers  # noqa: E402
import extract as X  # noqa: E402

PRICE = {"claude-fable-5-1": (10, 50, 0.25), "claude-sonnet-5": (2, 10, 0.20), "claude-haiku-4-5": (1, 5, 0.10)}  # $/MTok in, out, cache read


def params(model, text):
    # Fable 5.1 does not accept thinking "disabled"; adaptive thinking at low effort is the closest setting
    # to the Sonnet/Haiku passes (thinking off). Recorded in STUDY.md as the one settings difference.
    return {"model": model, "max_tokens": 2000, "thinking": {"type": "adaptive"}, "output_config": {"effort": "low"},
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": X.EXTRACT_INSTRUCTION, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": f"\n\n--- ANSWER ---\n{text}"}]}]}


def text_of(msg):
    return "".join(b.get("text", "") for b in msg.get("content", []) if b.get("type") == "text")


def usd(model, u, batch):
    pi, po, pc = PRICE.get(model, (10, 50, 0.25)); d = 0.5 if batch else 1.0
    return d * (u.get("input_tokens", 0) * pi + u.get("cache_creation_input_tokens", 0) * pi * 1.25
                + u.get("cache_read_input_tokens", 0) * pc + u.get("output_tokens", 0) * po) / 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="claude-fable-5-1"); ap.add_argument("--name", default="fable")
    ap.add_argument("--answers", default=str(ROOT / "data" / "answers.jsonl"))
    ap.add_argument("--extract-dir", default=str(ROOT / "data" / "extractions"))
    ap.add_argument("--probe", action="store_true"); ap.add_argument("--submit", action="store_true"); ap.add_argument("--collect", action="store_true")
    a = ap.parse_args()
    answers = load_answers(Path(a.answers)); log = ROOT / "data" / "logs" / f"{a.name}-batch.json"

    if a.probe:
        r = answers[0]; body = params(a.model, r["response"])
        data, latency = P.post_json(f"{P.env('ANTHROPIC_BASE_URL')}/v1/messages", P.anthropic_headers(), body)
        parsed = X._parse_json_block(text_of(data)); u = data.get("usage", {})
        print("model:", data.get("model"), "stop:", data.get("stop_reason"), f"latency {latency:.1f}s" if latency else "")
        print("usage:", u, f"-> ${usd(a.model, u, False):.4f} live")
        print("parsed:", json.dumps(parsed)[:600])
        print("item:", item_id(r))
        return

    if a.submit:
        reqs = [{"custom_id": item_id(r).replace("|", "_"), "params": params(a.model, r["response"])} for r in answers]
        ids = {item_id(r).replace("|", "_"): item_id(r) for r in answers}
        bid = P.create_batch(reqs)
        log.write_text(json.dumps({"batch_id": bid, "model": a.model, "n": len(reqs), "ids": ids, "submitted": time.strftime("%Y-%m-%d %H:%M:%S")}))
        print(f"submitted batch {bid} with {len(reqs)} requests -> {log}")
        return

    if a.collect:
        meta = json.loads(log.read_text()); st = P.poll_batch(meta["batch_id"], every=60)
        results = P.fetch_batch_results(st); by_id = {item_id(r): r for r in answers}
        out = Path(a.extract_dir) / f"{a.name}.jsonl"; Path(a.extract_dir).mkdir(parents=True, exist_ok=True)
        n = errs = 0; spend = 0.0; cache_hits = 0
        with out.open("w") as f:
            for cid, res in results.items():
                iid = meta["ids"][cid]; r = by_id[iid]
                if res.get("type") != "succeeded":
                    errs += 1; print("  not succeeded:", iid, res.get("type")); continue
                msg = res["message"]; u = msg.get("usage", {}); spend += usd(a.model, u, True)
                cache_hits += int(u.get("cache_read_input_tokens", 0) > 0)
                parsed = X._parse_json_block(text_of(msg))
                rows = X.rows_from_extraction(r, parsed, a.name)
                for row in rows: f.write(json.dumps(row) + "\n")
                if not parsed.get("brands"):
                    f.write(json.dumps({"item_id": iid, "situation": r["situation"], "arm": r["arm"], "ai": r["ai"],
                                        "extractor": a.name, "brand_raw": None, "brand": None, "mentioned": 0, "picked": 0}) + "\n")
                n += 1
        print(f"{a.name}: {n} answers written to {out}, {errs} errored, cache hits on {cache_hits}, batch cost ${spend:.2f} by list price")


if __name__ == "__main__":
    main()
