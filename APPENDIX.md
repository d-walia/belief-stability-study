# Appendix

## A1. Consistency with and without no-pick answers (registered sensitivity, PREREGISTRATION.md section 4)

The registration counts "no pick" as an answer, so an assistant that consistently declines to pick is consistent. It also asks for the coefficients without the no-pick rows, with the no-pick rate beside them. The registered primary (GLMM) is not estimable (DEVIATIONS.md item 1), so the table uses the linear coefficient (single answer) and Krippendorff's alpha. In the forced and commit arms every answer makes a pick, so alpha is unchanged there; the linear value moves slightly because the always-zero "no pick" row leaves the brand grid.

| AI | arm | no-pick rate (entered answers) | alpha, with | alpha, without | linear single answer, with | linear single answer, without |
|---|---|---|---|---|---|---|
| GPT-5.6 | one-shot | 0.22 | 0.398 | 0.599 | 0.130 | 0.196 |
| GPT-5.6 | forced | 0.00 | 0.607 | 0.607 | 0.461 | 0.452 |
| GPT-5.6 | commit | 0.00 | 0.581 | 0.581 | 0.430 | 0.420 |
| Gemini 3.8 Flash | one-shot | 0.58 | 0.259 | 0.764 | 0.412 | 0.246 |
| Gemini 3.8 Flash | forced | 0.00 | 0.607 | 0.607 | 0.488 | 0.484 |
| Gemini 3.8 Flash | commit | 0.00 | 0.617 | 0.617 | 0.521 | 0.517 |
| Claude Sonnet 5 | one-shot | 0.63 | 0.168 | 0.582 | 0.406 | 0.133 |
| Claude Sonnet 5 | forced | 0.00 | 0.559 | 0.559 | 0.470 | 0.466 |
| Claude Sonnet 5 | commit | 0.00 | 0.504 | 0.504 | 0.398 | 0.394 |

Source: `data/analysis/results/<ai>/results.json` (primary, sensitivity); no-pick rate from `data/analysis/cells.jsonl` with majority-vote labels.

## A2. H1 without the no-pick row, and a no-preference null (post-hoc, 2026-10-11)

H1 is registered on the one-shot linear coefficient at the 15-asking level, with no pick counted as an answer. A steady no-pick rate counts as consistency on that scale. To see how much of each value comes from it, every answer kept its no-pick status and every real pick was moved to a brand drawn uniformly at random from the situation's grid brands for that assistant (the answer's rows), which leaves no brand preference at all (20 replicates).

| AI | one-shot no-pick rate | registered | no-pick rows left out | no-preference null, mean [min, max] |
|---|---|---|---|---|
| GPT-5.6 | 0.22 | 0.401 | 0.539 | 0.035 [0.000, 0.181] |
| Gemini 3.8 Flash | 0.58 | 0.806 | 0.652 | 0.807 [0.795, 0.818] |
| Claude Sonnet 5 | 0.63 | 0.817 | 0.513 | 0.837 [0.825, 0.845] |

Gemini's and Claude's registered values are what the no-pick rate alone produces. Without the no-pick rows, all three are above the 0.45 line. Source: `analysis/audit_nopick_2026-10-11.R`, `data/analysis/posthoc/audit_nopick_2026-10-11.md`.

Leaving out the no-pick answers themselves, not only their rows (2026-11-30), gives 0.651 (GPT, 179 answers), 0.870 (Gemini, 124) and 0.839 (Claude, 109) at the 15-asking level; the single-answer values are 0.299, 0.607 and 0.458. This subset is unbalanced and differs from the registered design, so it is a diagnostic and not a new test of H1. The paper reports these values. Source: `analysis/audit_nopick_answers_2026-11-30.R`.

## A3. Audit checks (post-hoc, 2026-10-11)

