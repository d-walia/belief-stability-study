#!/bin/zsh
# Full rerun after the 2026-10-04 audit (STUDY.md): both engines on the corrected answer-level model, then the H1
# refresh, merges and every side analysis. Resumable: rerunning this script continues from each step's checkpoint.
# Runs from a frozen copy of analysis/ so edits to the working tree cannot reach a run in progress.
set -u
cd "$(dirname "$0")/.."
export N_CORES=4
SNAP=data/logs/run-code-2026-10-04; LOG=data/logs/run-final-2026-10-04.log
OLD=data/logs/results-superseded-2026-10-04
if [ ! -d "$SNAP" ]; then
  mkdir -p "$OLD"; for f in results results-glmm tier-check exploratory; do [ -d data/analysis/$f ] && mv data/analysis/$f "$OLD/"; done
  for f in controls.json controls.md; do [ -f data/analysis/controls-addendum/$f ] && mv data/analysis/controls-addendum/$f "$OLD/addendum-$f"; done
  cp -R analysis "$SNAP"; echo "$(date '+%F %T') superseded results moved to $OLD; code frozen in $SNAP" >> "$LOG"
fi
run() { echo "$(date '+%F %T') START $*" >> "$LOG"; "$@" >> "$LOG" 2>&1; rc=$?; echo "$(date '+%F %T') END rc=$rc $*" >> "$LOG"; return $rc; }
done_ai() { [ -f "$1/$2/results.json" ] && [ ! -f "$1/$2/checkpoint.rds" ]; }
for eng in glmm lmm; do OUTD=data/analysis/results$([ $eng = glmm ] && echo -glmm)
  for ai in openai gemini anthropic; do
    done_ai $OUTD $ai && { echo "$(date '+%F %T') skip $eng $ai (complete)" >> "$LOG"; continue; }
    run Rscript $SNAP/run_analysis.R --unblind --engine $eng --ai $ai --out $OUTD || { echo "$(date '+%F %T') FAILED $eng $ai" >> "$LOG"; exit 1; }
  done; done
for ai in openai gemini anthropic; do run Rscript $SNAP/run_analysis.R --unblind --engine glmm --ai $ai --only 10 --out data/analysis/results-glmm || exit 1; done   # H1 from the new linear fits
run Rscript $SNAP/run_analysis.R --merge --out data/analysis/results-glmm || exit 1
run Rscript $SNAP/run_analysis.R --merge --out data/analysis/results || exit 1
for s in tier_check.R tier_check_modelfree.R pure_paraphrase.R addendum_controls.R; do run Rscript $SNAP/$s || echo "$(date '+%F %T') FAILED $s" >> "$LOG"; done
echo "$(date '+%F %T') ALL DONE" >> "$LOG"
