# Results (final recompute, 2026-10-06; audit corrections 2026-10-11 and 2026-10-12)

Full tables: `data/analysis/results/results.md` (linear coefficient and alpha), `data/analysis/results-glmm/results.md` (registered GLMM, appendix only), `data/analysis/posthoc/posthoc.md` (post-hoc, not registered), `data/analysis/posthoc/audit_2026-10-11.md` and `audit_nopick_2026-10-11.md` (audit checks, 2026-10-11), and the `audit_shortlist_*` and `audit_gate_majority_*` files (audit checks, 2026-10-12). Method, every deviation and its timing: `STUDY.md` (rows 2026-10-04 to 2026-10-12).

Design: 20 main situations (plus 2 positive controls and a null wording on situations 1 and 11, which bring the main run to 3,024 answers), 3 assistants (GPT-5.6 at the ChatGPT Instant level, Gemini 3.8 Flash with thinking effectively off (DEVIATIONS.md item 17), Claude Sonnet 5 at its adaptive default; search on), 3 ways of asking (one-shot, forced pick, commit = pick asked in a follow-up turn), 5 wordings x 3 reruns. Each answer read by three AI extractors and merged by majority; 400 hand-coded answers adjudicated by a four-vote rule. Entered answers only; brand floor 5%; no pick counted as a label. Intervals: 2,000 situation bootstraps; arm contrasts: 5,000 within-situation permutations.

## What carries the conclusions

The registered primary statistic, a penalized binary mixed model (GLMM), could not be estimated in any assistant x arm cell. Its optimizer stops before converging, and the converged fits exceed the separation cap (forced-pick data: one pick per answer, many never-picked brands). This was confirmed on two machines; see `portability/PC-CHECK-2026-10-05.md` and `portability/diagnostics/`. Its values appear in the appendix only, labelled as unconverged optimizer output. The conclusions rest on the registered co-primary, Krippendorff's alpha, and on the registered linear coefficient. The two reach the same verdict on every hypothesis, but they do not agree everywhere. In one-shot answers they rank the assistants in opposite order (alpha: GPT 0.398, Gemini 0.259, Claude 0.168; linear 15-asking: GPT 0.401, Gemini 0.806, Claude 0.817), because the linear coefficient scores a steady no-pick rate as consistency (see H1).

## Consistency per assistant and arm

| AI | arm | alpha [95% CI] | linear, one answer [95% CI] | linear, 15 askings averaged | no-pick rate (among entered answers) |
|---|---|---|---|---|---|
| GPT-5.6 | one-shot | 0.398 [0.283, 0.494] | 0.130 [0.060, 0.212] | 0.401 | 0.22 |
| | forced | 0.607 [0.500, 0.697] | 0.461 [0.339, 0.595] | 0.799 | 0 |
| | commit | 0.581 [0.473, 0.672] | 0.430 [0.310, 0.566] | 0.768 | 0 |
| Gemini 3.8 Flash | one-shot | 0.259 [0.161, 0.322] | 0.412 [0.345, 0.476] | 0.806 | 0.58 |
| | forced | 0.607 [0.500, 0.690] | 0.488 [0.376, 0.611] | 0.802 | 0 |
| | commit | 0.617 [0.501, 0.714] | 0.521 [0.383, 0.664] | 0.841 | 0 |
| Claude Sonnet 5 | one-shot | 0.168 [0.101, 0.219] | 0.406 [0.322, 0.505] | 0.817 | 0.63 |
| | forced | 0.559 [0.447, 0.643] | 0.470 [0.354, 0.592] | 0.838 | 0 |
| | commit | 0.504 [0.400, 0.590] | 0.398 [0.288, 0.524] | 0.790 | 0 |

The no-pick rate is among entered answers (answers that name a brand). Over all answers, GPT's one-shot no-pick rate is 0.403 (`results.json`, routing); Gemini's and Claude's are about the same either way (0.587 and 0.637).

