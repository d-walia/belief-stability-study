#!/bin/sh
# After run_chain.sh finishes: recompute the two steps that changed after openai's and gemini's full runs
# (s1g GLMM estimability flag, s6 per-situation positive control at both units) with the current script,
# then merge the three per-AI files. Every number is produced by the same step code; see STUDY.md.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=2
while pgrep -f "[r]un_chain.sh" >/dev/null; do sleep 60; done
for ai in openai gemini; do
  echo "[after] $(date '+%F %T') recompute 1g,6 for $ai"
  Rscript analysis/run_analysis.R --unblind --ai "$ai" --only 1g,6 > "data/logs/recompute-$ai.log" 2>&1 || { echo "[after] recompute $ai FAILED"; exit 1; }
done
echo "[after] $(date '+%F %T') merge"
Rscript analysis/run_analysis.R --merge > data/logs/merge.log 2>&1 && echo "[after] $(date '+%F %T') ALL DONE" || echo "[after] merge FAILED"
