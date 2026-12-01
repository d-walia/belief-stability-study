#!/usr/bin/env python3
"""Extraction: turn each assistant answer into per-brand mentioned/picked rows.

No brand list is fixed in advance — the brand set is the union of everything any
extractor names (STUDY.md 4.7). Two columns per (answer, brand):
  mentioned  the brand was offered as an option
  picked     the brand the answer explicitly endorses as the single best (the stated pick, for commit);
             an unordered list with no endorsement = no pick; first-listed is a derived sensitivity column

Two extractors are run and compared (see agreement.py); the gate is Cohen's
kappa >= 0.80 on both columns against a hand-coded sample before any result is read.

    # Extractor B — claude-haiku-4-5 via the gateway (non-subject model; temperature 0)
    python3 extract/extract.py haiku
    python3 extract/extract.py gemini     # optional third opinion only (Gemini is a subject model)

    # Extractor A — Claude Code subagent, $0 on Max:
    python3 extract/extract.py prompts            # writes extract/subagent_tasks.jsonl
    #   ...a subagent fills each task's "brands" and writes extract/subagent_out.jsonl...
    python3 extract/extract.py ingest --extractor claude --file extract/subagent_out.jsonl

    # Merge every extractor, apply the alias table, write the union brand list
    python3 extract/extract.py union

Alias table: data/aliases.json, company level (e.g. {"saleshub":"hubspot"}). Applied
after canonicalization. Committed before unblinding (STUDY.md 4.7).
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "runner"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, canon_name, item_id, load_aliases, load_answers  # noqa: E402,F401

EXTRACT_DIR = ROOT / "data" / "extractions"
ANSWERS_PATH = None   # None = data/answers.jsonl; set by --answers for the tier-check files

EXTRACT_INSTRUCTION = (ROOT / "extract" / "INSTRUCTION.txt").read_text()  # single source, shared by every extractor


def _parse_json_block(text):
    """Pull the first JSON object out of a model reply (tolerates ```json fences)."""
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    m = re.search(r"\{.*\}", t, re.DOTALL)
    if not m:
        return {"brands": []}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"brands": []}


def gemini_extract(text):
    import providers as P
    body = {"contents": [{"role": "user",
                          "parts": [{"text": f"{EXTRACT_INSTRUCTION}\n\n--- ANSWER ---\n{text}"}]}],
            "generationConfig": {"maxOutputTokens": 800,
                                 "responseMimeType": "application/json"}}
    url, headers, _route = P.gemini_live_route(P.MODELS["gemini"])   # Vertex when GEMINI_VIA_VERTEX=1, else AI Studio
    data, _ = P.post_json(url, headers, body)
    parts = data["candidates"][0]["content"].get("parts", [])
    return _parse_json_block("".join(p.get("text", "") for p in parts))


def haiku_extract(text):
    """Second AI extractor on a NON-subject model (claude-haiku-4-5 is not one of the three
    assistants under test), so extractor error is not correlated with any arm's own idiom
    (design review 2026-09-14, item 2). Same instruction, temperature 0, JSON out."""
    import providers as P
    body = {"model": "claude-haiku-4-5", "max_tokens": 800, "temperature": 0,
            "messages": [{"role": "user", "content": f"{EXTRACT_INSTRUCTION}\n\n--- ANSWER ---\n{text}"}]}
    data, _ = P.post_json(f"{P.env('ANTHROPIC_BASE_URL')}/v1/messages",
                          {"x-api-key": P.env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}, body)
    return _parse_json_block("".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"))


def sonnet_extract(text):
    """Extractor A through the API on the registered model claude-sonnet-5 (thinking off, no sampling
    parameters: Sonnet 5 rejects temperature). Same instruction as every other extractor. Added
    2026-09-24 so extraction never runs as Claude Code subagents again (STUDY.md lessons)."""
    import providers as P
    body = {"model": "claude-sonnet-5", "max_tokens": 800, "thinking": {"type": "disabled"},
            "messages": [{"role": "user", "content": f"{EXTRACT_INSTRUCTION}\n\n--- ANSWER ---\n{text}"}]}
    data, _ = P.post_json(f"{P.env('ANTHROPIC_BASE_URL')}/v1/messages",
                          {"x-api-key": P.env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}, body)
    return _parse_json_block("".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"))


def rows_from_extraction(r, parsed, extractor):
    out = []
    for br in parsed.get("brands", []):
        name = str(br.get("name", "")).strip()
        if not name:
            continue
        out.append({"item_id": item_id(r), "situation": r["situation"], "arm": r["arm"],
                    "ai": r["ai"], "extractor": extractor,
                    "brand_raw": name, "brand": canon_name(name),
                    "mentioned": 1 if br.get("mentioned", True) else 0,
                    "warned": 1 if br.get("warned", False) else 0,
                    "picked": 1 if br.get("picked", False) else 0})
    return out


def run_api_extractor(name, fn):
    answers = load_answers(*( [ANSWERS_PATH] if ANSWERS_PATH else [] ))
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EXTRACT_DIR / f"{name}.jsonl"
    done = {json.loads(l)["item_id"] for l in out_path.read_text().splitlines()} if out_path.exists() else set()
    n = 0
    with out_path.open("a") as f:
        for r in answers:
            if item_id(r) in done:
                continue
            parsed = fn(r["response"])
            for row in rows_from_extraction(r, parsed, name):
                f.write(json.dumps(row) + "\n")
            # an answer with zero brands still needs a marker so agreement sees it
            if not parsed.get("brands"):
                f.write(json.dumps({"item_id": item_id(r), "situation": r["situation"], "arm": r["arm"],
                                    "ai": r["ai"], "extractor": name, "brand_raw": None,
                                    "brand": None, "mentioned": 0, "picked": 0}) + "\n")
            n += 1
    print(f"{name} extractor: {n} answers -> {out_path}")


def run_gemini():
    run_api_extractor("gemini", gemini_extract)


def run_haiku():
    run_api_extractor("haiku", haiku_extract)


def run_sonnet():
    run_api_extractor("claude", sonnet_extract)


def write_prompts():
    answers = load_answers(*( [ANSWERS_PATH] if ANSWERS_PATH else [] ))
    task_path = ROOT / "extract" / "subagent_tasks.jsonl"
    with task_path.open("w") as f:
        for r in answers:
            f.write(json.dumps({"item_id": item_id(r), "instruction": EXTRACT_INSTRUCTION,
                                "answer": r["response"]}) + "\n")
    print(f"wrote {len(answers)} extraction tasks -> {task_path}\n"
          "Have a Claude Code subagent read each task, apply the instruction to `answer`, and write\n"
          "one line per task to extract/subagent_out.jsonl as {\"item_id\":..,\"brands\":[...]}, then run:\n"
          "  python3 extract/extract.py ingest --extractor claude --file extract/subagent_out.jsonl")


def ingest(extractor, file):
    answers = {item_id(r): r for r in load_answers(*( [ANSWERS_PATH] if ANSWERS_PATH else [] ))}
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EXTRACT_DIR / f"{extractor}.jsonl"
    n = 0
    with out_path.open("w") as f:
        for line in Path(file).read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            r = answers.get(rec["item_id"])
            if not r:
                print(f"  warn: item_id not in answers: {rec['item_id']}", file=sys.stderr)
                continue
            brands = rec.get("brands", [])
            for row in rows_from_extraction(r, {"brands": brands}, extractor):
                f.write(json.dumps(row) + "\n")
            if not brands:
                f.write(json.dumps({"item_id": rec["item_id"], "situation": r["situation"], "arm": r["arm"],
                                    "ai": r["ai"], "extractor": extractor, "brand_raw": None,
                                    "brand": None, "mentioned": 0, "picked": 0}) + "\n")
            n += 1
    print(f"{extractor} extractor: ingested {n} answers -> {out_path}")


def build_union():
    aliases = load_aliases()
    seen, files = {}, sorted(EXTRACT_DIR.glob("*.jsonl")) if EXTRACT_DIR.exists() else []
    if not files:
        sys.exit("No extractions yet in data/extractions/.")
    for fp in files:
        for line in fp.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if not row.get("brand"):
                continue
            b = aliases.get(row["brand"], row["brand"])
            seen.setdefault(b, set()).add(row["brand_raw"])
    union = {b: sorted(v) for b, v in sorted(seen.items())}
    (ROOT / "data" / "brands_union.json").write_text(json.dumps(union, indent=2))
    print(f"union brand list: {len(union)} brands (alias table: {len(aliases)} entries) "
          f"-> data/brands_union.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--answers", help="answers file (default data/answers.jsonl); e.g. data/tier-free/answers.jsonl")
    ap.add_argument("--extract-dir", help="where to write extractions (default data/extractions); e.g. data/tier-free/extractions")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sonnet", help="run extractor A through the API on claude-sonnet-5 (the registered extractor A model)")
    sub.add_parser("haiku", help="run the Haiku extractor via the gateway (default extractor B: non-subject model)")
    sub.add_parser("gemini", help="run the Gemini Flash extractor via the gateway (Gemini is a subject model; use only as a third opinion)")
    sub.add_parser("prompts", help="write per-answer extraction tasks for a Claude Code subagent")
    ing = sub.add_parser("ingest", help="load a subagent/extractor output file")
    ing.add_argument("--extractor", required=True)
    ing.add_argument("--file", required=True)
    sub.add_parser("union", help="merge extractors, apply aliases, write the union brand list")
    args = ap.parse_args()
    global ANSWERS_PATH, EXTRACT_DIR
    if args.answers:
        ANSWERS_PATH = Path(args.answers)
    if args.extract_dir:
        EXTRACT_DIR = Path(args.extract_dir)
    if args.cmd == "sonnet":
        run_sonnet()
    elif args.cmd == "haiku":
        run_haiku()
    elif args.cmd == "gemini":
        run_gemini()
    elif args.cmd == "prompts":
        write_prompts()
    elif args.cmd == "ingest":
        ingest(args.extractor, args.file)
    elif args.cmd == "union":
        build_union()


if __name__ == "__main__":
    main()
