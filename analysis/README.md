# Analysis

- `pilot_report.py` — answers PILOT.md's twelve pilot questions from
  `data/answers.jsonl` (Q1–Q3) plus one extractor's brand rows (Q4, Q5, Q7, Q7b, Q8),
  and writes `compare_alternatives.json` (Q8) so the compare arm can run in the main study.
  Q6 is `extract/agreement.py` (κ ≥ 0.80); Q9 is operational (budget cap halts + resumes).

  ```
  python3 analysis/pilot_report.py --extractor gemini --write-alternatives
  ```

The twelve questions: (1) completeness + search fields, (2) truncation, (3) real
per-call cost + main-run projection, (4) commit refusal rate, (5) new-pick rate,
(6) extractor↔human κ, (7) rerun Jaccard, (7b) category-routing by wording,
(8) fixed compare alternative per situation, (9) budget cap halts.

- `build_dataset.py` — turns `data/answers.jsonl`, both extractor files and the adjudicated
  hand-coded sample into `data/analysis/dataset.jsonl` (answer x extractor x brand, plus the
  `__no_pick__` pseudo-brand row) and `cells.jsonl` (answer x extractor nominal pick label).
  Applies the alias table, the per-AI x situation brand floor (5%, with 2% and 10% flags),
  the retrieval stratum (memory / mixed / web) and the day of collection. Prints coverage only.
  `--answers/--extract-dir/--out` point it at the tier-check folders.

  ```
  python3 analysis/build_dataset.py
  ```

- `make_tiers.py` — prominence tiers L1–L5 (+ OOC, U) for every brand in the union, following
  2605.27439 §3.1: G2 top listings (data/tiers/g2_top_listings.json, read 2026-09-29) and public
  Gartner standing for L1, an LLM draft checked by Dhruv for L2–L5. Writes data/tiers/tiers.json and
  the review sheet data/tiers/tiers_review.md. Name list only, no counts.

- `data/tiers/brand_registry.json` and `.csv` — one row per primary brand name with every spelling seen,
  the alias entries that map to it, its tier and situations. Nothing is discarded by aliasing: raw
  spellings stay in the extraction files as `brand_raw`, and a new variant only needs one alias line.

- `reliability.R` — the engine (R 4.6, lme4): REML linear mixed model with brand-within-situation
  as the object and wording, rerun, extractor as random facets; Eρ² and Φ for the single-answer
  (1×1) and design (4×3) units; GLMM (Laplace) latent-scale Eρ² as the robustness check;
  Krippendorff's α (nominal, own implementation, checked against the Python `krippendorff`
  package to 6 decimals); situation bootstrap and within-situation arm permutation, both over
  `parallel::mclapply`. `Rscript analysis/reliability.R --selftest` recovers known components
  from synthetic data.
- `run_analysis.R` — the registered tables (STUDY.md 4.8): primary per AI × arm, arm contrasts,
  sensitivity (no-pick dropped, floor 2%/10%, all answers, first_listed), no-pick and routing
  rates, retrieval strata, controls, one-shot overlap bridge. `--smoke` scrambles picks within
  each answer so the pipeline runs without any real number being readable; `--unblind` is the
  only way to run on the real labels and writes `data/analysis/results/`.

  ```
  Rscript analysis/run_analysis.R --smoke --B 14 --P 14      # about 2 minutes
  Rscript analysis/run_analysis.R --unblind                  # B=2000, P=5000, about 4 hours on 7 cores
  ```

**Checkpointing.** `run_analysis.R --unblind` saves `checkpoint.rds` under its output folder after every step and resumes from it when the same command is rerun (`--fresh` to ignore); the file is removed when the run completes. `run_chain.sh` runs the remaining AIs in sequence (smoke test, then unblinded) and can simply be relaunched after a reboot; each AI resumes where it stopped.

**Recompute and merge.** `results.md` is rendered from `results.json`, so `run_analysis.R --unblind --ai <ai> --only 1g,6` recomputes just the listed steps (s1 LMM+bootstrap, s1g GLMM check, s2 contrasts, s3..s9 sections) into the existing file, and `run_analysis.R --merge` combines `results/<ai>/results.json` into `results/results.json` + `results.md`.
