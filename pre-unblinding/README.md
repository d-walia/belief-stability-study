# Analysis code as it stood before unblinding

The repo has no commits between 2026-09-23 20:45 and 2026-10-01 21:15, and the analysis code was first committed on Oct 1, after results were seen. These files are the versions that existed before, recovered on 2026-10-11 from timestamped records outside git:

- the Claude Code file-history snapshots of this study's working session (kept on the author's machine), and
- the session transcript, which logs every file write with a UTC timestamp.

Results were first seen on **2026-09-29 at 22:10 PDT**: the first real value ("openai one_shot Erho2 0.210 alpha 0.464") is at transcript line 20547. The first unblinded run was launched at 21:47. DEVIATIONS.md used "about 23:00", and it now says 22:10.

| File | Time (PDT) | Source | Before results? |
|---|---|---|---|
| `build_dataset.py.2026-09-29T0047PDT` | Sep 29 00:47 (first written Sep 28 22:49) | file-history snapshot 91a5b678dfe20100@v2; transcript line 18340 | yes |
| `reliability.R.2026-09-29T0053PDT` | Sep 29 00:53:27 | transcript line 18518, the Write call's content. A one-line byrow fix by sed followed at 00:53 (line 18538) | yes |
| `run_analysis.R.2026-09-29T1947PDT` | Sep 29 19:47 | file-history snapshot 1afa570488ed5553@v4 | yes |
| `make_tiers.py.2026-09-29T2102PDT` | Sep 29 21:02 | file-history snapshot 0c5aecbc061ecc65@v8 | yes |

## What changed after 22:10

- **reliability.R:** the linear model formula and the Erho2 code changed. The extractor facet was removed and the fit moved to one majority-merged row per answer, the base-wording nesting terms (sb_wb, wb) were added, and the Erho2 formula gained the effective base-wording count (25/7 for 5 wordings). With run_analysis.R moving the design unit from 4 to 5 wordings, these corrections changed every registered Erho2 (DEVIATIONS.md item 3 and section 2, rows dated 10-01 and 10-04). Alpha and the tests also changed: alpha raters moved from wording x rerun x extractor (45) to the 15 askings (`collapse_askings`), the permutation p-value gained a +1 correction (`perm_p`), and bootstrap and permutation seeding moved to `set.seed(seed + b)` per draw, so every alpha, p-value and bootstrap interval also differs from what this version gives. No registered verdict flips: GPT's H1 value is 0.401 as reported, 0.420 at 4 wordings, and crosses 0.45 only if the registered nesting is ignored. Also added later: the penalized GLMM, the prior-sensitivity fits and the parallel bootstrap.
- **run_analysis.R:** grew by about 533 lines while being corrected to the registration (DEVIATIONS.md section 2).
- **build_dataset.py:** the brand-grid fix (Sep 29 23:23) and "warned or picked implies mentioned" (Sep 30 21:01).
- **Tiers:**
  - make_tiers.py and the tier file changed on Sep 29 23:55 to Sep 30 00:01. Four brands were added (Cloudflare, NGINX, Traefik, Envoy).
  - A Wikidata re-fetch moved Airflow, Apache Spark, GitLab CE and S3 from L4 to L2.
  - The tier file (`data/tiers/`) has never been in git. Its pre-unblinding version was not snapshotted.
- **Alias table:**
  - It was in git from Sep 21 and 22 (55 entries), and was changed by script before unblinding (to about 238 entries).
  - After unblinding: 10 variants added and GitLab CE added; 7 removed on Sep 30 00:11; more changes in commits 520b8fe (Oct 2) and da9fec5 (Oct 5).
- **Hand labels:** "Drawback" removed (Sep 29 23:55), and 14 brand-name fixes plus Workday (Sep 30 00:11).
- **Extractor instruction:** unchanged after Sep 23 21:43, before any agreement check.

Each of these after-results changes is recorded in DEVIATIONS.md.

## SHA-256
```
e8049ace749046ef01e6870322cb2f9b778046305a61394b03a89814c6d3ea20  build_dataset.py.2026-09-29T0047PDT
1e6aa95e3124862d645c963839d02a120e12968fc0c9810b0114f7a82c73a55b  make_tiers.py.2026-09-29T2102PDT
f8b05c288fa95b6d16345536eeda5e6d2f6a73e473bb64a1f69d29ac7fdaea83  reliability.R.2026-09-29T0053PDT
61470d09211bff8285fc4a2ae541d0e30d1f0f2de3944bd72d253c5bbf683fbc  run_analysis.R.2026-09-29T1947PDT
```
