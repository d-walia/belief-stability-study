#!/usr/bin/env bash
# One-command rerun of the analysis, for checking that every number still reproduces. $0: no API calls.
#
#   ./rerun.sh           full rerun (2,000 bootstraps, 5,000 permutations; several hours)
#   ./rerun.sh --quick   point estimates and rough intervals (200 / 200; under an hour)
#
# What is checked:
#   (1) input fingerprints: every file in DATA-SHA256SUMS.txt must match its SHA-256, except the files step 4
#       rewrites (listed in REWRITES below) and anything under data/rerun/;
#   (2) the analysis tables are rebuilt into data/rerun/analysis, and dataset.jsonl and cells.jsonl must be
#       byte-identical to data/analysis/;
#   (3) the linear model and alpha are refitted per assistant into data/rerun/results, and the 51 stored point
#       estimates in data/analysis/results/results.json must reproduce to within 5e-4. In a full rerun their
#       stored bootstrap intervals must too (replicates are seeded one by one); --quick skips the intervals.
# What is rerun but not compared:
#   (4) the post-hoc, exploratory and audit scripts, which rewrite the REWRITES files in data/analysis/posthoc/ in
#       place; the post-hoc step reads the stored bootstrap replicates rather than redrawing them.
# Nothing under data/analysis/results is overwritten. A failed command is logged and the later steps still run.
# Exits nonzero, with a FAILED summary at the end, if any check in steps 1 to 4 fails or any command fails
# (step 4 compares every rewritten post-hoc output with its stored copy; the copies are kept in data/rerun/posthoc-before).
# Log: data/rerun/rerun.log
set -u
cd "$(dirname "$0")" || exit 1
case "${1:-}" in
  "") ;;
  --quick) ;;
  *) echo "usage: ./rerun.sh [--quick]   (unknown argument: $1; a full run takes about 6 hours and rewrites data/rerun/)" >&2; exit 2 ;;
esac
B=2000; P=5000; [ "${1:-}" = "--quick" ] && { B=200; P=200; }
export N_CORES=${N_CORES:-4}
R=data/rerun; mkdir -p "$R"; LOG="$R/rerun.log"; : > "$LOG"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
FAILS=()
fail() { FAILS+=("$*"); }
# run CMD...: output to the log; a failure is recorded and the script carries on
run() { say "run: $*"; "$@" >> "$LOG" 2>&1 || { say "FAILED: $*"; fail "command failed: $*"; return 1; }; }
# runto FILE CMD...: standard output to FILE, errors to the log; same failure handling
runto() { local out=$1; shift; say "run: $* > $out"; "$@" > "$out" 2>> "$LOG" || { say "FAILED: $*"; fail "command failed: $*"; return 1; }; }

# Files in data/analysis/posthoc/ that step 4 rewrites; step 1 skips exactly these (plus data/rerun/).
PH=data/analysis/posthoc
REWRITES="posthoc.json posthoc.md exploratory_2026-10-07.json exploratory_2026-10-07.md
audit_2026-10-11.json audit_2026-10-11.md audit_nopick_2026-10-11.json audit_nopick_2026-10-11.md
audit_turn1_2026-10-11.json audit_turn1_2026-10-11.md audit_shortlist_2026-10-12.md audit_shortlist_alpha_2026-10-12.json
audit_shortlist_sensitivity_2026-10-12.txt audit_shortlist_sensitivity_alpha_2026-10-12.txt audit_gate_majority_2026-10-12.txt
audit_shortlist_gap_2026-10-14.json audit_shortlist_gap_2026-10-14.txt audit_leader_forced_commit_2026-11-01.json"

