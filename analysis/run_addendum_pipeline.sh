#!/bin/sh
# After the addendum collection: three extractors (same instruction file), dataset build, control check.
cd "$(dirname "$0")/.." || exit 1
. ~/.zshrc 2>/dev/null
A=data/controls-addendum/answers.jsonl; X=data/controls-addendum/extractions; mkdir -p $X
while pgrep -f "[r]unner/run.py --situations 31,32" >/dev/null; do sleep 60; done
n=$(grep -c . $A); echo "[add] $(date '+%F %T') collection ended: $n rows (expected 270)"; tail -5 data/logs/addendum-collect.log
[ "$n" -ge 270 ] || { echo "[add] collection incomplete; resume with: python3 runner/run.py --situations 31,32 --wordings a,a2,b,c,d --batch --budget-usd 20 --resume --out $A"; exit 1; }
echo "[add] $(date '+%F %T') extract sonnet"; python3 extract/extract.py --answers $A --extract-dir $X sonnet > data/logs/addendum-extract-sonnet.log 2>&1 || { echo "[add] sonnet FAILED"; exit 1; }
echo "[add] $(date '+%F %T') extract haiku";  python3 extract/extract.py --answers $A --extract-dir $X haiku > data/logs/addendum-extract-haiku.log 2>&1 || { echo "[add] haiku FAILED"; exit 1; }
echo "[add] $(date '+%F %T') extract fable (batch)"
python3 extract/batch_extract.py --submit --answers $A --extract-dir $X --name fable > data/logs/addendum-extract-fable.log 2>&1 && cp data/logs/fable-batch.json data/logs/fable-batch-addendum.json && python3 extract/batch_extract.py --collect --answers $A --extract-dir $X --name fable >> data/logs/addendum-extract-fable.log 2>&1 || { echo "[add] fable FAILED"; exit 1; }
tail -1 data/logs/addendum-extract-fable.log
echo "[add] $(date '+%F %T') build + control check"
python3 analysis/build_dataset.py --answers $A --extract-dir $X --human '' --openers-dir '' --out data/analysis/controls-addendum > data/logs/addendum-build.log 2>&1 && grep -E "grid check|covered" data/logs/addendum-build.log
N_CORES=2 Rscript analysis/addendum_controls.R > data/logs/addendum-controls.log 2>&1 && echo "[add] $(date '+%F %T') ALL DONE" || echo "[add] control check FAILED"
