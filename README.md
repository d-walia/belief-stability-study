# Belief Stability Study

Do AI assistants have stable brand preferences? A preregistered study of whether GPT-5.6, Gemini 3.8 Flash and Claude Sonnet 5 pick the same business software when the same buying question is reworded and asked again.

- Paper: https://doi.org/10.5281/zenodo.24698329
- Preregistration: OSF, https://osf.io/sn23j/ (registered 2026-09-23; public since 2026-10-26)
- Data and archived code: Zenodo, 10.5281/zenodo.24698329

## What this is

When you ask an AI assistant which software to buy, the answer changes with how you word the question. This study asks two things. Underneath that wording noise, does the assistant have a steady pick for each buying situation? And does asking for the pick in a follow-up turn, instead of in the first question, make that pick more consistent?

The three assistants answered 20 business software situations, each in 5 wordings and 3 reruns, with web search on (3,024 answers, collected 2026-09-23 to 24). Each situation was asked three ways: a plain question (one-shot), a question that asks for one pick (forced), and a plain question followed by a turn that asks for the pick (commit). Three AI readers decided the pick in every answer, merged by majority; 400 hand-coded answers check the readers, and in those 400 the hand label joins as a fourth vote.

## Results in brief

Full numbers, intervals and caveats are in `RESULTS.md`, `APPENDIX.md` and `PAPER-CAVEATS.md`.

- **H2 (primary).** Asking for the pick in a follow-up turn did not change consistency by 0.10 or more for any assistant. Equivalence within ±0.10 holds for GPT-5.6, for Gemini on alpha only, and not for Claude, where a small drop cannot be ruled out.
- **H1.** One-shot consistency at 15 askings was 0.45 or lower for GPT-5.6 on the point estimate (0.401 [0.227, 0.550]; the interval crosses 0.45), and not for Gemini (0.806) or Claude (0.817), whose values come from a steady rate of declining to pick.
- **H3.** Problem-first wordings reached the software category less often than category-first wordings, pooled across assistants (-0.21 [-0.31, -0.11]), driven by GPT-5.6.
- The registered primary statistic, a penalized binary mixed model, could not be estimated in any cell; the conclusions rest on the registered co-primary (Krippendorff's alpha) and the registered linear coefficient. Every change from the plan is in `DEVIATIONS.md` with its date and whether it came before or after results were seen.

## What is in this repository

| File or folder | What it holds |
|---|---|
| `PREREGISTRATION.md` | The registered plan, unchanged (see "Checking the preregistration" below) |
| `DEVIATIONS.md` | Every change from the plan, numbered, with the reason, timing and effect |
| `RESULTS.md` | Registered and post-hoc results, with where each number comes from |
| `APPENDIX.md` | Sensitivity tables and audit checks (A1 to A7) |
| `PAPER-CAVEATS.md` | The caveats the paper makes and how the findings should be framed |
| `STUDY.md` | The dated running log of the design and every decision, the source of record that `DEVIATIONS.md` cites |
| `PILOT.md`, `ADDENDUM-CONTROLS.md` | The pilot report and the post-unblinding positive controls |
| `QUERIES.md`, `sources/`, `autocomplete_check_2026-09-02.json` | The situations and wordings, and the real-query sources they were written against |
| `runner/` | Collection: calls the three assistants with their native search tools (batch endpoints) |
| `extract/` | Reader instructions, extraction, agreement checks and the hand-label tooling |
| `analysis/` | Dataset build, reliability models (R, lme4/blme), post-hoc and audit scripts |
| `pre-unblinding/` | The analysis code as it stood before results were seen, with sources and hashes |
| `portability/` | Cross-machine fingerprint of the code and results, and the GLMM convergence diagnostics |
| `paper/` | LaTeX source of the paper and its bibliographies |
| `summary/` | One-pager builder and the web summary |
| `zenodo/` | The kit that builds the Zenodo deposit |
| `tests/` | Unit tests for the runner's batch and truncation handling |
| `rerun.sh` | One-command rerun of the analysis |
| `DATA-SHA256SUMS.txt` | SHA-256 of every data file (985 files) |

## Data

The data are not in this git repository (several files are over 100 MB). They are deposited on Zenodo as `data.zip` (10.5281/zenodo.24698329): the 3,024 answers with per-turn logs, the three AI readers' extractions, the 400 hand labels, the alias table, the response-level table (`data/release/responses.csv`, one row per answer x brand), all fitted outputs and the post-hoc checks.

To use them, unzip `data.zip` at the top of this repository so that `data/` sits next to `rerun.sh`, then check it:

```bash
shasum -a 256 -c DATA-SHA256SUMS.txt
```

## Rerun the analysis

```bash
./rerun.sh           # full rerun, about 6 hours
./rerun.sh --quick   # fewer resamples, about 70 minutes on 4 cores
```

It checks the data fingerprints, rebuilds the analysis tables and compares them byte for byte, refits all three assistants and compares the 51 stored point estimates (and, in a full run, the 36 bootstrap intervals), then reruns the post-hoc and audit scripts and compares their outputs with the stored copies. It runs locally and calls no API. The log goes to `data/rerun/rerun.log`, and the script exits nonzero if any check fails. It does not rerun the GLMM appendix tables.

You need R 4.x with lme4, blme and jsonlite, and Python 3 with the krippendorff package.

## Collecting new answers

`runner/run.py` calls the live provider APIs and costs money. Copy `.env.example` to `.env` and add your own keys; see `runner/README.md` for flags, the spend cap and resuming. Model behaviour changes over time, so new answers will not match the deposited ones.

## Checking the preregistration

`PREREGISTRATION.md` is the text frozen on OSF on 2026-09-23 (tag `v4.4-prereg`, commit 8b31dda, in the author's working repository). You can compare it with the OSF copy directly. Its fingerprints:

- git blob: `83c8d8339d52054a20e518b59da5d9fcf0e080dd` (check with `git hash-object PREREGISTRATION.md`)
- SHA-256: `351bd06c96b409c4da611893e19fec847583df045df1a953d32ffe3c288c301b`

## How this copy was made

This repository is a clean export of the author's working repository, one commit per release (first released 2026-11-30). It holds the study's code, materials, documents and paper source. It leaves out planning notes, internal review drafts and paper-preparation files, and its commit history is not included. In the files that are included, a few lines that named private files or folders, or one personal detail, were reworded; nothing about the method, data or results was changed. The working history, including the commits referred to in `DEVIATIONS.md` and `pre-unblinding/README.md`, is kept by the author.

## Conflict of interest

While this study ran, the author was building a product in this area. To guard against that interest, the study was preregistered and its results published whichever way they came out. The project has since been discontinued, though for reasons unrelated to this study. See the paper's disclosure and `DEVIATIONS.md` section 4.

## Licence

Code (`runner/`, `extract/`, `analysis/`, `summary/`, `zenodo/`, `tests/`, `rerun.sh` and the other scripts) under the MIT License. Queries, data, results and documents under CC BY 4.0. See `LICENSE`.

## Citation

Dhruv Walia (2026). Do AI assistants have stable brand preferences? Paper: https://doi.org/10.5281/zenodo.24698329. Data and code: 10.5281/zenodo.24698329.