say "1. data fingerprints (skipping data/rerun/ and the $(echo $REWRITES | wc -w | tr -d ' ') files step 4 rewrites)"
bad=$(SKIP="$REWRITES" PH="$PH" awk 'BEGIN { n = split(ENVIRON["SKIP"], a, /[ \n]+/); for (i = 1; i <= n; i++) if (a[i] != "") s[ENVIRON["PH"] "/" a[i]] = 1 }
  { p = substr($0, 67) } !(p in s) && p !~ /^data\/rerun\// { print }' DATA-SHA256SUMS.txt | shasum -a 256 -c - 2>&1 | grep -v ': OK$' || true)
[ -z "$bad" ] && say "   all files match" || { say "   MISMATCH:"; echo "$bad" | tee -a "$LOG"; fail "step 1: data fingerprint mismatch"; }

say "2. rebuild the analysis tables"
run python3 analysis/build_dataset.py --out "$R/analysis"
for f in dataset.jsonl cells.jsonl; do
  cmp -s "$R/analysis/$f" "data/analysis/$f" && say "   $f identical" || { say "   $f DIFFERS from data/analysis/$f"; fail "step 2: $f differs"; }
done

say "3. refit (B=$B, P=$P)"
for ai in openai gemini anthropic; do
  run Rscript analysis/run_analysis.R --unblind --fresh --engine lmm --ai $ai --B $B --P $P --dir "$R/analysis" --out "$R/results"
done
run Rscript analysis/run_analysis.R --merge --out "$R/results"
python3 - "$R/results/results.json" data/analysis/results/results.json "$B" <<'PY' | tee -a "$LOG"
import json, sys
new, old = (json.load(open(p)) for p in sys.argv[1:3])
full = int(sys.argv[3]) == int(old.get("meta", {}).get("B", -1))
keys = ["erho2_single", "erho2_design", "alpha"]; n = bad = ni = badi = 0
for sec, f in (("primary", keys), ("h1", ["linear_design5"]), ("h3", ["diff_b_minus_a"]), ("contrasts", ["d_erho2", "d_alpha"])):
    for k, v in old.get(sec, {}).items():
        for x in f:
            a, b = v.get(x), new.get(sec, {}).get(k, {}).get(x)
            if isinstance(a, (int, float)):
                n += 1
                if not isinstance(b, (int, float)) or abs(a - b) > 5e-4:
                    bad += 1; print(f"   DIFFERS {sec} {k} {x}: stored {a} rerun {b}")
            # intervals: bootstrap replicates are seeded one by one, so a full rerun must give the same bounds
            ca, cb = v.get(x + "_ci"), new.get(sec, {}).get(k, {}).get(x + "_ci")
            if full and isinstance(ca, list) and len(ca) == 2 and all(isinstance(c, (int, float)) for c in ca):
                ni += 1
                if not (isinstance(cb, list) and len(cb) == 2 and all(isinstance(c, (int, float)) and abs(c - d) <= 5e-4 for c, d in zip(cb, ca))):
                    badi += 1; print(f"   DIFFERS {sec} {k} {x}_ci: stored {ca} rerun {cb}")
print(f"   {n - bad} of {n} point estimates reproduce to 3 decimals")
print(f"   {ni - badi} of {ni} intervals reproduce to 3 decimals" if full else "   intervals not compared (--quick uses fewer bootstraps than the stored run)")
sys.exit(1 if bad or badi or n == 0 else 0)
PY
[ "${PIPESTATUS[0]}" -eq 0 ] || fail "step 3: point estimates or intervals differ (see DIFFERS lines)"

say "4. post-hoc, exploratory and audit scripts (outputs compared to the stored copies afterwards)"
# snapshot the stored post-hoc outputs so step 4 can be checked, not only rerun (fourth audit, T4)
SNAP="data/rerun/posthoc-before"; rm -rf "$SNAP"; mkdir -p "$SNAP"
for f in $REWRITES; do [ -f "$PH/$f" ] && cp "$PH/$f" "$SNAP/$f"; done
run Rscript analysis/posthoc_2026-10-06.R
run python3 analysis/exploratory_2026-10-07.py
run python3 analysis/audit_2026-10-11.py
run Rscript analysis/audit_nopick_2026-10-11.R
run Rscript analysis/audit_turn1_2026-10-11.R
run Rscript analysis/audit_shortlist_2026-10-12.R
run python3 analysis/audit_shortlist_2026-10-12.py
runto "$PH/audit_shortlist_sensitivity_2026-10-12.txt" Rscript analysis/audit_shortlist_sensitivity_2026-10-12.R
runto "$PH/audit_shortlist_sensitivity_alpha_2026-10-12.txt" python3 analysis/audit_shortlist_sensitivity_2026-10-12.py
runto "$PH/audit_gate_majority_2026-10-12.txt" python3 analysis/audit_gate_majority_2026-10-12.py
runto "$PH/audit_shortlist_gap_2026-10-14.txt" python3 analysis/audit_shortlist_gap_2026-10-14.py $([ "$B" = 200 ] && echo "200 5")
run python3 analysis/audit_leader_forced_commit_2026-11-01.py
# compare every rewritten post-hoc output with its stored copy: JSON numbers to 5e-4, text files byte for byte
QUICK=$([ "$B" = 200 ] && echo 1 || echo 0) python3 - "$SNAP" "$PH" $REWRITES <<'PY' | tee -a "$LOG"
import json, sys, os, filecmp
snap, ph, files = sys.argv[1], sys.argv[2], sys.argv[3:]
def nums(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from nums(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from nums(v, f"{path}[{i}]")
    elif isinstance(o, (int, float)) and not isinstance(o, bool): yield path, float(o)
    else: yield path, o
bad = 0; n = 0
for f in files:
    a, b = os.path.join(snap, f), os.path.join(ph, f)
    if not os.path.exists(a): print(f"   {f}: no stored copy (new file), not compared"); continue
    if os.environ.get("QUICK") == "1" and f.startswith("audit_shortlist_gap_"): print(f"   {f}: --quick uses fewer draws (200 x 5), not compared"); continue
    n += 1
    if f.endswith(".json"):
        da, db = dict(nums(json.load(open(a)))), dict(nums(json.load(open(b))))
        for d in (da, db): d.pop(".meta.made", None)  # run timestamp, not a result
        diff = [k for k in da if k not in db or (isinstance(da[k], float) and (not isinstance(db[k], float) or abs(da[k] - db[k]) > 5e-4)) or (not isinstance(da[k], float) and da[k] != db[k])]
        if diff or set(db) - set(da): bad += 1; print(f"   DIFFERS {f}: {len(diff)} values differ, e.g. {diff[:3]}")
    elif not filecmp.cmp(a, b, shallow=False): bad += 1; print(f"   DIFFERS {f}: text differs from the stored copy")
print(f"   {n - bad} of {n} post-hoc outputs reproduce")
sys.exit(1 if bad else 0)
PY
[ "${PIPESTATUS[0]}" -eq 0 ] || fail "step 4: a post-hoc output differs from its stored copy (see DIFFERS lines)"
say "done; outputs in $PH and $R"
if [ ${#FAILS[@]} -gt 0 ]; then
  say "FAILED: ${#FAILS[@]} check(s) or command(s) did not pass:"
  for f in "${FAILS[@]}"; do say "   $f"; done
  exit 1
fi
say "all checks in steps 1 to 4 passed and every command ran"
