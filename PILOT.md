# Pilot scope (not yet run)

Purpose: prove the plumbing, measure the real per-call cost, and produce the first extractor-vs-human agreement number, before a single main-run call is spent. Everything here is small enough to redo.

## Cells

| Facet | Pilot value | Why |
|---|---|---|
| Situations | 1 (CRM for a 30-person SaaS startup), 11 (employer of record for international hiring), 17 (SOC 2 automation for a first Type 2 audit) | one leader-dominated category where answers will look stable no matter what, and two contested categories where the field is crowded and belief has room to vary. If the pilot only showed the easy case it would prove nothing about the hard one. |
| Wordings | (a) category-first and (b) problem-first | (a) is the reference form; (b) never names the category, so it is the wording most likely to yield answers with no brands, which is the code path the extractor and the routing rule must survive. Full wording variance is a main-run question |
| AIs | gpt-5.6-sol at Instant, gemini-3.8-flash, claude-sonnet-5 (paid-tier consumer defaults), each with native search | all three request shapes get exercised |
| Reruns | 2 | enough to see rerun variance exists; not enough to measure it |
| Arms | one-shot (turn 1), one-shot-forced, commit; plus doubt and compare on every cell | every code path runs once |

Calls: 3 situations × 2 wordings × 3 AIs × 2 reruns = 36 cell-reruns. Per cell-rerun: turn 1, forced, commit follow-up, doubt follow-up, compare follow-up = 5 calls. **144 calls on the first pass** (compare skips until `compare_alternatives.json` exists), **180 once compare is re-fired with `--resume`**. At the STUDY.md per-call estimates that is $6 to $10 at list price. Run live, not batched, so shapes and errors are visible immediately.

## What the pilot must answer, with pass marks

| # | Question | Pass |
|---|---|---|
| 1 | Do all three providers answer with search on, and does every answer carry `searched`, `search_calls`, `grounded_share`, `finish_reason`? | 180 of 180 rows complete; zero shape errors |
| 2 | Any truncation at a 2,000-token answer budget? | 0 truncated; if any, raise the budget before the main run |
| 3 | What does a call actually cost per provider, search results included? | recorded from usage; main-run projection recomputed and written into STUDY.md 4.6 |
| 4 | Does the commit turn produce a single pick? | refusal rate per AI recorded; if above 30% on any AI the commit wording is revised before the main run |
| 5 | How often is the commit pick absent from turn 1? | `new_pick` rate recorded |
| 6 | Do two extractors and a human agree? | all 180 answers hand-coded (about an hour); κ ≥ 0.80 on `mentioned` and `picked` for each pair, or the extractor prompt is fixed and re-run |
| 7 | Is there rerun variance at all? | Jaccard between the two reruns' turn-1 brand sets per cell; reported, no pass mark |
| 7b | Does problem-first wording (b) route to the category, and what do the extractor and the routing rule do with a no-brand answer? | routing rate for (b) vs (a) recorded per AI; every no-brand answer is coded as entered-category = no, with zero brand rows, and excluded from the reliability denominator as 4.8 specifies |
| 8 | Which brand is the fixed compare alternative per situation? | modal second brand across the 12 turn-1 answers per situation (both wordings, both reruns, three AIs); written into a `compare_alternatives.json` and committed |
| 9 | Does the spend cap stop the run? | run once with `--budget-usd 1` to confirm it halts and resumes cleanly |
| 10 | Are conversations stored as a unit and recoverable mid-run? | each conversation has a stable id; every turn written as it lands; kill the run after turn 1 and resume — the follow-up refires from the saved turn-1 answer, turn 1 is NOT re-paid |
| 11 | Are half-finished conversations dropped, not half-counted? | a conversation missing any turn is excluded as a unit from the reliability analysis and reported in an incompleteness rate; verify on a deliberately-killed cell |
| 12 | (batch mode) Does an expired/failed batch recover? | after a batch returns partial, resume refires only the missing cells; no full re-run, no double-charge |

## What has to exist before the pilot runs

