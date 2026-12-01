#!/bin/sh
# Registered primary analysis on the penalized GLMM (2026-10-01): per AI, smoke test then unblinded; checkpointed
# (rerun this script after any interruption and each AI resumes where it stopped); then merge.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
for ai in openai gemini anthropic; do
  if [ -f "data/analysis/results-glmm/$ai/results.json" ] && [ ! -f "data/analysis/results-glmm/$ai/checkpoint.rds" ]; then echo "[glmm] $ai already done"; continue; fi
  echo "[glmm] $(date '+%F %T') smoke $ai"
  Rscript analysis/run_analysis.R --smoke --engine glmm --ai "$ai" > "data/logs/smoke-glmm-$ai.log" 2>&1 && grep -q "^wrote" "data/logs/smoke-glmm-$ai.log" || { echo "[glmm] smoke $ai FAILED"; exit 1; }
  echo "[glmm] $(date '+%F %T') unblind $ai"
  Rscript analysis/run_analysis.R --unblind --engine glmm --ai "$ai" >> "data/logs/analysis-glmm-$ai.log" 2>&1 || { echo "[glmm] unblind $ai FAILED"; exit 1; }
  echo "[glmm] $(date '+%F %T') done $ai"
done
Rscript analysis/run_analysis.R --merge --engine glmm > data/logs/merge-glmm.log 2>&1 && echo "[glmm] $(date '+%F %T') ALL DONE" || echo "[glmm] merge FAILED"
