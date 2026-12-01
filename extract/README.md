# Extract

Turns raw answers (`data/answers.jsonl`) into per-brand `mentioned` / `picked`
rows, checks two extractors against a hand-coded sample, and builds the union
brand list. Design: STUDY.md §4.7. No brand list is fixed in advance.

## Pieces
- `extract.py` — runs an extractor and normalizes its output.
  - `gemini` — Extractor A, Gemini Flash via the gateway (parametric, no search, temp 0, JSON out).
  - `prompts` / `ingest` — Extractor B, a Claude Code subagent ($0 on Max): `prompts`
    writes per-answer tasks; the subagent writes `extract/subagent_out.jsonl`; `ingest` loads it.
  - `union` — merges every extractor in `data/extractions/`, applies `data/aliases.json`
    (company level, committed before unblinding), writes `data/brands_union.json`.
- `make_label.py` — samples answers (stratified by AI × wording, commit oversampled;
  all answers for the pilot) and writes a self-contained `extract/label.html`.
- `label.html` (generated) — hand-coding page: list brands named + the pick, keyboard
  nav, exports `human_labels.json`.
- `agreement.py` — Cohen's κ + Wilson CI on `mentioned` and `picked` for every rater
  pair. **Gate: κ ≥ 0.80 on both columns**; below it, fix the extractor prompt and re-code.

## Order
```
python3 extract/extract.py gemini
python3 extract/extract.py prompts        # then run a subagent over the tasks
python3 extract/extract.py ingest --extractor claude --file extract/subagent_out.jsonl
python3 extract/make_label.py             # open label.html, code the sample, export human_labels.json
python3 extract/agreement.py --human data/human_labels.json
python3 extract/extract.py union          # once agreement passes
```

κ/Wilson/canonicalization adapted from the author's earlier scorer-validation code (not public).
Feeds `analysis/pilot_report.py` (the twelve pilot questions).
