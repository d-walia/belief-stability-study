#!/usr/bin/env python3
"""Hacker News awareness signal per brand (public Algolia HN Search API, no key, fair use).

    python3 analysis/fetch_hn.py     # -> data/tiers/hn.json

For each brand: number of HN stories in the last 3 years whose URL is on the company's domain
(restrictSearchableAttributes=url), which avoids false hits on generic names (Close, Front, Count).
Domains come from analysis/make_tiers.py's resolution (Wikidata website, manual table, or a verified guess).
One request per 0.6 s. Sensitivity signal only; not a tier input.
"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "analysis"))
tiers = json.loads((ROOT / "data" / "tiers" / "tiers.json").read_text())
UA = {"User-Agent": "belief-stability-study/1.0 (academic research; https://github.com/d-walia)"}
since = int(time.time()) - 3 * 365 * 86400
out_p = ROOT / "data" / "tiers" / "hn.json"; out = json.loads(out_p.read_text()) if out_p.exists() else {}
todo = [(k, v) for k, v in tiers.items() if k not in out]
for i, (canon, v) in enumerate(todo, 1):
    dom = (v.get("evidence") or {}).get("domain"); rec = {"name": v["spellings"][0], "domain": dom, "stories_3y": None}
    if dom:
        q = urllib.parse.urlencode({"query": dom, "tags": "story", "restrictSearchableAttributes": "url", "numericFilters": f"created_at_i>{since}", "hitsPerPage": 0})
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://hn.algolia.com/api/v1/search?{q}", headers=UA), timeout=30) as r:
                rec["stories_3y"] = json.loads(r.read().decode()).get("nbHits")
        except Exception as e:
            rec["error"] = str(e)[:80]
        time.sleep(0.6)
    out[canon] = rec
    if i % 50 == 0 or i == len(todo): out_p.write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(f"  {i}/{len(todo)}")
print("done:", sum(1 for r in out.values() if r.get("stories_3y") is not None), "brands with a count")
