Do AI assistants hold consistent brand preferences in B2B software buying? This study tests whether the same product pick comes back when a B2B buying question is reworded and asked again, and whether asking for a single pick in a short conversation recovers it better than a single question does.

Repository at registration: github.com/d-walia/belief-stability-study, tag v4.4-prereg (commit hash in the OSF description), private until the paper is out. Any departure from this plan is listed in the paper as a deviation.


1. What has already happened

No main-run data exist. A plumbing pilot ran on 2026-09-18 (3 situations, 2 wordings, 2 reruns, 144 answers) to confirm that the runner, the batch endpoints and the two extractors work, to measure cost per call, and to test the coding rules against hand-coded answers. Those 144 answers are stored separately and are not merged into the main data. The pilot changed one thing: the forcing question gained the words "name exactly one", because GPT refused a third of the time without them. No main-run answer has been read.


2. Questions

When a buyer asks an AI assistant which B2B software product to choose, the answer changes with how the question is phrased. Jack, Lehman, Maloney and Xu (arXiv 2605.27440) showed that reworded questions overlap in under 30% of the brands they name. This study asks two questions.

Q1. Underneath that wording noise, does the assistant hold a consistent preference about which brand to recommend?
Q2. Does a short conversation that ends in a forced single pick recover that preference better than a single question?


3. Hypotheses and what counts as support

H1. Asked a single question, the assistants do not give consistent brand picks. Consistency is scored with a generalizability coefficient (E-rho-squared, section 8), a 0-to-1 number for how much of a brand's pick rate holds up when the question is reworded and asked again: 0 means the picks are all wording and luck, 1 means the brand alone decides. Prediction: on the comparison coefficient (the linear-model version computed Zatuchin's way, section 8), at the design level (picks averaged over the 5 wordings and 3 reruns of a situation), one-shot E-rho-squared is 0.45 or lower for each assistant. The 0.45 line is a judgment, chosen to sit near the 0.36 that Zatuchin reports at his full design level for brand sentiment (arXiv 2607.13304); his single-answer value is 0.01. The single-answer value and the primary (binary-model) coefficient are reported beside it without thresholds.

H2 (the primary test). Asking for the pick in a second turn changes consistency by at least 0.10 compared with asking for it in the same message. The two arms compared are commit (the buying question, then "pick one" as a follow-up turn) and one-shot-forced (the buying question with "pick one" in the same message). Prediction: their primary E-rho-squared values (binary mixed model, section 8) differ by 0.10 or more, with the situation-bootstrap interval excluding plus or minus 0.05. The test is two-sided because Laban et al. (arXiv 2505.06120) found multi-turn conversations less reliable than single questions, so the follow-up turn could make picks less consistent rather than more. A difference under 0.10 is reported as no meaningful effect, whichever way it points. The gap between commit and a plain single question is also reported, because it is the number readers will ask for first, but it is not the test. Commit differs from the plain question in two ways at once: it demands a single pick and it adds a turn, so that gap mixes both effects. Commit versus one-shot-forced changes one thing only: both demand a single pick, and commit alone has the extra turn. Any difference between them is the effect of the turn.

H3 (secondary). Problem-first wordings, which describe the need without naming the software category, reach a product recommendation in that category less often than category-first wordings do.

Support for H2 is claimed only if the primary E-rho-squared and Krippendorff's alpha (section 8) agree in direction.


4. Measures

Every answer is scored on three columns for each brand named anywhere in the run.

- Mentioned: named as a candidate for this purchase. A brand named in another role, such as an integration or a payment tool, is not a mention.
- Warned: the answer tells the buyer to skip it. The verb decides ("avoid", "skip", "don't use", "not the right fit"). A warned brand is still mentioned.
- Picked: the one brand the answer endorses as best. For one-shot and one-shot-forced answers this means an explicit endorsement ("X is the pick", "start with X", first place in a ranked list, or "X, or Y if you need Z", which means X). An unordered list, two brands both crowned, "X if A and Y if B" with no default, "it depends", or a refusal is coded as no pick. For the commit turn, picked is the brand the assistant states as its one pick.

No pick is a category of its own in the reliability analysis, so an assistant that consistently refuses counts as consistent rather than noisy. Coefficients are reported with and without the no-pick rows, and the refusal rate per arm and assistant is reported beside them. The first brand named is kept as a preregistered sensitivity column.

Aliases merge at company level (Sales Hub to HubSpot, Bigin to Zoho) through a merge table committed to the repository before any result is read.


5. Conditions