`analysis/audit_2026-10-11.py` writes `data/analysis/posthoc/audit_2026-10-11.md`. It covers:
- the extraction gate per arm;
- hand vs reader disagreements by the assistant that wrote the answer;
- alpha per arm from each reader alone;
- batch submission times by arm;
- the pooled H3 interval, -0.206 [-0.311, -0.111];
- the leader view with the leader defined without the category-first forced answers;
- memory-only commit answers under the either-turn rule;
- commit minus forced within each tier.

The pre-unblinding versions of the analysis code are in `pre-unblinding/`.

## A4. Shortlist null (post-hoc, 2026-10-12, second and third audits)

Each assistant picks from a shortlist of about three brands per question (3.2 GPT, 3.0 Gemini, 3.6 Claude; 2.7, 2.5 and 2.9 counting only brands picked at least twice), out of about 8 to 12 brands it names there on average. Within the shortlist one brand leads: in the forced and commit arms the most-picked brand takes 0.735 (GPT), 0.750 (Gemini) and 0.683 (Claude) of a question's picks, and more than half in 85 to 90% of question-arms. Alpha confirms this against nulls that keep the shortlist but pick within it at random: observed 0.50 to 0.62 in forced and commit, against 0.32 to 0.40 for the full shortlist, 0.38 to 0.47 for brands picked at least twice, and 0.39 to 0.51 for the shortlist taken from the other arm (one-shot answers that pick: 0.599, 0.764, 0.582 against 0.389, 0.422, 0.341). The single-answer linear value also beats these nulls, but by less: 0.40 to 0.52 against 0.28 to 0.35 for the full shortlist and 0.35 to 0.47 for the stricter versions, and under the other-arm shortlist three cells lead by only 0.015 to 0.024. Over 15 askings every no-favourite null scores as high as or higher than the observed values (0.83 to 0.92 against 0.77 to 0.84), so the 15-asking value is reached by a shortlist with no favourite and cannot show one.

Linear Erho2, forced and commit, entered answers, 5 null replicates per cell (`analysis/audit_shortlist_2026-10-12.R`):

| AI | arm | observed single | null single | observed 15 askings | null 15 askings |
|---|---|---|---|---|---|
| openai | one_shot_forced | 0.461 | 0.313 | 0.799 | 0.858 |
| openai | commit | 0.430 | 0.317 | 0.768 | 0.865 |
| gemini | one_shot_forced | 0.488 | 0.349 | 0.802 | 0.881 |
| gemini | commit | 0.521 | 0.350 | 0.841 | 0.877 |
| anthropic | one_shot_forced | 0.470 | 0.281 | 0.838 | 0.838 |
| anthropic | commit | 0.398 | 0.283 | 0.790 | 0.848 |

Alpha, 20 null replicates (`analysis/audit_shortlist_2026-10-12.py`, output `data/analysis/posthoc/audit_shortlist_alpha_2026-10-12.json`):

| AI | shortlist size | one-shot picks only: observed / null | forced: observed / null | commit: observed / null |
|---|---|---|---|---|
| GPT | 3.15 | 0.599 / 0.389 | 0.607 / 0.387 | 0.581 / 0.391 |
| Gemini | 2.95 | 0.764 / 0.422 | 0.607 / 0.391 | 0.617 / 0.391 |
| Claude | 3.55 | 0.582 / 0.341 | 0.559 / 0.325 | 0.504 / 0.325 |

Sensitivity (third audit). Shortlist sizes, modal share and alpha against four nulls, 20 replicates each (`analysis/audit_shortlist_sensitivity_2026-10-12.py`, output `data/analysis/posthoc/audit_shortlist_sensitivity_alpha_2026-10-12.txt`); linear Erho2 against five nulls, 5 replicates each (`analysis/audit_shortlist_sensitivity_2026-10-12.R`, output `data/analysis/posthoc/audit_shortlist_sensitivity_2026-10-12.txt`). Nulls: full shortlist (uniform over every brand picked for the question in any arm, as above); picked at least twice (uniform over brands picked at least twice); other arm (uniform over the brands picked in the other forcing arm); frequency-weighted, pooled over arms and per arm. Where a null has no brand to draw from, the observed pick is kept.

