"""Same leader in forced and commit? (2026-11-01, post-hoc, asked by the Parikh 2610.28272 comparison.)

For each assistant and situation, the leader is the most-picked brand across the 15 askings of an arm. Compares the
forced arm (one message, must pick) with the commit arm (follow-up turn, must pick). Reports how often the leaders
match (strict: both arms have a single leader and it is the same; loose: the arms' tied-top sets overlap), and the
share of commit picks that go to the forced leader. Labels and filters as in audit_shortlist_2026-10-12.py.
Output: data/analysis/posthoc/audit_leader_forced_commit_2026-11-01.json
"""
import json, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NO_PICK = "__no_pick__"; AIS = ["openai", "gemini", "anthropic"]
def vote(d):
    c = collections.Counter(d.values()); top = [k for k, x in c.items() if x == max(c.values())]
    return top[0] if len(top) == 1 else (d["claude"] if d.get("claude") in top else sorted(top)[0])
cells = [json.loads(l) for l in open(ROOT / "data/analysis/cells.jsonl")]
by_item = collections.defaultdict(dict); meta = {}
for r in cells: by_item[r["item_id"]][r["extractor"]] = r; meta[r["item_id"]] = r
main = lambda m: m["situation"] <= 20 and m["wording"] != "n"
picks = collections.defaultdict(list)   # (ai, arm, situation) -> picks
for i, exs in by_item.items():
    m = meta[i]
    if not main(m) or m["arm"] not in ("one_shot_forced", "commit") or vote({e: exs[e]["entered"] for e in exs}) != 1: continue
    p = vote({e: exs[e]["pick"] for e in exs})
    if p != NO_PICK: picks[(m["ai"], m["arm"], m["situation"])].append(p)
def top(ps):
    c = collections.Counter(ps); return {k for k, x in c.items() if x == max(c.values())} if c else set()
out = {}
for ai in AIS:
    sits = sorted({s for a, _, s in picks if a == ai}); strict = loose = n = 0; share = []; differ = []
    for s in sits:
        f, c = picks[(ai, "one_shot_forced", s)], picks[(ai, "commit", s)]
        if not f or not c: continue
        tf, tc = top(f), top(c); n += 1
        strict += len(tf) == 1 and tf == tc; loose += bool(tf & tc)
        if len(tf) == 1: share.append(sum(p in tf for p in c) / len(c))
        if not tf & tc: differ.append({"situation": s, "forced": sorted(tf), "commit": sorted(tc)})
    out[ai] = {"situations": n, "same_leader_strict": strict, "same_leader_loose": loose,
               "commit_share_to_forced_leader_mean": round(sum(share) / len(share), 3) if share else None,
               "differ": differ}
json.dump(out, open(ROOT / "data/analysis/posthoc/audit_leader_forced_commit_2026-11-01.json", "w"), indent=1)
print(json.dumps(out, indent=1))