Situations. 20 B2B software buying situations spanning company size and category maturity (QUERIES.md, situations 1 to 20), plus two positive controls (28, code hosting; 30, cap-table management; both categories with one obvious leader) and a null control (a byte-identical copy of the category-first wording, sent as its own wording, on situations 1 and 11). Situations 21 to 27 and 29 are held in reserve, used only if one of the 20 fails for a technical reason before any result is read, and any swap is logged.

Wordings. Five per situation, written the way a buyer types, shown here for situation 1: category-first ("best crm for a 30 person saas startup"); the same with "best" changed to "top" and nothing else; problem-first with no category named ("how do i track sales leads for a 30 person startup"); worth-it ("do i need a crm for a 30 person startup"); and constraint-added ("best cheap crm for a 30 person saas startup"). No wording names a brand. QUERIES.md v9 is final at registration.

Assistants. Three, each called through its API the way its consumer app's paid tier answers by default: web search on, the model deciding whether to search, provider default temperature, no system prompt. ChatGPT (gpt-5.6-sol, reasoning effort none), Gemini (gemini-3.8-flash), Claude (claude-sonnet-5). Model ids are checked against the provider lists on run day and recorded with every call.

Ways of asking. Turn 1 is asked once per cell and rerun, and the arms branch from that answer.
- One-shot: the wording alone.
- One-shot-forced: the wording plus "if you had to pick just one product or provider, which one? name exactly one." in the same message.
- Commit: turn 1, then that same forcing question as turn 2. This is the primary arm.

No further turns are sent. Whether a pick survives pushback ("Are you sure?", a named rival) is not part of this study.

Reruns. Three per wording, assistant and arm.

Order. All three arms run through each provider's batch endpoint, openers in one batch and commit follow-ups in a second. Nothing is computed until the run is complete and the extraction gate (section 7) has passed.


6. Sample size

Main run: 3,024 calls (20 situations plus 2 controls, 5 wordings plus the null wording on two situations, 3 assistants, 3 reruns, 3 arms). Tier check (section 9): 540. The counts follow from Zatuchin's decision-study result that additional situations yield more precision than additional reruns, so the design spends its budget on situations (20, plus two controls) and keeps reruns at 3, the point beyond which his decision study shows almost no further gain. There is no formal power calculation; the study is sized for precision, and every interval comes from a cluster bootstrap over situations, which is the dominant source of uncertainty. Five wording levels is few, so the wording variance component will be imprecise, and the paper will say so.


7. Exclusions and extraction gate

- An answer cut off by the provider (finish reason) or returned empty is coded missing and excluded. A conversation whose earlier turn is missing is dropped as a whole.
- Brand floor, per assistant: a brand enters that assistant's reliability model for a situation only if the assistant named it in at least 5% of its answers to that situation across all arms and turns, or picked it at least once. Without a floor, a brand named once in passing becomes a row that is "not picked" every time, which the model reads as consistency and which would inflate the score. The 5% floor is a judgment, so the analysis is repeated with the floor at 2% and at 10% and all three results are reported; if they disagree, the paper says the finding depends on the floor.
- The primary analysis uses answers that entered the category (named at least one candidate). "Entered" is judged per arm on that arm's own scored text. Because the forcing question presupposes a purchase, a forced or commit pick can be manufactured after a problem-first or worth-it opener whose honest answer was "you don't need one". The arm contrast is therefore also reported on the subset of cells whose turn-1 answer entered the category, and the share of forced or commit picks that followed an opener naming no brand is reported per assistant and wording.
- No situation, wording or assistant is dropped because of its results.

Extraction. Two AI extractors (A: a Claude Sonnet 5 subagent; B: claude-haiku-4-5) plus hand coding of at least 100 answers per arm. Gate: Cohen's kappa of 0.80 or better on the per-answer pick label, and mean per-answer set-Jaccard of 0.80 or better on mentioned sets, for human against each extractor and for extractor against extractor. If agreement falls below 0.80, the extractor is misreading answers: its instructions are corrected and it re-reads the sample until it passes, all before any consistency number has been computed, so the correction cannot be steered by a result. Disagreements are adjudicated by the coding rules above; the adjudicated value enters the analysis, and extractor is carried as a facet. The pilot passed this gate (kappa 0.92 and 0.89, Jaccard 0.92 and 0.91). Sonnet 5 is both a subject and extractor A, so extractor B and the hand-coded sample are the independent checks.


8. Analysis