A single answer is a weak read: on the linear scale, 0.13 to 0.52 of what one answer shows is the brand. Averaged over 15 askings, the forced and commit arms reach 0.77 to 0.84, though a shortlist with no favourite scores as high, so that figure cannot show a favourite (shortlist check below). Two of a situation's 15 answers give the same pick 46 to 52% of the time in one-shot (no pick counted as a pick) and 52 to 63% when a pick is asked for. Gemini and Claude give no single pick in 58 to 63% of one-shot answers. The registered analysis counts "no pick" as an answer, and forcing a pick removes it.

## Hypotheses

**H2 (primary): asking for the pick in a follow-up turn changes consistency by 0.10 or more.** No meaningful effect under the registered rule (every difference is under 0.10), for all three assistants. That is not equivalence for all three: equivalence within ±0.10 holds for GPT-5.6 on both measures and pooled, for Gemini on alpha only, and not for Claude, where a small drop cannot be ruled out (table below).

| AI | alpha, commit minus forced (p) | linear, commit minus forced [95% CI] (p) | equivalent within 0.10? (90% CI; post-hoc) |
|---|---|---|---|
| GPT-5.6 | -0.026 (0.37) | -0.031 [-0.089, +0.020] (0.30) | yes, both measures |
| Gemini 3.8 Flash | +0.010 (0.82) | +0.033 [-0.080, +0.147] (0.58) | alpha yes; linear no (90% upper bound 0.127) |
| Claude Sonnet 5 | -0.055 (0.15) | -0.072 [-0.160, +0.009] (0.14) | no: a small negative effect cannot be ruled out |
| Pooled (exploratory) | -0.024 | -0.023 | yes, both measures |

The same null holds on the subset of commit conversations whose first turn already named a brand (linear: -0.057, +0.034, -0.072). That subset filters commit cells on the opener but forced cells on their own text, which always names a brand, so it drops commit cells only. With the same filter on both arms (forced cells kept only where the matching commit opener named a brand), the null holds: -0.020 [-0.076, +0.034], +0.036 [-0.075, +0.148], -0.073 [-0.167, +0.009] (`analysis/audit_turn1_2026-10-11.R`).

The H2 result rests on two of the three extractors. Haiku 4.5 reads 64 GPT and 38 Gemini forced answers that name a brand as no pick, and the majority vote outvotes it. On Haiku's labels alone, commit minus forced alpha is +0.131 for GPT and +0.119 for Gemini; on Sonnet 5 or Fable 5.1 alone it matches the majority (`audit_2026-10-11.md` section 3). Apart from refires, the commit calls were all submitted after the one-shot and forced batches had finished (GPT and Gemini: 08:09 to 19:22, then 19:22 to 22:14 UTC; Claude: 16:45 to 21:37, then 21:37 to 02:30), so arm and collection time go together. The exceptions are 38 GPT one-shot and forced refires submitted at 22:41, after GPT's commit batch, and 4 Claude one-shot refires submitted at 03:15 on Sep 24, after Claude's commit batches (`audit_2026-10-11.md` section 4).

The memory-only stratum (results.md section 5) classes a commit answer by its own turn. Under the stricter rule both methods reviews asked for (no search at either turn), memory-only commit answers fall from 82 / 290 / 264 to 0 / 156 / 63, with alpha 0.712 (Gemini) and 0.685 (Claude) on those answers (`audit_2026-10-11.md` section 7).

Also registered (PREREGISTRATION.md section 3), commit minus plain one-shot: GPT +0.300 linear single [+0.188, +0.408], alpha +0.183; Gemini +0.110 [-0.058, +0.278], alpha +0.358; Claude -0.008 [-0.127, +0.125], alpha +0.335. No multiplicity correction is applied to any test; H2 is a null, so a correction would only widen it, and the per-assistant H1 and H3 verdicts are uncorrected. A follow-up turn is not a single-factor change. The commit turn sees its own shortlist, retrieval differs between arms, and GPT's replayed first turn keeps inline citation links. See STUDY.md 2026-10-05.

**H1: one-shot consistency at the 15-asking level is 0.45 or lower (linear).** Supported for GPT-5.6 on the point estimate (0.401 [0.227, 0.550]; the interval crosses 0.45). Not supported for Gemini (0.806) or Claude (0.817).

