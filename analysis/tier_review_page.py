#!/usr/bin/env python3
"""Render data/tiers/tiers.json as the review page (HTML to stdout path given as argv[1])."""
import json, html, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
t = json.loads((ROOT / "data" / "tiers" / "tiers.json").read_text())
order = [("leaders", "Leaders", "L1: top of the G2 category listing with a large review base (rank 1 to 3 with 500+ reviews, or 4 to 5 with 1,000+)"),
         ("established", "Established", "L2 and L3: on the G2 page with 50+ reviews, or a top-200,000 website, or 3+ Wikipedia editions, or 100+ staff"),
         ("longtail", "Long tail", "L4 and L5: every other identifiable vendor, including the few known to be based outside the US"),
         ("OOC", "Out of category", "Platforms, generic tools and channels named as a workaround; reported apart, not in any tier"),
         ("U", "Not a vendor", "Open-source projects or generic phrases")]
fmt = lambda v: "" if v is None else (f"{v:,}" if isinstance(v, int) else str(v))
secs = []
for key, title, desc in order:
    items = sorted([v for v in t.values() if v["band"] == key], key=lambda v: v["name"].lower())
    rows = []
    for v in items:
        e = v["evidence"]; g = e.get("g2"); g2s = f"#{g['rank']} / {g['reviews']:,}" if g else ""; src = v["source"]
        others = ", ".join(x for x in v["spellings"] if x != v["name"])[:90]
        rows.append(f"<tr><td>{html.escape(v['name'])}<div class=o>{html.escape(others)}</div></td><td class=m>{v['tier']}</td><td class=m>{','.join(map(str, v['situations']))}</td><td class=m>{html.escape(g2s)}</td><td class=m>{fmt(e.get('tranco'))}</td><td class=m>{html.escape(e.get('domain') or '')}</td><td class=m>{fmt(e.get('sitelinks'))}</td><td class=m>{fmt(e.get('employees'))}</td><td class=m>{html.escape(e.get('country') or '')}</td><td class=m>{fmt(e.get('hn_stories_3y'))}</td><td class=m>{fmt(e.get('ph_best_votes'))}</td><td class=m title=\"{html.escape(src)}\">{html.escape(src.split(':')[0])}</td></tr>")
    secs.append(f"<h2 id={key}>{title} <span class=n>{len(items)}</span></h2><p class=d>{html.escape(desc)}</p><div class=w><table><thead><tr><th>Brand</th><th>Rung</th><th>Sits</th><th>G2 rank / reviews</th><th>Tranco</th><th>Domain</th><th>Wiki eds</th><th>Employees</th><th>HQ</th><th>HN 3y</th><th>PH votes</th><th>Source</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>")
nav = " ".join(f'<a href="#{k}">{ti}</a>' for k, ti, _ in order)
cnt = {k: sum(1 for v in t.values() if v["band"] == k) for k, _, _ in order}
page = f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Prominence Tier Review</title>
<style>:root{{--bg:#f7f5ef;--ink:#1e2624;--mute:#6a736f;--line:#d9d5ca;--acc:#2f6f5e}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#15191a;--ink:#e9e6df;--mute:#9aa39e;--line:#2e3634;--acc:#5fb597}}}}
:root[data-theme=dark]{{--bg:#15191a;--ink:#e9e6df;--mute:#9aa39e;--line:#2e3634;--acc:#5fb597}}
body{{margin:0;padding:16px;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,system-ui,sans-serif;max-width:1150px}}
h1{{font-size:20px;margin:0 0 4px}} p.i{{color:var(--mute);margin:0 0 12px;font-size:13px}} nav a{{margin-right:12px;color:var(--acc);font-weight:600;text-decoration:none}}
h2{{font-size:17px;margin:22px 0 2px;border-top:1px solid var(--line);padding-top:12px}} .n{{color:var(--mute);font-weight:400;font-size:14px}} p.d{{color:var(--mute);margin:0 0 8px;font-size:13px}}
.w{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;min-width:900px}} th,td{{text-align:left;padding:4px 6px;border-bottom:1px solid var(--line);vertical-align:top;white-space:nowrap}} th{{font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}} td.m{{color:var(--mute);font-size:13px}} .o{{color:var(--mute);font-size:11px;white-space:normal;max-width:240px}}</style></head><body>
<h1>Prominence tiers</h1><p class=i>{len(t)} brands at company level in three tiers: Leaders {cnt['leaders']}, Established {cnt['established']}, Long tail {cnt['longtail']}, plus {cnt['OOC']} out-of-category names and {cnt['U']} non-vendors reported apart. Brand = the name a buyer recognises as the seller; product lines and tiers are merged beneath it in small type, distinct brands stay separate even when owned. Rung keeps the five-step label from the audit paper's ladder. Hover Source to read an override's reason.</p>
<nav>{nav}</nav>{''.join(secs)}</body></html>"""
Path(sys.argv[1]).write_text(page); print("html", len(page), cnt)