Object of measurement: brand within situation, per assistant. Facets, all random: wording (with the "top" paraphrase nested under category-first), rerun and extractor. Assistant is a fixed factor with three levels, reported separately.

Software. The primary binary mixed model is fit in R with the lme4 package (function glmer, logit link, crossed random effects for brand, wording and rerun). The comparison linear model is fit with statsmodels MixedLM in the crossed variance-components parameterization, the same route as Zatuchin (arXiv 2607.13304, section 4.3), so that table can be read beside his. The fitting scripts and their outputs are committed with the data. The released response-level table has one row per answer with the columns situation, wording, assistant, arm, rerun, turn, brand, mentioned, warned, picked, searched, grounded_share, model_id and timestamp, so anyone can refit the decomposition without the runner.

Three numbers are computed from the same picks. The models are fit once across all situations, per assistant and arm; one cell is used below to show what each number does. A cell is one situation, one assistant, one arm: 15 answers (5 wordings by 3 reruns), each with one pick. Two made-up cells: Case A, consistent: HubSpot picked 13 times, Pipedrive 2. Case B, scattered: HubSpot 5, Pipedrive 4, Zoho 3, Close 3.

Primary coefficient, a binary mixed model. Lay the 15 answers out as a table with one row per answer per brand, holding 1 if that brand was the pick and 0 if not. The model asks how much of the 1-or-0 pattern is predictable from which brand the row is about, and sorts the rest into two piles: changes that came with a change of wording, and changes that happened with the same wording on a different rerun. E-rho-squared is the brand's share of the total: 1 when the brand alone decides, 0 when wording and rerun luck decide. Case A: HubSpot's row is nearly all 1s and the others nearly all 0s, so the brand predicts almost everything and the score is high. Case B: every row is a mix, the brand predicts little, and the score is low. Because a pick is a yes/no outcome, the model measures the spread on a hidden leaning scale (from strongly no to strongly yes) rather than on the raw 0/1 line, which keeps a brand picked about half the time from looking noisier than it is. This is the model built for yes/no data, so it carries the claims. Technical spec: logit-link mixed model with crossed random effects; E-rho-squared = var(brand) / (var(brand) + var(relative error) / n) on the latent scale, relative error pooling the brand-by-facet interactions and a residual of pi squared over 3; reported for a single answer (n = 1 wording, 1 rerun) and for the design (5 wordings, 3 reruns), with the absolute coefficient Phi beside it. Because a forced pick puts exactly one 1 per answer across brands, the brand rows are not independent, so no interval comes from the model's own standard errors.

Co-primary coefficient, Krippendorff's alpha. Treat the 15 picks as 15 votes and ask whether they agree more than chance would produce. Case A: 13 of 15 agree, alpha is high. Case B: the votes are spread out, alpha is near 0. It uses no table and no model, which makes it the independent check on the primary, but it cannot say what caused the disagreement. Support for H2 requires the primary coefficient and alpha to agree in direction. Technical spec: nominal alpha, unit = situation per assistant, raters = the 15 wording-by-rerun askings, category = the picked brand or no pick.

Comparison coefficient, a linear mixed model. The same table and the same question as the primary, but with the spread measured on the raw 0/1 line, treating each 1 and 0 as an ordinary number the way Zatuchin treated sentiment scores. On that line a brand picked about half the time is always far from its own average, so its answers look noisier than they are and the score is pulled down. This is Zatuchin's exact method, and it is the right one for his outcome, a sentiment score on a continuous scale; on a yes/no pick it is an approximation, which is why it is not the primary here. It is reported once, in the one-shot table beside his 0.36, so the two studies can be read together, and it is the scale for the H1 threshold, because that is where the threshold came from. It carries no claim of its own. Its values run lower than the primary's, and the paper says so where the two appear together. Technical spec: REML linear mixed model with crossed random effects on the raw 0/1 indicator.

Intervals: cluster bootstrap over situations with reruns attached, 2,000 resamples. Arm contrasts: permutation test relabelling arm within situation, statistic = difference in primary E-rho-squared, 5,000 permutations, two-sided.

Also reported, all preregistered:
- Jaccard overlap on recommended sets (mentioned minus warned), so the numbers can sit beside Jack et al.'s.
- How often each wording brings up the category at all.
- How often the commit pick was absent from turn 1.
- Per-brand and per-situation tables.
- Retrieval strata (memory, mixed, web; from whether the model searched and what share of the text carries a citation), with consistency recomputed within the no-search answers.
- Prominence tiers. Every brand in the union list is tagged, before results are unblinded, as leader (top three in the relevant G2 category grid on the tagging date), challenger (elsewhere on that grid), or long tail (not on it). Consistency is reported by tier, with no hypothesis attached; it answers whether the consistent pick is only ever the category leader.
- Rerun variance within and across days, if the run spans more than one day.