Shortlist size 3.15 / 2.95 / 3.55 (GPT / Gemini / Claude), 2.70 / 2.50 / 2.85 counting only brands picked at least twice; brands named per question on the 5% floor 7.6 / 11.4 / 12.3. Most-picked brand's share of a question's picks in forced and commit: 0.735 / 0.750 / 0.683 (441, 450 and 410 of 600 picks), above half in 85 / 90 / 85% of question-arms.

Linear Erho2, single / 15 askings (null means):

| AI | arm | observed | full shortlist | picked at least twice | other arm | frequency, pooled | frequency, per arm |
|---|---|---|---|---|---|---|---|
| GPT | forced | 0.461 / 0.799 | 0.325 / 0.861 | 0.388 / 0.899 | 0.402 / 0.894 | 0.569 / 0.943 | 0.589 / 0.943 |
| GPT | commit | 0.430 / 0.768 | 0.330 / 0.872 | 0.394 / 0.888 | 0.415 / 0.902 | 0.534 / 0.937 | 0.595 / 0.948 |
| Gemini | forced | 0.488 / 0.802 | 0.337 / 0.858 | 0.432 / 0.916 | 0.469 / 0.922 | 0.589 / 0.949 | 0.634 / 0.961 |
| Gemini | commit | 0.521 / 0.841 | 0.350 / 0.874 | 0.433 / 0.907 | 0.443 / 0.912 | 0.571 / 0.951 | 0.621 / 0.956 |
| Claude | forced | 0.470 / 0.838 | 0.284 / 0.839 | 0.355 / 0.885 | 0.350 / 0.877 | 0.526 / 0.935 | 0.561 / 0.946 |
| Claude | commit | 0.398 / 0.790 | 0.279 / 0.831 | 0.345 / 0.879 | 0.374 / 0.892 | 0.515 / 0.931 | 0.524 / 0.930 |

Alpha (null means; range over 20 draws in the output file):

| AI | arm | observed | full shortlist | picked at least twice | other arm | frequency, per arm |
|---|---|---|---|---|---|---|
| GPT | forced | 0.607 | 0.389 | 0.449 | 0.474 | 0.631 |
| GPT | commit | 0.581 | 0.388 | 0.449 | 0.478 | 0.609 |
| Gemini | forced | 0.607 | 0.396 | 0.471 | 0.508 | 0.636 |
| Gemini | commit | 0.617 | 0.392 | 0.470 | 0.477 | 0.634 |
| Claude | forced | 0.559 | 0.324 | 0.387 | 0.387 | 0.585 |
| Claude | commit | 0.504 | 0.325 | 0.382 | 0.414 | 0.527 |

The frequency-weighted nulls keep each brand's share of the picks, so they keep a favourite and are not no-favourite nulls. They score above the observed values (single answer 0.52 to 0.63, 15 askings 0.93 to 0.96; alpha 0.53 to 0.64), which shows that picks vary by wording and rerun more than independent draws with the same shares would.

Interval on the gap (fourth audit, 2026-10-14; `analysis/audit_shortlist_gap_2026-10-14.py`, output `data/analysis/posthoc/audit_shortlist_gap_2026-10-14.json` and `.txt`). The comparisons above are conditional on these 20 situations. To say how far the lean generalizes, each of 2,000 situation resamples (with replacement) recomputes observed alpha and the mean of 20 draws of the other-arm null on the same resampled situations; the table gives the gap and its percentile 95% interval.

