#!/bin/sh
# Stop the main-20 rerun right after the Anthropic GLMM finishes (before the linear model starts). Resume later with:
#   sh analysis/run_full_main20.sh   (finished AIs are skipped), then: Rscript analysis/tier_check.R
cd "$(dirname "$0")/.." || exit 1
until grep -q "done glmm anthropic" data/logs/full-main20.log; do
  pgrep -f "[r]un_full_main20.sh" >/dev/null || { echo "chain ended before anthropic finished"; exit 1; }
  sleep 5
done
pkill -f "[r]un_full_main20.sh"; sleep 1
for p in $(pgrep -f "[f]ile=analysis/run_analysis.R"); do kill $p; done
pkill -f "caffeinate -i sh analysis/run_full_main20.sh"
echo "[full] $(date '+%F %T') PAUSED after glmm anthropic (stop requested); linear and tier check pending" >> data/logs/full-main20.log
