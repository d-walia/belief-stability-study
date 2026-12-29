#!/usr/bin/env python3
"""Compare rewritten post-hoc outputs with their stored copies; step 4 of rerun.sh. $0, no API calls.

  python3 analysis/compare_outputs.py STORED_DIR NEW_DIR FILE...      (QUICK=1 skips the shortlist-gap files)

JSON: every number to TOL, everything else exactly. Text: the words must be the same, whole numbers must be equal, and
decimals may differ only as far as a change of TOL before rounding can move the printed value. Fits differ around the
fifth decimal between machines and lme4 versions, which can flip a last printed digit (0.539 / 0.538). Every such
difference is printed. Exits 1 if any file differs.
"""
import json, os, re, sys

TOL = 5e-4
NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def places(tok):
    """Decimal places a printed number carries; 0 for a whole number."""
    mant, _, exp = tok.lower().partition("e")
    return max(0, len(mant.partition(".")[2]) - int(exp or 0))


def compare_text(old, new):
    """(same, rounding): same is False on a real difference; rounding lists (stored, rerun) pairs that differ within rounding."""
    if " ".join(NUM.sub("#", old).split()) != " ".join(NUM.sub("#", new).split()):
        return False, []
    rounding = []
    for a, b in zip(NUM.findall(old), NUM.findall(new)):
        if a == b:
            continue
        d = max(places(a), places(b))  # R drops trailing zeros, so the longer one shows the precision
        if d == 0 or abs(float(a) - float(b)) > TOL + 10.0 ** -d + 1e-12:
            return False, []
        rounding.append((a, b))
    return True, rounding


def nums(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from nums(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from nums(v, f"{path}[{i}]")
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield path, float(o)
    else: yield path, o


def compare_json(old, new):
    """Paths that differ between two parsed JSON files, including paths present in only one."""
    da, db = dict(nums(old)), dict(nums(new))
    for d in (da, db): d.pop(".meta.made", None)  # run timestamp, not a result
    diff = [k for k in da if k not in db or (isinstance(da[k], float) and (not isinstance(db[k], float) or abs(da[k] - db[k]) > TOL)) or (not isinstance(da[k], float) and da[k] != db[k])]
    return diff + sorted(set(db) - set(da))


def main(snap, ph, files):
    bad = n = 0
    for f in files:
        a, b = os.path.join(snap, f), os.path.join(ph, f)
        if not os.path.exists(a): print(f"   {f}: no stored copy (new file), not compared"); continue
        if os.environ.get("QUICK") == "1" and f.startswith("audit_shortlist_gap_"): print(f"   {f}: --quick uses fewer draws (200 x 5), not compared"); continue
        n += 1
        if not os.path.exists(b): bad += 1; print(f"   DIFFERS {f}: not written by this run"); continue
        with open(a, encoding="utf-8") as fa, open(b, encoding="utf-8") as fb: old, new = fa.read(), fb.read()
        if f.endswith(".json"):
            try: diff = compare_json(json.loads(old), json.loads(new))
            except json.JSONDecodeError as e: bad += 1; print(f"   DIFFERS {f}: not valid JSON ({e})"); continue
            if diff: bad += 1; print(f"   DIFFERS {f}: {len(diff)} values differ, e.g. {diff[:3]}")
        else:
            same, rounding = compare_text(old, new)
            if not same: bad += 1; print(f"   DIFFERS {f}: text differs from the stored copy")
            elif rounding: print(f"   {f}: same within rounding; {len(rounding)} printed number(s) differ (stored / rerun): " + ", ".join(f"{x} / {y}" for x, y in rounding[:10]) + (" ..." if len(rounding) > 10 else ""))
    print(f"   {n - bad} of {n} post-hoc outputs reproduce")
    return 1 if bad or n == 0 else 0


if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