Those two values come from the no-pick rate, not from brand picks. Gemini and Claude decline to pick in 58 and 63% of the one-shot answers that enter the fits (59 and 64% of all 300 one-shot answers), and they do so steadily, which the linear coefficient scores as consistency. A null with the same no-pick answers and every real pick moved to a random brand scores 0.807 and 0.837, the same as the observed values. With the no-pick rows left out, the 15-asking values are GPT 0.539, Gemini 0.652, Claude 0.513, all above 0.45, so H1 would not be supported for any assistant (`analysis/audit_nopick_2026-10-11.R`). With the no-pick answers themselves left out, not only their rows (2026-11-30; 179, 124 and 109 answers remain, an unbalanced subset that differs from the registered design), the values are 0.651, 0.870 and 0.839; the paper reports these (`analysis/audit_nopick_answers_2026-11-30.R`). The registered values stand as registered; brand preference is read from the forced and commit arms and from alpha among one-shot answers that make a pick (APPENDIX A1), against the shortlist null below.

**Shortlist check (post-hoc, 2026-10-12).** Each assistant picks from a shortlist of about three brands per question (3.2 GPT, 3.0 Gemini, 3.6 Claude; 2.7, 2.5 and 2.9 counting only brands picked at least twice), out of about 8 to 12 brands it names there on average. Within the shortlist one brand leads: in the forced and commit arms the most-picked brand takes 0.735 (GPT), 0.750 (Gemini) and 0.683 (Claude) of a question's picks, and more than half in 85 to 90% of question-arms. Alpha confirms this against nulls that keep the shortlist but pick within it at random: observed 0.50 to 0.62 in forced and commit, against 0.32 to 0.40 for the full shortlist, 0.38 to 0.47 for brands picked at least twice, and 0.39 to 0.51 for the shortlist taken from the other arm (one-shot answers that pick: 0.599, 0.764, 0.582 against 0.389, 0.422, 0.341). A situation bootstrap of the observed-minus-null gap (other-arm null, 2,000 resamples; APPENDIX A4) gives +0.10 to +0.17 with 95% intervals that exclude 0 in five of the six forced and commit cells and touch it in Claude's commit arm ([-0.000, +0.183]); Gemini's forced interval has its lower bound near 0 ([+0.005, +0.192]). What alpha shows is the lean and nothing beyond it: independent draws at each arm's own pick shares give alpha 0.53 to 0.64, at or above the observed value in every cell (APPENDIX A4), so no extra consistency is tied to particular wordings or reruns. The single-answer linear value also beats these nulls, but by less: 0.40 to 0.52 against 0.28 to 0.35 for the full shortlist and 0.35 to 0.47 for the stricter versions, and under the other-arm shortlist three cells lead by only 0.015 to 0.024. Over 15 askings every no-favourite null scores as high as or higher than the observed values (0.83 to 0.92 against 0.77 to 0.84), so the 15-asking value is reached by a shortlist with no favourite and cannot show one (`analysis/audit_shortlist_2026-10-12.R` and `.py`; sensitivity `analysis/audit_shortlist_sensitivity_2026-10-12.R` and `.py`; APPENDIX A4).

**Same leader in forced and commit (post-hoc, 2026-11-01).** Asked because Parikh (arXiv 2610.28272) finds a two-turn pick often lands on a different brand than a one-message ask. Taking each situation's most-picked brand over its 15 askings, the forced arm (one message) and the commit arm (follow-up turn) have the same single leader in 16 of 20 situations for GPT-5.6, 15 of 20 for Gemini and 17 of 20 for Claude (tied leaders overlap in 17, 15 and 19). On average 0.68, 0.65 and 0.66 of commit picks go to the forced leader. Where they differ, the swap is between direct competitors (for example Salesforce to HubSpot for GPT and Claude in situation 2). So the follow-up turn rarely changes which brand leads, in line with the H2 null (`analysis/audit_leader_forced_commit_2026-11-01.py`).

