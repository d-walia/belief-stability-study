#!/usr/bin/env python3
"""Wikidata / Wikipedia signals for every brand in the union (CC0 data, public API, no account).

    python3 analysis/fetch_wikidata.py            # -> data/tiers/wikidata.json

Per brand: best-matching Wikidata entity (search restricted to descriptions that look like a company,
product or software), number of Wikipedia sitelinks (language editions), employees (P1128), inception
year (P571), headquarters country (P159 -> P17, or P17 directly), and whether an English article exists.
Name-list only; no study data is read. Polite: one request per second, contact User-Agent, 30 s back-off on HTTP 429; re-runs skip brands already matched.
"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "belief-stability-study/1.0 (academic research on AI brand recommendations; https://github.com/d-walia; https://osf.io/sn23j/)"}
API = "https://www.wikidata.org/w/api.php"
COMPANY_WORDS = re.compile(r"compan|software|platform|service|startup|business|provider|firm|application|tool|SaaS|website|brand|corporation|enterprise|product|payment|fintech|bank|open[- ]source|framework|library", re.I)


def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            err = e; time.sleep(30 if "429" in str(e) else 2 * (attempt + 1))
    print("  failed:", url[:120], err); return None


def search(name):
    q = urllib.parse.urlencode({"action": "wbsearchentities", "search": name, "language": "en", "limit": 8, "format": "json", "type": "item"})
    data = get(f"{API}?{q}"); time.sleep(1.0)
    if not data: return None
    hits = data.get("search", [])
    good = [h for h in hits if COMPANY_WORDS.search(h.get("description", "") or "")]
    return (good or hits or [None])[0]


def entity(qid):
    q = urllib.parse.urlencode({"action": "wbgetentities", "ids": qid, "props": "sitelinks|claims|labels|descriptions", "languages": "en", "format": "json"})
    data = get(f"{API}?{q}"); time.sleep(1.0)
    if not data: return None
    return data["entities"].get(qid)


def claim_val(ent, prop):
    cl = ent.get("claims", {}).get(prop, [])
    for c in cl:
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v is not None: return v
    return None


COUNTRY_CACHE = {}
def country_label(qid):
    if qid in COUNTRY_CACHE: return COUNTRY_CACHE[qid]
    e = entity(qid); lab = (e or {}).get("labels", {}).get("en", {}).get("value") if e else None
    COUNTRY_CACHE[qid] = lab; return lab


def main():
    brands = json.loads((ROOT / "data" / "tiers" / "brands_to_tag.json").read_text())
    outp = ROOT / "data" / "tiers" / "wikidata.json"
    out = json.loads(outp.read_text()) if outp.exists() else {}
    todo = [c for c in brands if not (out.get(c) or {}).get("qid") and not (out.get(c) or {}).get("manual")]   # re-try anything unmatched (429s left holes)
    print(f"{len(brands)} brands, {len(todo)} to fetch")
    for i, canon in enumerate(todo, 1):
        name = brands[canon]["spellings"][0]
        hit = search(name)
        rec = {"name": name, "qid": None}
        if hit:
            ent = entity(hit["id"])
            if ent:
                emp = claim_val(ent, "P1128"); inc = claim_val(ent, "P571")
                hq = claim_val(ent, "P159"); ctry = claim_val(ent, "P17"); site = claim_val(ent, "P856")
                country = None
                if ctry and isinstance(ctry, dict): country = country_label(ctry.get("id"))
                elif hq and isinstance(hq, dict):
                    hqe = entity(hq.get("id")); c2 = claim_val(hqe, "P17") if hqe else None
                    if c2 and isinstance(c2, dict): country = country_label(c2.get("id"))
                rec.update(qid=hit["id"], label=hit.get("label"), description=hit.get("description"),
                           sitelinks=len(ent.get("sitelinks", {})), enwiki="enwiki" in ent.get("sitelinks", {}),
                           employees=(emp.get("amount") if isinstance(emp, dict) else None),
                           inception=(inc.get("time")[1:5] if isinstance(inc, dict) and inc.get("time") else None),
                           country=country, website=(site if isinstance(site, str) else None))
        out[canon] = rec
        if i % 25 == 0 or i == len(todo):
            outp.write_text(json.dumps(out, indent=1, ensure_ascii=False)); print(f"  {i}/{len(todo)} saved")
    found = sum(1 for r in out.values() if r.get("qid")); en = sum(1 for r in out.values() if r.get("enwiki"))
    print(f"done: {found} matched to a Wikidata item, {en} with an English Wikipedia article")


if __name__ == "__main__":
    main()
