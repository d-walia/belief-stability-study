#!/bin/sh
# Resume after the pause: finish the main-20 chain (GLMM AIs already done are skipped; linear resumes from its
# checkpoint; then H1 refresh and both merges), then run the free-tier check.
cd "$(dirname "$0")/.." || exit 1
export N_CORES=4
sh analysis/run_full_main20.sh
echo "[full] $(date '+%F %T') tier check start" >> data/logs/full-main20.log
Rscript analysis/tier_check.R > data/logs/tier-check.log 2>&1 && echo "[tier] $(date '+%F %T') done" >> data/logs/full-main20.log || echo "[tier] FAILED" >> data/logs/full-main20.log