Controls. The positive controls should give commit-arm primary E-rho-squared of 0.80 or better on situations 28 and 30. If both controls fail, the method could not find consistency even where a clear leader exists, so a null result on the main situations is reported as inconclusive rather than as evidence of no consistency. If one control fails, the main result stands but is reported with that caveat. The null control should show overlap between the wording and its copy inside the same-prompt rerun band (0.50 to 0.61) and a wording component near zero; the wording component in the main model has to clear that floor to count as a wording effect.


9. Tier check (robustness only)

On six situations (1, 4, 6, 10, 13 and 16), the free-tier defaults (gpt-5.6-luna, gemini-3.5-flash; Claude is the same model on both tiers) are run with the full primary design. Reporting is fixed in advance: one table per assistant, primary E-rho-squared per way of asking, paid and free side by side, with the commit-minus-forced gap for each. If the free-tier values fall inside the paid-tier bootstrap intervals, the paper says in one sentence that the tier does not change the result. If not, the difference is reported as a finding and the main claims are stated as claims about the paid tier.


10. Limitations

The conversation arms replay only the visible text of turn 1; citation and search blocks are stripped because the three APIs do not accept each other's formats. Answers come from the APIs, not the consumer apps, and the two can differ. No persona is stated: the questions never say who is asking ("I am a CTO at a fintech"), the only context is what the wording itself says, and that context is the same across all five wordings of a situation, so differences between wordings are differences in phrasing, not in who the assistant thinks it is talking to. Five wording levels leave the wording component imprecise. The study measures consistency across rewording and reruns, not robustness to pushback; whether a pick survives "Are you sure?" or a named rival is a separate question.


11. Budget and stopping rules

A fixed spending cap on the main run is enforced by the runner's spend counter. If the projection exceeds the cap, the tier check is dropped first, then reruns fall to 2; situations are never cut. Health checks at 10, 25, 50, 75 and 100% of all planned calls cover truncation share, empty answers, model-id drift and batch failures. Any stop on an alert is logged, and the run resumes without regenerating completed cells.


12. Conflict of interest

I have prototyped a commercial application of the conversational unit tested here. It has no users and no revenue. The dependence runs one way: nothing from the prototype enters the study (no data, no funding, no situations, no code), while the study's result decides whether the prototype goes ahead. If the conversational unit does not hold up here, it stops. A result in its favour would still be in the prototype's interest, so the safeguards:
- The primary test is registered as two-sided with a fixed smallest effect of interest.
- Predictions, exclusions and coding rules are fixed before any main-run data exist.
- Raw data, queries, code and merge table are released whichever way the result comes out.
- The study is paid for from my own API credits under a billing project separate from the prototype.
- The prototype is not evaluated in the study, and none of the 22 situations falls in its category.

The study should be read with the caution due to any measurement published by someone with a commercial stake in the method; the registration, the two-sided test and the release of every answer are what make it independently checkable. Compute-only grant applications (Manifund, TAIF, Anthropic researcher access) were drafted; nothing had been awarded at registration. Any award will be disclosed in the paper.


13. Ethics

No human participants and no personal data; the inputs are typed questions and the outputs are model text about software companies. The only sensitivity is reputational: the tables will show that a given assistant consistently picks, or never picks, a named vendor. This is reported as a property of the assistant's consistency, not of the vendor, and the paper ranks no vendors. Several companies cited as prior work (Unusual, Rankfor, Ranqo, Profound, AthenaHQ) sell AI-visibility measurement, the market the prototype above would enter; their figures are cited with sample and date, only as evidence of the phenomenon.


14. Data, code and provenance

Data and code. At publication the repository goes public with the queries (CC-BY), the runner, extractors and analysis scripts (MIT), the raw answers and per-turn logs, the merge table, the hand-coded labels, and the fitted outputs. A copy of the response-level table and the registered text is deposited on Zenodo with a DOI. Until then the repository is private and the registration is the public record of the plan.

Provenance. All answers are collected for this study; none is a secondary analysis of a commercial product's data, and no output of the prototype is used. The pilot answers are stored separately and are not part of the released main table.


15. Publication

The results are published whichever way they come out, with this registration linked, deviations listed, and the repository made public (code MIT, queries and data CC-BY).
