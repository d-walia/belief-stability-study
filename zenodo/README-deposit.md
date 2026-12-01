# Do AI assistants have stable brand preferences?

Dhruv Walia, 2026. Preregistered on OSF: https://osf.io/sn23j/ (registered 2026-09-23). Code: https://github.com/d-walia/belief-stability-study

## What this deposit holds
- `paper.pdf`: the paper.
- `preregistration.md`: the registered plan, the text of tag v4.4-prereg.
- `deviations.md`: every change from that plan, with its date and whether it came before or after results were seen.
- `summary-results.md` and `summary-results.csv`: the aggregate numbers reported in the paper (consistency per assistant and way of asking, H1 to H3, with intervals).
- `code.zip`: the repository at the published commit: collection runner, extraction, analysis, queries (`QUERIES.md`), all study documents, and `rerun.sh`, which rebuilds every reported number from the data for $0.
- `data.zip`: the `data/` folder: the 3,024 AI answers with per-turn logs, the three AI readers' extractions, the 400 hand labels, the alias table, the response-level table (`data/release/responses.csv`, one row per answer x brand), all fitted outputs, and the post-hoc checks (APPENDIX A1 to A7).
- `DATA-SHA256SUMS.txt`: a SHA-256 fingerprint of every file in `data.zip`. Check with `shasum -a 256 -c DATA-SHA256SUMS.txt` after unzipping both zips into one folder.

## Reproduce
Unzip `code.zip`, then `data.zip` into the same folder, and run `./rerun.sh` (R 4.x with lme4 and blme, Python 3). It checks the fingerprints, rebuilds the analysis tables, refits every model and compares the results with the stored ones. It makes no API calls.

## Licence
Code under MIT; queries, data and documents under CC BY 4.0 (see `LICENSE`), as registered.
