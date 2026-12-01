#!/bin/sh
# Audit follow-up (2026-09-30). Phase A now: recompute the gemini steps that use one_shot rows (the only rows the
# corrected build changed). Phase B after the Fable opener batch: rebuild (adds Fable turn-1 flags), recompute
# section 8 for all three AIs, merge.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
echo "[rc] $(date '+%F %T') phase A: gemini one_shot steps"
Rscript analysis/run_analysis.R --unblind --ai gemini --only "1 gemini one_shot,1g gemini one_shot,2 gemini commit one_shot,2 gemini one_shot_forced one_shot,3,4,5,9" > data/logs/recompute-gemini-audit.log 2>&1 || { echo "[rc] gemini FAILED"; exit 1; }
echo "[rc] $(date '+%F %T') phase A done; waiting for Fable opener batch"
while pgrep -f "[b]atch_extract.py --collect" >/dev/null; do sleep 60; done
grep -q "^fable:" data/logs/fable-openers-collect.log || { echo "[rc] collector did not finish cleanly"; exit 1; }
echo "[rc] $(date '+%F %T') phase B: rebuild with Fable turn-1 flags"
python3 analysis/build_dataset.py > data/logs/build-audit-b.log 2>&1 || { echo "[rc] build FAILED"; exit 1; }
grep -E "grid check" data/logs/build-audit-b.log
for ai in openai gemini anthropic; do
  echo "[rc] $(date '+%F %T') section 8 $ai"
  Rscript analysis/run_analysis.R --unblind --ai $ai --only 8 > data/logs/recompute-$ai-s8.log 2>&1 || { echo "[rc] $ai s8 FAILED"; exit 1; }
done
Rscript analysis/run_analysis.R --merge > data/logs/merge.log 2>&1 && echo "[rc] $(date '+%F %T') ALL DONE" || echo "[rc] merge FAILED"