| AI | arm | observed | null mean | gap | 95% interval |
|---|---|---|---|---|---|
| GPT | forced | 0.607 | 0.472 | +0.135 | [+0.076, +0.199] |
| GPT | commit | 0.581 | 0.479 | +0.102 | [+0.028, +0.182] |
| Gemini | forced | 0.607 | 0.505 | +0.102 | [+0.005, +0.192] |
| Gemini | commit | 0.617 | 0.470 | +0.148 | [+0.060, +0.234] |
| Claude | forced | 0.559 | 0.385 | +0.173 | [+0.089, +0.267] |
| Claude | commit | 0.504 | 0.407 | +0.097 | [-0.000, +0.183] |

The gap is positive in every cell. Its interval excludes 0 in five cells and touches it in Claude's commit arm (lower bound -0.000 to three decimals). Gemini forced has its lower bound near 0 (+0.005). So the lean within the shortlist is not an artefact of these particular 20 situations, with those two cells the least certain.

## A5. One-shot re-read under the registered gate (post-hoc sensitivity, 2026-10-16)

Registration section 7 says a reader whose pick agreement with the hand labels falls below 0.80 gets corrected instructions and re-reads the hand-coded sample until it passes. In one-shot answers Sonnet 5 (0.783) and Haiku 4.5 (0.695) failed and the re-read was not run (DEVIATIONS item 24). It was run on 2026-10-16, after results were seen, so it is a sensitivity check; the registered labels and numbers stand.

What was changed. Four clarifying lines added to the pick rule (`extract/INSTRUCTION-clarified-2026-10-16.txt`): a crown limited to a segment or use case is not "best overall"; "go with X if A, Y if B" with no default is no pick; a closing recommendation that names two brands as equal options is no pick; "best overall: X, but Y if you need Z" is still a pick of X. They came from the blind re-read of the four-vote overrides (DEVIATIONS item 4). All three readers re-read all 1,008 one-shot answers with the same text and their registered settings, through the Message Batches API (`extract/reread_oneshot_2026-10-16.py`; $23.68 at list price, paid from an Anthropic promotional credit). Only one-shot labels change; forced and commit labels are the registered ones.

Gate (pick kappa against the hand labels, with the one confirmed one-shot entry slip corrected; `analysis/reread_gate_2026-10-16.py`):

| Reader | Registered | Re-read, gate pass (104 answers) | Re-read, full pass (same 104) |
|---|---|---|---|
| Sonnet 5 | 0.797 | 0.853 | 0.827 |
| Haiku 4.5 | 0.709 | 0.771 | 0.743 |
| Fable 5.1 | 0.852 | 0.853 | 0.838 |
| Majority of three | 0.810 | 0.842 | 0.785 |

Sonnet and Fable pass in both passes; Haiku stays below 0.80. The two passes used the same instructions on the same answers and differ by 0.01 to 0.06, because the readers are not fully repeatable on borderline one-shot answers. That run-to-run noise is about as large as the effect of the clarification, so the one-shot pick carries an uncertainty that no instruction text removes.

Results with the re-read one-shot labels (`data/reread-2026-10-16/results/results.json`; same code, B = 2,000):

| AI | one-shot no-pick share | alpha | linear, single answer | H1 linear, 15 askings (0.45 line) |
|---|---|---|---|---|
| GPT-5.6 | 0.403 to 0.400 | 0.398 to 0.411 [0.291, 0.508] | 0.130 to 0.150 | 0.401 to 0.440 |
| Gemini 3.8 Flash | 0.587 to 0.647 | 0.259 to 0.250 [0.156, 0.314] | 0.412 to 0.469 | 0.806 to 0.844 |
| Claude Sonnet 5 | 0.637 to 0.713 | 0.168 to 0.146 [0.083, 0.185] | 0.406 to 0.506 | 0.817 to 0.896 |

No H1 verdict changes: GPT stays under 0.45 on the point estimate (closer to the line, 0.440), Gemini and Claude stay above it. The stricter reading raises Gemini's and Claude's no-pick share by 6 and 8 points, and their H1 values rise with it, which is the pattern APPENDIX A2 explains (their one-shot consistency comes from a steady no-pick rate). One-shot alpha moves by about 0.02 or less. Only the `primary`, `h1` and `h3` sections of the re-read results.json were recomputed; its other sections are copies of the registered run and should not be cited as re-read values.