Build order (all six now exist; kept as the map of the code):

1. **`runner/providers.py`** — the three callers with native search, `source_mix`, retry/backoff, spend accounting. Adapted from the author's earlier probe code (same author; not public): copied, not imported, with a header saying where it came from.
2. **`runner/run.py`** — takes QUERIES.md, the arm list, situations, AIs, reruns; asks turn 1 once per cell-rerun; branches the arms; writes one JSONL row per assistant answer (schema below); `--dry-run`, `--budget-usd`, `--resume`, `--rpm`, `--batch`. Resume unit is the CONVERSATION: rebuild 'which conversations are incomplete' from disk each run; refire only missing turns; never re-pay a completed turn 1.
3. **`extract/extract.py`** — reads answer rows, produces per-brand `mentioned`/`picked` rows from a named extractor (Claude Code subagent output file, or Gemini Flash via API); builds the union brand list; applies the alias table.
4. **`extract/agreement.py`** — κ per column per pair; adapt the kappa/Wilson code from the author's earlier scorer-validation code (not public).
5. **`extract/label.html`** — the hand-coding page, adapted from the auditor's: per answer, list every brand named, mark picked; keys only.
6. **`analysis/pilot_report.py`** — prints the twelve answers above from the rows.
7. **`analysis/completeness.py`** — drops half-finished conversations as a unit (checks 10-12); its exclude list is honored by extract, pilot_report, and make_label via `extract/common.py`.

Estimated effort: two sessions.

## Row schema (one row per assistant answer)

```
run_id, situation, wording_id, wording_text, paraphrase_of,
ai, model_requested, model_reported,
arm            one_shot | one_shot_forced | commit | doubt | compare
turn           1..3
rerun          1..N
messages       full history sent, plus this answer
response       visible text
finish_reason, truncated
searched, search_calls, grounded_share, source   memory | mixed | web
usage_in, usage_out, est_usd
compare_alternative (compare arm only)
ts
```

Extraction adds, per (row, brand): `mentioned`, `picked`, `extractor`, and after adjudication `final`.

## Sequence

1. Run `python3 runner/run.py --pilot --dry-run`, confirm 144 calls and the cost line.
2. `python3 runner/preflight.py`: one search-on call per provider through the study's own keys in `.env` (about 5 cents each; passed 2026-09-18, $0.14 total).
3. Start `python3 analysis/health_check.py --expect 180 --cap 20 --watch 300` in a second terminal (or let Claude run it on a timer): it reports at 20/40/60/80/100% and exits 1 on truncation > 5%, empty answers, model-id drift, or a failed batch. Then run the pilot with `--batch --budget-usd 20` (≈ $7.50 batched, ≈ $13 live). This is also the first live use of the OpenAI and Gemini batch paths; if either fails, rerun that provider live with `--batch-ais` naming the others.
4. Build 3–5; run both extractors; hand-code all 180.
5. `pilot_report.py`; write the twelve answers into STUDY.md; fix whatever failed; commit `compare_alternatives.json`.
6. Only then: preregister (OSF + git tag) and start the main run, batched.

## What the pilot does not decide

Whether the conversation unit works, or how big the wording effect is. Thirty-six cell-reruns cannot say either and the pilot report must not try. Its job is plumbing, cost, extraction agreement, the no-brand code path, and the compare alternatives.

## Pilot results (run 2026-09-18, batched, all three providers)

