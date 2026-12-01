#!/bin/sh
# 2026-10-04: recompute alpha (registered 15-asking raters) and everything that depends on it, without refitting Erho2.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
for ai in openai gemini anthropic; do
  echo "[alpha] $(date '+%F %T') glmm $ai"; Rscript analysis/run_analysis.R --unblind --engine glmm --ai $ai --only "1a,2a,5,11" > data/logs/alpha-fix-glmm-$ai.log 2>&1 || { echo "[alpha] glmm $ai FAILED"; exit 1; }
  echo "[alpha] $(date '+%F %T') lmm $ai";  Rscript analysis/run_analysis.R --unblind --engine lmm --ai $ai --only "1a,2a,5" > data/logs/alpha-fix-lmm-$ai.log 2>&1 || { echo "[alpha] lmm $ai FAILED"; exit 1; }
done
Rscript analysis/run_analysis.R --merge --engine glmm > data/logs/merge-glmm.log 2>&1 && Rscript analysis/run_analysis.R --merge > data/logs/merge-lmm.log 2>&1 || { echo "[alpha] merge FAILED"; exit 1; }
Rscript analysis/tier_check_modelfree.R > data/logs/tier-check-modelfree.log 2>&1 && Rscript analysis/pure_paraphrase.R > data/logs/pure-paraphrase.log 2>&1 || { echo "[alpha] side scripts FAILED"; exit 1; }
echo "[alpha] $(date '+%F %T') ALL DONE"
