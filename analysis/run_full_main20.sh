#!/bin/sh
# Full rerun on the main 20 situations (controls held out; STUDY.md 2026-10-02). Waits for the free-tier check,
# then per engine and AI: smoke test, unblinded run (checkpointed; rerun this script to resume). GLMM first (primary),
# then linear (comparison), then GLMM step 10 refreshed so H1 reads the new linear files, then both merges.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
while pgrep -f "[f]ile=analysis/tier_check.R" >/dev/null; do sleep 60; done
for engine in glmm lmm; do
  out="data/analysis/results$( [ "$engine" = glmm ] && echo -glmm )"
  for ai in openai gemini anthropic; do
    if [ -f "$out/$ai/results.json" ] && [ ! -f "$out/$ai/checkpoint.rds" ]; then echo "[full] $engine $ai already done"; continue; fi
    echo "[full] $(date '+%F %T') smoke $engine $ai"
    Rscript analysis/run_analysis.R --smoke --engine $engine --ai $ai > "data/logs/smoke-$engine-$ai.log" 2>&1 && grep -q "^wrote" "data/logs/smoke-$engine-$ai.log" || { echo "[full] smoke $engine $ai FAILED"; exit 1; }
    echo "[full] $(date '+%F %T') unblind $engine $ai"
    Rscript analysis/run_analysis.R --unblind --engine $engine --ai $ai >> "data/logs/analysis-$engine-$ai.log" 2>&1 || { echo "[full] unblind $engine $ai FAILED"; exit 1; }
    echo "[full] $(date '+%F %T') done $engine $ai"
  done
done
for ai in openai gemini anthropic; do Rscript analysis/run_analysis.R --unblind --engine glmm --ai $ai --only 10 > "data/logs/h1-refresh-$ai.log" 2>&1 || echo "[full] h1 refresh $ai FAILED"; done
Rscript analysis/run_analysis.R --merge --engine glmm > data/logs/merge-glmm.log 2>&1 && Rscript analysis/run_analysis.R --merge > data/logs/merge-lmm.log 2>&1 && echo "[full] $(date '+%F %T') ALL DONE" || echo "[full] merge FAILED"
