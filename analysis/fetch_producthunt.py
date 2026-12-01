#!/usr/bin/env python3
"""Product Hunt launch signal per brand (official API v2, developer token, non-commercial research use).

    source ~/.zshrc && python3 analysis/fetch_producthunt.py     # -> data/tiers/producthunt.json

For each brand with a resolved domain (from tiers.json evidence): posts whose website is on that domain,
returning launch count, best single-launch votes and total votes. One request every 3 s, 2 min back-off on HTTP 429 (fair use).
Sensitivity signal only; not a tier input.
"""
import json, os, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOK = os.environ.get("PRODUCTHUNT_TOKEN"); assert TOK, "PRODUCTHUNT_TOKEN not set (source ~/.zshrc)"
tiers = json.loads((ROOT / "data" / "tiers" / "tiers.json").read_text())
out_p = ROOT / "data" / "tiers" / "producthunt.json"; out = json.loads(out_p.read_text()) if out_p.exists() else {}
Q = "query($u:String){ posts(first:5, url:$u, order:VOTES){ edges{ node{ name votesCount createdAt } } } }"
todo = [(k, v) for k, v in tiers.items() if k not in out]
for i, (canon, v) in enumerate(todo, 1):
    dom = (v.get("evidence") or {}).get("domain"); rec = {"name": v["spellings"][0], "domain": dom, "launches": None}
    if dom:
        body = json.dumps({"query": Q, "variables": {"u": f"https://{dom}"}}).encode()
        req = urllib.request.Request("https://api.producthunt.com/v2/api/graphql", data=body, headers={"Authorization": f"Bearer {TOK}", "Content-Type": "application/json", "User-Agent": "belief-stability-study/1.0"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=30) as r: data = json.loads(r.read().decode())
                edges = (data.get("data") or {}).get("posts", {}).get("edges", [])
                votes = [e["node"]["votesCount"] for e in edges]
                rec.update(launches=len(edges), best_votes=max(votes) if votes else 0, total_votes=sum(votes),
                           first_launch=min((e["node"]["createdAt"] for e in edges), default=None)[:10] if edges else None)
                break
            except Exception as e:
                rec["error"] = str(e)[:80]; time.sleep(120 if "429" in str(e) else 5)
        time.sleep(3.0)
    out[canon] = rec
    if i % 50 == 0 or i == len(todo): out_p.write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(f"  {i}/{len(todo)}")
print("done:", sum(1 for r in out.values() if r.get("launches") is not None), "brands queried")