## A6. A fourth, non-Anthropic reader (post-hoc measurement check, 2026-10-19)

All three registered readers are Anthropic models and Sonnet 5 is also a subject (PAPER-CAVEATS item 9). Gemini 4 Argon, which is not a model under test, read all 3,024 main answers with the instruction text the registered readers used (`extract/INSTRUCTION.txt`, including the 09-23 clarifications, DEVIATIONS item 6), no search, thinking low, through Vertex AI ($19.52 at list price, paid by a Google Cloud trial credit; `extract/fourth_reader_2026-10-19.py`, output `data/fourth-reader-2026-10-19/`). Argon's labels do not enter any analysis. The output rows record the route (Vertex, 3,024 of 3,024) but not a model ID; the model is fixed in the script.

Argon agrees with the registered three-reader majority on 2,948 of 3,024 answers (97.5%). Pick kappa against the hand labels (one confirmed one-shot slip corrected):

| Arm | Sonnet 5 | Haiku 4.5 | Fable 5.1 | Gemini 4 Argon | Majority of three |
|---|---|---|---|---|---|
| One-shot (n 104) | 0.797 | 0.709 | 0.852 | 0.807 | 0.810 |
| Forced (n 106) | 0.970 | 0.838 | 0.970 | 0.970 | 0.970 |
| Commit (n 190) | 0.994 | 0.978 | 0.994 | 0.994 | 0.994 |

A reader from another company matches the Anthropic majority in the forced and commit arms, which carry H2 and the shortlist finding, so those labels do not depend on the readers being Anthropic models. In one-shot answers Argon also lands near 0.80: the one-shot weakness sits in the answers (the rule boundary in APPENDIX A5), not in the Anthropic readers. Gemini 4 Argon reading Gemini 3.8 Flash's answers is a same-family read.

## A7. Gemini with thinking on (exploratory, 2026-10-19)

The registered Gemini setting produced about 0 thinking tokens (DEVIATIONS item 17). Gemini 3.8 Flash re-answered the forced-pick arm (20 situations x 5 wordings x 3 reruns) at thinkingLevel low, the level the collected thinkingBudget 1024 maps to (DEVIATIONS item 17), and at high, the two levels interleaved in one session so drift over time affects both alike; google_search on, the registered message and answer budget (`runner/thinking_check_2026-10-19.py`; 600 live calls through Vertex AI, $5.74 including the search grounding fee, Google Cloud trial credit). Labels: majority of Sonnet 5, Haiku 4.5 and Gemini 4 Argon, registered instruction text (Fable was left out for cost; Argon matches the registered majority at 0.970 in this arm, A6). Both levels went through the same readers. Output `data/thinking-check-2026-10-19/results.json` (`analysis/thinking_check_2026-10-19.py`).

| | thinking low (collected setting) | thinking high | high minus low [95%; 90%] |
|---|---|---|---|
| Mean thinking tokens | 0 | 885 | |
| Answers that searched | 27% | 12% | |
| Alpha (15 askings, 20 situations) | 0.569 | 0.608 | +0.039 [-0.013, +0.095; -0.004, +0.085] |
| Modal-brand share | 0.720 | 0.737 | +0.017 [-0.023, +0.064] |
| No-pick share | 0.013 | 0.000 | -0.013 |

Turning thinking on did not change Gemini's forced-pick consistency by 0.10: the 90% interval lies inside +-0.10, and the point estimate is a small rise. The registered Gemini results therefore do not depend on thinking being off, within that bound. With thinking on, Gemini searched about half as often. The low-thinking alpha four weeks after the main run (0.569, different reader set) sits 0.04 below the registered 0.607, which is drift context only.
