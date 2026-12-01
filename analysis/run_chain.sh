#!/bin/sh
# Wait for the running chunk to finish, then run the remaining AIs one after another: smoke test first, then unblinded.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
while pgrep -f "[f]ile=analysis/run_analysis.R" >/dev/null; do sleep 60; done
for ai in gemini anthropic; do
  echo "[chain] $(date '+%F %T') smoke $ai"
  Rscript analysis/run_analysis.R --smoke --ai "$ai" > "data/logs/smoke-$ai.log" 2>&1 || { echo "[chain] smoke $ai FAILED"; exit 1; }
  grep -q "^wrote" "data/logs/smoke-$ai.log" || { echo "[chain] smoke $ai did not write results"; exit 1; }
  echo "[chain] $(date '+%F %T') unblind $ai"
  Rscript analysis/run_analysis.R --unblind --ai "$ai" > "data/logs/analysis-$ai.log" 2>&1 || { echo "[chain] unblind $ai FAILED"; exit 1; }
  echo "[chain] $(date '+%F %T') done $ai"
done
echo "[chain] $(date '+%F %T') ALL DONE"
