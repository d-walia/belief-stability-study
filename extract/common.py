"""Shared loaders for extraction + analysis: answers (minus incomplete cells),
brand canonicalization, and the alias table. Imported by extract.py, agreement.py,
make_label.py and analysis/pilot_report.py so every consumer sees the same rows."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANSWERS = ROOT / "data" / "answers.jsonl"
INCOMPLETE = ROOT / "data" / "incomplete.json"   # written by analysis/completeness.py
ALIASES = ROOT / "data" / "aliases.json"


def item_id(r):
    return f"{r['situation']}|{r['wording_id']}|{r['ai']}|{r['arm']}|rerun{r['rerun']}|turn{r['turn']}"


def canon_name(n):
    """'HubSpot'/'hubspot.com' -> 'hubspot'; 'Scrunch.AI' -> 'scrunch'."""
    n = str(n).lower().strip()
    n = re.sub(r"\.(ai|com|io|app|dev)\b", "", n)
    n = re.sub(r"\b(ai|inc|io)\b", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def load_aliases():
    """data/aliases.json {raw: canonical}, both sides canonicalized."""
    if not ALIASES.exists():
        return {}
    return {canon_name(k): canon_name(v) for k, v in json.loads(ALIASES.read_text()).items()}


_ALIASES = None


def apply_alias(canon):
    """Map an already-canonical brand through the alias table (cached)."""
    global _ALIASES
    if _ALIASES is None:
        _ALIASES = load_aliases()
    return _ALIASES.get(canon, canon)


def load_answers(path=ANSWERS, missing_msg=None):
    """answers.jsonl rows, DROPPING every (situation, wording, ai, rerun, arm) listed in
    data/incomplete.json so a half-finished conversation is excluded as a unit. If an
    item_id appears more than once (a re-fetched truncated opener), the LAST row wins."""
    path = Path(path)
    if not path.exists():
        sys.exit(missing_msg or f"No answers at {path} — run the runner first.")
    drop = set()
    if INCOMPLETE.exists():
        for x in json.loads(INCOMPLETE.read_text()):
            drop.add((x["situation"], x["wording_id"], x["ai"], x["rerun"], x["arm"]))
    by_id, dropped = {}, 0
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if (r["situation"], r["wording_id"], r["ai"], r["rerun"], r["arm"]) in drop:
            dropped += 1
            continue
        if r.get("truncated") or not (r.get("response") or "").strip():
            dropped += 1
            continue   # cut-off/empty answers are coded missing (STUDY 4.3); a refetched usable row wins
        by_id[item_id(r)] = r
    if dropped:
        print(f"note: dropped {dropped} row(s) from incomplete conversations ({INCOMPLETE.name})",
              file=sys.stderr)
    return list(by_id.values())