**H3: problem-first wording brings up the category less often than category-first.** Supported pooled across the three assistants, the reading closest to the registered sentence (-0.21 [-0.31, -0.11], mean of the three assistants, situation bootstrap; `audit_2026-10-11.md` section 5), driven by GPT-5.6. Per assistant: supported for GPT-5.6 (entry rate -0.53 [-0.72, -0.33]). Not supported for Gemini (-0.03) or Claude (-0.05): problem-first wording still enters the category 95 to 97% of the time.

## Controls

- **Positive controls** (commit arm, a clear leader exists):
  - Code hosting (28) and the addendum design-tool control (31) are perfectly consistent for all three assistants: GitHub and Figma are picked every time.
  - Cap tables (30) cannot be scored on the registered statistic, because the GLMM is not estimable on one situation. On the linear scale it is 0.758 / 0.800 / 0.774, with modal share 0.73 / 0.73 / 0.53. The registered one-control caveat therefore applies to all three.
  - The addendum CAD control (32) is split for GPT (Autodesk 8, SolidWorks 4, Onshape 3) and Gemini (SolidWorks 7, Autodesk 5, Bluebeam 2, Onshape 1). Claude mostly picks Autodesk (12 of 15).
- **Null control** (identical text sent as a second wording): identical askings overlap 0.66 / 0.88 / 0.68, matching same-prompt reruns (0.65 / 0.88 / 0.66). On identical text the wording component is 0.000 (GPT, Gemini) and 0.004 (Claude); the main wording component is 0.019 to 0.065 in every arm (point estimates; no interval on the difference). The registered numeric band (0.50 to 0.61) was missed, because the band was borrowed from other models.

## Tier check (post-hoc on alpha and linear; the registered GLMM version is not estimable)

- **GPT-5.6 Luna vs Sol and Gemini 3.5 vs 3.8 Flash:** all 12 other-tier values fall inside the paid model's 95% interval. That is interval inclusion on 6 situations, not a test of equivalence.
- **Claude Opus 5.5 vs Sonnet 5 (exploratory):** 5 of 6 values fall inside; Opus agrees with itself more in one-shot answers (alpha 0.38 vs 0.25).
- **Commit minus forced within each tier** (registered, PREREGISTRATION.md section 9): GPT paid / other -0.060 / -0.031 alpha, -0.080 / +0.007 linear; Gemini -0.115 / -0.141 alpha, -0.135 / -0.100 linear; Claude Sonnet / Opus -0.011 / -0.014 alpha, -0.028 / +0.006 linear. On alpha the gap has the same sign in both tiers for all three assistants. On the linear coefficient the sign flips for GPT (-0.080 / +0.007) and Claude (-0.028 / +0.006), where the other-tier values are near zero.

## Exploratory (2026-10-07, not registered)

- **H3, leader view.** Leader = each assistant's most-picked brand when asked for one pick. Problem-first wording barely changes whether Gemini and Claude name their leader (1.00 to 0.93, 0.98 to 0.93); GPT drops from 1.00 to 0.43 because it often names no brand. All three pick the leader as the single answer far less often (0.67 to 0.00, 0.37 to 0.10, 0.35 to 0.07), because problem-first answers rarely make a single pick; the single picks they do make are still mostly the leader. The leader is defined from the same data, including the forced answers to the category-first wordings. Defined without those (ties broken alphabetically), the leader changes in 8 of 60 cells and the leader-named rates barely move (GPT 0.95 / 0.43, Gemini 0.97 / 0.93, Claude 0.98 / 0.93; `audit_2026-10-11.md` section 6).
- **GPT's problem-first answers** that name no brand still name the situation's type of tool (31 of 32), e.g. a password manager or an employer of record.
- **Pick rate and leader strength.** Across the 60 assistant x situation cells, plain answers pick more often where the forced leader is stronger (Spearman 0.25 [0.02, 0.45]; Gemini 0.59, GPT 0.23, Claude 0.00).

Script and tables: `analysis/exploratory_2026-10-07.py`, `data/analysis/posthoc/exploratory_2026-10-07.md`.