- **Plumbing:** 144/144 calls, every conversation complete, 0 truncated, 0 empty, $7.02. One Anthropic opener hit the cap in the first pass, was left missing by design, and `--resume` refired it and its two follow-ups for pennies. All nine batches (3 phases × 3 providers) succeeded on the first live use of the OpenAI and Gemini batch paths. Health check clean at every milestone.
- **Cost, batched per call:** Claude $0.090 (8.5 searches and ~40K input tokens per opener), GPT $0.045, Gemini $0.011. Main run (3,024 primary calls incl. controls) projects to $157 batched.
- **Search rates:** GPT 96%, Claude 79%, Gemini 67% → every assistant has a memory-only stratum.
- **Q4 refusal at the commit turn (Haiku extraction):** Claude 8%, Gemini 17%, **GPT 33%** — over the 30% line. Decided 2026-09-18: forced question is now "if you had to pick just one product or provider, which one? name exactly one." for both forced arms (pilot inputs carry forward; pilot outputs are never merged).
- **Q5 new pick at commit:** Claude 18%, Gemini 10%, GPT 0%.
- **Q7 rerun Jaccard on turn-1 brand sets:** 0.45 (Unusual's same-prompt band is 0.50–0.61).
- **Q7b routing:** problem-first wording (b) entered the category 100% on Claude and Gemini, 50% on GPT — higher than the "under half" prediction; wordings kept, prediction rewritten (STUDY 4.9).
- **Q8 compare alternatives:** s1 HubSpot→Pipedrive, s11 Deel→Remote, s17 Vanta→Drata (pilot only; the main run derives its own).
- **Q6 extraction agreement (final, 2026-09-22, all 144 hand-coded on the phone page under the final rules; both extractors rerun under the same rules):** pick kappa (per-answer nominal label) human vs Claude extractor 0.92 (135/144 same pick), human vs Haiku 0.89 (132/144), Claude vs Haiku 0.91; mention set-Jaccard 0.92 / 0.91 / 0.96. Gate (≥ 0.80 on both) PASSES on every pair. By arm, same pick with the Claude extractor: forced 36/36, commit 35/36, one-shot 34/36, doubt 31/36. Fifteen pick disagreements adjudicated by rule; the residual confusions are (1) 'industry standard' / 'consensus pick' / 'safe default' labels, which count as overall labels and hence picks unless a second brand also gets one, and (2) 'X or Y' with no default, which Haiku sometimes reads as X. Both go into the extractor prompts before the main run.
- **Forced-question wording check (2026-09-22, live, $0.38, 9 calls):** the new question ("if you had to pick just one product or provider, which one? name exactly one.") was sent as turn 2 after the saved problem-first openers for situations 17b (SOC 2 roadmap), 11b (hire in Portugal) and 1b (track leads), one per assistant. All 9 named exactly one product (Vanta ×3; Deel, Deel, Remote; HubSpot ×3), including the two cells where the old wording had produced a category or method instead. The hand-coding (144/144) and both extractor reruns use the final coding rules.

### Checks 9 to 12 (written up 2026-10-11)

These were not reported when the pilot ran. What exists for each:
- **Q9, spend cap.**
  - Not run live with `--budget-usd 1`.
  - It is covered by a unit test: `tests/test_batch.py::test_budget_refuses_phase`, where the runner refuses a phase whose estimated cost would pass the cap.
  - The test passes, rerun 2026-10-11 with `python3 -m unittest tests.test_batch` (6 tests OK).
  - The main run stayed under the cap, so the cap never triggered on real calls.
- **Q10, resume mid-conversation.**
  - Shown on real calls in the pilot. One Anthropic opener was missing after the first pass, and `--resume` refired that opener and its follow-ups without repeating any finished call.
  - The unit test `test_phases_failure_and_resume` covers a failed phase followed by a resume.
  - A deliberate kill after turn 1 was not run.
- **Q11, half-finished conversations dropped as a unit.**
  - `analysis/completeness.py` implements the rule.
  - The pilot (144 of 144) and the main run had no incomplete conversation: 1,008 complete and 0 incomplete in each arm, rerun 2026-10-11. So the exclusion path never had to run on real data, and a deliberately killed cell was not tested.
- **Q12, failed or expired batch recovers.**
  - Shown in the main run. 38 GPT requests that failed with server overload were refired alone, along with the 26 commit turns that depended on them.
  - The Claude batch that sat at 0 of 672 for 8 hours was cancelled and resubmitted in six chunks of 112.
  - The merged file has 0 duplicate rows (STUDY.md 2026-09-23).
  - Also covered by `test_resume_polls_pending_batch`.
