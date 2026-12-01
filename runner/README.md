# Runner

Asks each buying situation of each assistant (web search on), branches the three
arms from a single turn-1 answer, and writes one JSONL row per answer to
`data/answers.jsonl`. Design: `STUDY.md` §4.4–4.6. Row schema: `PILOT.md`.

## Files
- `providers.py` — GPT-5.6 Sol (Instant) / Gemini 3.8 Flash / Claude Sonnet 5 callers (paid-tier consumer defaults), each with
  its native web-search tool, via the Cloudflare AI Gateway. Per-call usage +
  global spend tracking, retry/backoff, RPM throttle, hard budget cap. (Adapted
  from the author's earlier probe code, which is not public; standalone.)
- `run.py` — QUERIES parser, cell planning, arm branching, JSONL writing, dry-run
  cost projection, `--resume`, `--budget-usd`, `--rpm`.

## Setup
```
cp .env.example .env    # then fill it; source the vars into your shell
```
Needs: `CF_AIG_TOKEN`, and per provider `*_API_KEY` + `*_BASE_URL`
(`ANTHROPIC_*`, `OPENAI_*`, `GEMINI_API_KEY` + `GOOGLE_GEMINI_BASE_URL`).

## Run
```
# see the plan and projected cost, spend nothing
python3 runner/run.py --pilot --dry-run

# the pilot: 3 situations x 2 wordings, all arms; 144 calls until compare_alternatives.json exists, 180 with --resume
python3 runner/run.py --pilot --budget-usd 15

# full primary run (2,862 calls incl. controls, ~$265 list / ~$149 all-batched), resumable
python3 runner/run.py --budget-usd 150 --resume

# every provider through its batch endpoint (half-price tokens), three phased batches per provider:
# turn 1 + one_shot_forced -> commit -> doubt/compare. openai/gemini still run live.
# data/batches.json logs batch ids; --batch --resume polls an unfinished batch.
python3 runner/run.py --batch --dry-run
python3 runner/run.py --batch --budget-usd 200 --resume
```

## Arms (billed once each; turn 1 is the shared opener)
`one_shot` · `one_shot_forced` · `commit` (primary) — `doubt` · `compare`
(secondary; only on situations 1, 4, 6, 10, 13, 16). `compare` needs
`compare_alternatives.json`, which is built from the pilot's turn-1 answers, so it
cannot run in the pilot itself.

## Notes
- Every call sends `cf-skip-cache`: a cached answer is not a measurement.
- `--budget-usd` stops the run cleanly when exceeded; rerun with `--resume`.
- `--resume` skips any (situation, wording, AI, rerun, arm) already in the output.
- Downstream (built): `extract/` (two extractors + κ agreement, hand-coding page)
  and `analysis/pilot_report.py` (the twelve pilot questions).
