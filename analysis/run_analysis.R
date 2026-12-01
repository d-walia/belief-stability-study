#!/usr/bin/env Rscript
# Orchestrates the registered analysis (STUDY.md 4.8) on data/analysis/dataset.jsonl + cells.jsonl.
#
#   Rscript analysis/run_analysis.R --smoke [--ai openai]        # scrambled picks, tiny B/P, prints SMOKE tables
#   Rscript analysis/run_analysis.R --unblind --ai openai [--B 2000 --P 5000] [--dir data/analysis] [--out data/analysis/results]
#   Rscript analysis/run_analysis.R --unblind --ai openai --only 1g,6   # recompute only the listed steps into the existing results.json
#   Rscript analysis/run_analysis.R --merge [--out data/analysis/results]   # combine <out>/<ai>/results.json into one results.json + results.md
#
# --smoke permutes each answer's picked column across its brand rows (per answer x extractor), so the
# brand signal is destroyed and every number printed is meaningless by construction. --unblind is the
# only way to run on the real labels.
#
# Every number lives in results.json; results.md is rendered from that JSON (render()), so a step can be
# recomputed on its own (--only) and per-AI files can be merged (--merge) without re-deriving anything.
# Steps: s1 <ai> <arm> (LMM, bootstrap, alpha), s1g <ai> <arm> (GLMM latent check), s2 <ai> <a> <b>
# (permutation contrast), s3 .. s9 (one step per later section). --only takes step prefixes without the
# "s": e.g. --only 1g,6.
#
# An unblinded run checkpoints after every step to <out>/checkpoint.rds; rerunning the same command resumes
# from the last completed step. --fresh ignores the checkpoint. The checkpoint is deleted when the run completes.
suppressMessages({ library(jsonlite) })
args <- commandArgs(trailingOnly = TRUE)
opt <- function(flag, default) { i <- match(flag, args); if (is.na(i) || i == length(args)) default else args[i + 1] }
SMOKE <- "--smoke" %in% args; UNBLIND <- "--unblind" %in% args; MERGE <- "--merge" %in% args
if (!SMOKE && !UNBLIND && !MERGE) stop("pass --smoke, --unblind or --merge")
B <- as.integer(opt("--B", if (SMOKE) 5 else 2000)); P <- as.integer(opt("--P", if (SMOKE) 5 else 5000))
AI_ONLY <- opt("--ai", NULL); ONLY <- opt("--only", NULL)
# --no-model-perm: skip the permutation p-values of the model coefficient (observed deltas are still computed; alpha's
# permutation test always runs). Used for the GLMM after 2026-10-05, when it is reported as not informative.
NO_MODEL_PERM <- "--no-model-perm" %in% args
ENGINE <- opt("--engine", "lmm")   # glmm = registered primary (penalized binary mixed model); lmm = registered comparison (linear)
if (!ENGINE %in% c("lmm", "glmm")) stop("--engine lmm|glmm")
if (!is.null(ONLY)) ONLY <- paste0("s", trimws(strsplit(ONLY, ",")[[1]]))   # e.g. --only "1 gemini one_shot,1g gemini one_shot,2 gemini commit one_shot,3"
DIR <- opt("--dir", "data/analysis"); OUT <- opt("--out", paste0(if (SMOKE) "data/analysis/smoke" else "data/analysis/results", if (ENGINE == "glmm") "-glmm" else ""))
ROOT_OUT <- OUT
if (!is.null(AI_ONLY)) OUT <- file.path(OUT, AI_ONLY)
dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE))), "reliability.R"))

AI_ORDER <- c("openai", "gemini", "anthropic"); ARMS <- c("one_shot", "one_shot_forced", "commit")
N_W <- 5; N_R <- 3; N_E <- 1   # design version as registered: 5 wordings x 3 reruns; single extraction
N_W4 <- 4                      # conservative sensitivity: 4 base wordings ("top" is a one-word copy of "best", nested under it)

# ---- rendering: results.md is a pure function of results.json ------------------------------------------
nm <- function(x) if (is.null(x) || length(x) == 0) NA_real_ else suppressWarnings(as.numeric(unlist(x))[1])
v2 <- function(x) { x <- if (is.null(x)) c(NA, NA) else suppressWarnings(as.numeric(unlist(x))); if (length(x) < 2) c(NA, NA) else x[1:2] }
key_parts <- function(k) strsplit(k, " ", fixed = TRUE)[[1]]
ordered_keys <- function(sec, n_parts = 2) {
  ks <- names(sec); if (is.null(ks)) return(character(0))
  p <- lapply(ks, key_parts)
  ai_rank <- sapply(p, function(x) match(x[1], AI_ORDER)); arm_rank <- sapply(p, function(x) if (n_parts >= 2) match(x[2], ARMS) else 0)
  ks[order(ai_rank, arm_rank, seq_along(ks))]
}
f3 <- function(x) ifelse(is.na(x), "NA", sprintf("%.3f", x)); f4 <- function(x) ifelse(is.na(x), "NA", sprintf("%.4f", x))
render <- function(results) {
  meta <- results$meta; md <- c(sprintf("# Reliability results (%s)  B=%d P=%d\n", if (isTRUE(meta$smoke)) "SMOKE, scrambled" else "unblinded", nm(meta$B), nm(meta$P)))
  eng <- if (identical(meta$engine, "glmm")) "PRIMARY: penalized binary mixed model, latent scale" else "COMPARISON: linear mixed model on the 0/1 scale"
  nd <- if (is.null(meta$n_design)) "4x3" else paste(unlist(meta$n_design), collapse = "x")
  md <- c(md, sprintf("## 1. Trustworthiness per AI x arm (%s; entered answers, brand floor 5%%, no-pick as a category)\n", eng),
          sprintf("| AI | arm | Erho2 single [CI] | Erho2 design %s [CI] | Erho2 design 4x3, conservative [CI] | Phi single / design | GLMM latent Erho2 | alpha [CI] | n answers |", nd), "|---|---|---|---|---|---|---|---|---|")
  for (k in ordered_keys(results$primary)) { r <- results$primary[[k]]; kp <- key_parts(k); c1 <- v2(r$erho2_single_ci); c2 <- v2(r$erho2_design_ci); ca <- v2(r$alpha_ci)
    gl <- if (identical(meta$engine, "glmm")) f3(nm(r$erho2_single)) else "see results-glmm"
    c4 <- v2(r$erho2_design4_ci); if (identical(meta$engine, "glmm")) gl <- "(this table)"
    md <- c(md, sprintf("| %s | %s | %s [%s, %s] | %s [%s, %s] | %s [%s, %s] | %s | %s | %s [%s, %s] | %d |", kp[1], kp[2], f3(nm(r$erho2_single)), f3(c1[1]), f3(c1[2]),
                        f3(nm(r$erho2_design)), f3(c2[1]), f3(c2[2]), f3(nm(r$erho2_design4)), f3(c4[1]), f3(c4[2]), paste(f3(nm(r$phi_single)), "/", f3(nm(r$phi_design))), gl, f3(nm(r$alpha)), f3(ca[1]), f3(ca[2]), as.integer(nm(r$n_answers)))) }
  if (identical(meta$engine, "glmm")) md <- c(md, "\nNote on Phi: Phi is shown because the plan promised it, but it is not very reliable here. The part of Phi that differs from Erho2 (whole wordings shifting every brand up or down at once) needs many wordings to estimate; with five, the model mostly falls back on its starting assumption. No conclusion rests on Phi.")
  md <- c(md, "\n## 2. Arm contrasts (permutation over situations, two-sided; intervals from the aligned situation bootstrap). H2 is commit - one_shot_forced: |delta| < 0.10 is no meaningful effect; effect only if |delta| >= 0.10, the interval excludes +-0.05, and alpha agrees in direction; otherwise inconclusive. The all-four-priors condition applies only to the GLMM, which is not primary (DEVIATIONS item 1).\n",
          if (isFALSE(results$meta$model_perm)) "Permutation p-values of the model coefficient were not computed in this run (coefficient reported as not informative, STUDY.md 2026-10-05); p = NA. Alpha's permutation p-values are computed.\n" else NULL,
          "| AI | contrast | delta Erho2 single [CI] | p | delta Erho2 design [CI] | p | delta alpha | p | H2 verdict (single / design) |", "|---|---|---|---|---|---|---|---|---|")
  for (k in ordered_keys(results$contrasts, 1)) { r <- results$contrasts[[k]]; kp <- key_parts(k); a1 <- v2(r$d_erho2_ci); a2 <- v2(r$d_erho2_design_ci)
    verdict <- if (kp[2] == "commit" && kp[3] == "one_shot_forced" && !is.null(r$h2_single)) paste(r$h2_single, "/", r$h2_design) else ""
    md <- c(md, sprintf("| %s | %s - %s | %s [%s, %s] | %s | %s [%s, %s] | %s | %s | %s | %s |", kp[1], kp[2], kp[3], f3(nm(r$d_erho2)), f3(a1[1]), f3(a1[2]), f4(nm(r$p_erho2)),
                        f3(nm(r$d_erho2_design)), f3(a2[1]), f3(a2[2]), f4(nm(r$p_erho2_design)), f3(nm(r$d_alpha)), f4(nm(r$p_alpha)), verdict)) }
  md <- c(md, "\n## 3. Sensitivity (Erho2 single, point estimates)\n", "| AI | arm | drop no-pick | floor 2% | floor 10% | all answers | first_listed as pick | alpha, no-pick dropped |", "|---|---|---|---|---|---|---|---|")
  for (k in ordered_keys(results$sensitivity)) { r <- results$sensitivity[[k]]; kp <- key_parts(k)
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s |", kp[1], kp[2], f3(nm(r$drop_nopick)), f3(nm(r$floor02)), f3(nm(r$floor10)), f3(nm(r$all_answers)), f3(nm(r$first_listed)), f3(nm(r$alpha_drop_nopick)))) }
  # H2 delta under each data rule (point estimates; no intervals), so a reader can see whether the H2 direction holds across them
  md <- c(md, "\n### 3b. Commit - forced (Erho2 single) under each data rule, point estimates\n", "| AI | main (floor 5%) | drop no-pick | floor 2% | floor 10% | all answers |", "|---|---|---|---|---|---|")
  for (ai in unique(vapply(names(results$sensitivity), function(k) key_parts(k)[1], ""))) {
    sc <- results$sensitivity[[paste(ai, "commit")]]; sf <- results$sensitivity[[paste(ai, "one_shot_forced")]]; ct <- results$contrasts[[paste(ai, "commit", "one_shot_forced")]]
    if (is.null(sc) || is.null(sf)) next
    dd <- function(f) nm(sc[[f]]) - nm(sf[[f]])
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s |", ai, f3(nm(ct$d_erho2)), f3(dd("drop_nopick")), f3(dd("floor02")), f3(dd("floor10")), f3(dd("all_answers")))) }
  md <- c(md, "\n## 4. No-pick rate and category entry per AI x arm (share of answers; wording split in JSON)\n", "| AI | arm | no-pick rate | entered rate | n |", "|---|---|---|---|---|")
  for (k in ordered_keys(results$routing)) { r <- results$routing[[k]]; kp <- key_parts(k)
    md <- c(md, sprintf("| %s | %s | %s | %s | %d |", kp[1], kp[2], f3(nm(r$nopick)), f3(nm(r$entered)), as.integer(nm(r$n)))) }
  md <- c(md, "\n## 5. Retrieval strata (Erho2 single; alpha)\n", "| AI | arm | stratum shares mem/mix/web | Erho2 memory-only | alpha memory-only | n memory |", "|---|---|---|---|---|---|")
  for (k in ordered_keys(results$strata)) { r <- results$strata[[k]]; kp <- key_parts(k); sh <- suppressWarnings(as.numeric(unlist(r$shares))); if (length(sh) < 3) sh <- c(NA, NA, NA)
    md <- c(md, sprintf("| %s | %s | %.2f/%.2f/%.2f | %s | %s | %d |", kp[1], kp[2], sh[1], sh[2], sh[3], f3(nm(r$erho2_memory)), f3(nm(r$alpha_memory)), as.integer(nm(r$n_memory)))) }
  md <- c(md, "\n## 6. Controls\n",
          "Positive control (STUDY.md 4.5): commit-arm Erho2 on situations 28 (code hosting) and 30 (cap table), judged per situation at Erho2 >= 0.80. The threshold is applied to the design version (5 wordings x 3 reruns averaged), the registered reported unit; the single-answer version is shown beside it. A situation where one brand is picked in every answer has no variance to fit and is scored 1 by definition.\n",
          "Single-situation fits of the latent (GLMM) model separate easily (15 answers, two or three brands); a fit with any component above 25 on the logit scale is shown as n.e. (not estimable). The linear value and the share of answers picking the most-picked brand are shown beside it.\n",
          "| AI | 28 design | 28 single | 30 design | 30 single | 30 linear design | 30 modal share | pooled single | same-prompt Jaccard | a-vs-n Jaccard (band 0.50-0.61) | brand x wording var on a/n |", "|---|---|---|---|---|---|---|---|---|---|---|")
  for (k in ordered_keys(results$controls, 1)) { r <- results$controls[[k]]
    ne <- function(v, e) if (isFALSE(e)) "n.e." else f3(nm(v))
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |", k, ne(r$positive_28_design, r$positive_28_estimable), ne(r$positive_28_single, r$positive_28_estimable), ne(r$positive_30_design, r$positive_30_estimable), ne(r$positive_30_single, r$positive_30_estimable),
                        f3(nm(r$positive_30_lmm_design)), f3(nm(r$positive_30_modal)),
                        f3(nm(r$positive_pooled_single)), f3(nm(r$same_prompt_jaccard)), f3(nm(r$a_vs_n_jaccard)), f4(nm(r$wording_component_a_n)))) }
  for (k in ordered_keys(results$controls, 1)) { r <- results$controls[[k]]; mb <- suppressWarnings(as.numeric(unlist(r$main_brand_x_wording))); fl <- nm(r$wording_component_a_n)
    md <- c(md, sprintf("\n- %s, linear scale: brand x wording component on identical text (floor) %s; in the main model %s (one_shot / forced / commit); the main component clears the floor in %d of 3 arms. GLMM-scale floor %s (not usable: separation on near-deterministic rows).",
                        k, f4(fl), paste(f4(mb), collapse = " / "), sum(mb > fl, na.rm = TRUE), f3(nm(r$wording_floor_engine)))) }
  md <- c(md, "\n## 7. One-shot overlap bridge (mean pairwise Jaccard of recommended sets, extractor A)\n", "| AI | recommended, all pairs | same wording (reruns) | cross wording | all mentioned |", "|---|---|---|---|---|")
  for (k in ordered_keys(results$overlap, 1)) { r <- results$overlap[[k]]; md <- c(md, sprintf("| %s | %s | %s | %s | %s |", k, f3(nm(r$recommended)), f3(nm(r$recommended_same_wording)), f3(nm(r$recommended_cross_wording)), f3(nm(r$all_mentioned)))) }
  md <- c(md, "\n## 8. Turn-1 entry subset (cells whose turn-1 answer named a brand) and manufactured picks\n",
          "| AI | Erho2 one_shot | Erho2 forced | Erho2 commit | commit - forced delta | p | share of commit picks with no brand at turn 1 | share of commit picks absent from turn 1 |", "|---|---|---|---|---|---|---|---|")
  for (k in ordered_keys(results$turn1, 1)) { r <- results$turn1[[k]]; e <- r$erho2
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s |", k, f3(nm(e[["one_shot"]])), f3(nm(e[["one_shot_forced"]])), f3(nm(e[["commit"]])), f3(nm(r$d_commit_forced)), f4(nm(r$p)), f3(nm(r$manufactured_share)), f3(nm(r$pick_absent_t1)))) }
  md <- c(md, "\n## 9. Trustworthiness by prominence tier: leaders / established / long tail (Erho2 single on that band's brand rows; entered answers, floor 5%)\n",
          "| AI | arm | L1 leaders | L2-L3 established | L4-L5 long tail | n brands |", "|---|---|---|---|---|---|")
  for (k in ordered_keys(results$bands)) { r <- results$bands[[k]]; kp <- key_parts(k); e <- r$erho2; nb <- r$n_brands
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s |", kp[1], kp[2], f3(nm(e[["leaders"]])), f3(nm(e[["established"]])), f3(nm(e[["longtail"]])),
                        paste(as.integer(c(nm(nb[["leaders"]]), nm(nb[["established"]]), nm(nb[["longtail"]]))), collapse = "/"))) }
  q <- v2(results$tier_cuts)
  md <- c(md, sprintf("\n### 9b. Sensitivity: Tranco-rank terciles of ranked brands (cut-points %s and %s)\n", format(round(q[1])), format(round(q[2]))),
          "| AI | arm | T1 most prominent | T2 | T3 | unranked |", "|---|---|---|---|---|---|")
  for (k in ordered_keys(results$terciles)) { r <- results$terciles[[k]]; kp <- key_parts(k); e <- r$erho2
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s |", kp[1], kp[2], f3(nm(e[["T1"]])), f3(nm(e[["T2"]])), f3(nm(e[["T3"]])), f3(nm(e[["unranked"]])))) }
  if (!is.null(results$h1)) {
    md <- c(md, "\n## 10. Registered hypotheses H1 and H3\n", "H1: one-shot Erho2 at the design level on the comparison (linear) coefficient is 0.45 or lower for each assistant.\n",
            "| AI | linear one-shot design 5x3 | design 4x3 (conservative) | single answer | H1 supported (<= 0.45) |", "|---|---|---|---|---|")
    for (k in ordered_keys(results$h1, 1)) { r <- results$h1[[k]]
      md <- c(md, sprintf("| %s | %s | %s | %s | %s |", k, f3(nm(r$linear_design5)), f3(nm(r$linear_design4)), f3(nm(r$linear_single)), if (isTRUE(r$supported)) "yes" else "no")) }
    md <- c(md, "\nH3: problem-first wording (b) brings up the category less often than category-first (a); share of one-shot answers naming at least one candidate, by wording.\n",
            "| AI | a category-first | a2 top | b problem-first | c worth-it | d constraint | b - a [CI] | H3 supported | b - (a, a2 pooled) [CI] |", "|---|---|---|---|---|---|---|---|---|")
    for (k in ordered_keys(results$h3, 1)) { r <- results$h3[[k]]; e <- r$entered_by_wording; ci3 <- v2(r$diff_ci)
      md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s [%s, %s] | %s | %s [%s, %s] |", k, f3(nm(e[["a"]])), f3(nm(e[["a2"]])), f3(nm(e[["b"]])), f3(nm(e[["c"]])), f3(nm(e[["d"]])),
                          f3(nm(r$diff_b_minus_a)), f3(ci3[1]), f3(ci3[2]), if (isTRUE(r$supported)) "yes" else "no", f3(nm(r$diff_b_minus_a_a2)), f3(v2(r$diff_pooled_ci)[1]), f3(v2(r$diff_pooled_ci)[2]))) }
    md <- c(md, "\n### 10b. Collection days per AI x arm (registered: rerun variance across days if the run spans more than one day)\n")
    for (k in ordered_keys(results$days, 1)) { r <- results$days[[k]]$by_arm
      md <- c(md, sprintf("- %s: %s", k, paste(sapply(names(r), function(a) paste0(a, " ", paste(names(r[[a]]), unlist(r[[a]]), sep = ": ", collapse = ", "))), collapse = "; "))) }
    md <- c(md, "\n### 10c. By wording: no-pick rate, category entry, and share of commit picks with no brand at turn 1\n", "| AI | arm | wording | no-pick | entered | commit picks with no turn-1 brand |", "|---|---|---|---|---|---|")
    for (k in ordered_keys(results$routing)) { r <- results$routing[[k]]; kp <- key_parts(k); bw <- r$by_wording; if (is.null(bw)) next
      bw <- as.data.frame(bw); t1 <- results$turn1[[kp[1]]]$by_wording; t1 <- if (!is.null(t1)) as.data.frame(t1) else NULL
      for (i in seq_len(nrow(bw))) { mv <- if (kp[2] == "commit" && !is.null(t1)) { j <- match(bw$wording[i], t1$wording); if (is.na(j)) NA else t1$manufactured[j] } else NA
        md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s |", kp[1], kp[2], bw$wording[i], f3(bw$nopick[i]), f3(bw$entered[i]), f3(mv))) } }
    md <- c(md, "\nPer-situation and per-brand tables: per_situation.csv and per_brand.csv beside each AI's results.json.")
  }
  if (!is.null(results$prior_sensitivity)) {
    md <- c(md, "\n## 11. Prior sensitivity (GLMM point estimates under four covariance priors; default = blme's, the registered choice made before this check)\n",
            "H2 is claimed only if the commit - forced difference meets the registered rule under the default prior AND is at least 0.10 in the same direction under all four priors (added 2026-10-01; conservative).\n",
            "| AI | arm | single: default / gamma(2,0.5) / gamma(1,0.1) / gamma(1,1) | design: same order |", "|---|---|---|---|")
    for (k in ordered_keys(results$prior_sensitivity, 1)) { r <- results$prior_sensitivity[[k]]
      for (arm in ARMS) md <- c(md, sprintf("| %s | %s | %s | %s |", k, arm, paste(f3(suppressWarnings(as.numeric(unlist(r$single[[arm]])))), collapse = " / "), paste(f3(suppressWarnings(as.numeric(unlist(r$design[[arm]])))), collapse = " / ")))
      md <- c(md, sprintf("| %s | commit - forced | %s | %s |", k, paste(f3(suppressWarnings(as.numeric(unlist(r$commit_minus_forced_single)))), collapse = " / "), paste(f3(suppressWarnings(as.numeric(unlist(r$commit_minus_forced_design)))), collapse = " / "))) }
    md <- c(md, "\n| AI | H2 final (single) | H2 final (design) |", "|---|---|---|")
    for (k in ordered_keys(results$prior_sensitivity, 1)) { r <- results$prior_sensitivity[[k]]; md <- c(md, sprintf("| %s | %s | %s |", k, r$h2_final_single, r$h2_final_design)) }
  }
  md
}
write_results <- function(results, out) {
  write_json(results, file.path(out, "results.json"), auto_unbox = TRUE, pretty = TRUE, digits = 6, na = "null")
  writeLines(render(results), file.path(out, "results.md"))
  cat(sprintf("wrote %s/results.json and results.md\n", out))
}
load_results <- function(path) fromJSON(path, simplifyVector = TRUE)

# ---- merge per-AI files -------------------------------------------------------------------------------
if (MERGE) {
  parts <- Filter(function(ai) file.exists(file.path(ROOT_OUT, ai, "results.json")), AI_ORDER)
  if (!length(parts)) stop("no per-AI results under ", ROOT_OUT)
  merged <- list()
  for (ai in parts) { r <- load_results(file.path(ROOT_OUT, ai, "results.json"))
    for (sec in names(r)) { if (sec == "meta") { if (is.null(merged$meta)) merged$meta <- r$meta } else if (sec == "tier_cuts") { if (is.null(merged$tier_cuts)) merged$tier_cuts <- r$tier_cuts }
      else merged[[sec]] <- c(merged[[sec]], r[[sec]]) } }
  merged$meta$merged_from <- parts; merged$meta$ai <- NULL
  # values saved as null load back as empty lists; write them as null again, not {}
  na_empty <- function(x) if (is.null(x)) NA else if (is.list(x)) { if (!length(x)) NA else { y <- lapply(x, na_empty); attributes(y) <- attributes(x); y } } else x
  merged <- na_empty(merged)
  write_results(merged, ROOT_OUT); cat("merged:", paste(parts, collapse = ", "), "\n"); quit(save = "no")
}

# ---- data ----------------------------------------------------------------------------------------------
d <- stream_in(file(file.path(DIR, "dataset.jsonl")), verbose = FALSE)
cells <- stream_in(file(file.path(DIR, "cells.jsonl")), verbose = FALSE)
d$brand <- as.character(d$brand); cells$pick <- as.character(cells$pick)
if (!is.null(AI_ONLY)) { d <- d[d$ai == AI_ONLY, ]; cells <- cells[cells$ai == AI_ONLY, ]; if (nrow(d) == 0) stop("no rows for --ai ", AI_ONLY) }
cat(sprintf("[%s] dataset %d rows, cells %d; AIs %s; arms %s\n", if (SMOKE) "SMOKE" else "UNBLIND", nrow(d), nrow(cells),
            paste(unique(d$ai), collapse = ","), paste(unique(d$arm), collapse = ",")))

if (SMOKE) {  # scramble: permute picked across brand rows within each answer x extractor; re-derive cell picks
  set.seed(99)
  key <- paste(d$item_id, d$extractor)
  d$picked <- ave(d$picked, key, FUN = function(x) if (length(x) > 1) sample(x) else x)
  pk <- d[d$picked == 1, c("item_id", "extractor", "brand")]
  m <- match(paste(cells$item_id, cells$extractor), paste(pk$item_id, pk$extractor))
  cells$pick <- ifelse(is.na(m), "__no_pick__", pk$brand[m])
}

# One row per answer x brand (corrected 2026-10-04): the three extractors' readings are merged by majority (ties to
# extractor A) before any model, alpha or rate, so an answer counts once. The per-extractor rows are kept as d_raw /
# cells_raw for the extractor-specific descriptives (overlap bridge, null-control Jaccard, turn-1 shares).
d_raw <- d; cells_raw <- cells
d <- answer_level(d); cells <- cells_from_rows(d, cells)
cat(sprintf("  merged to answer level: %d answers, %d rows\n", nrow(cells), nrow(d)))

# Wording n (byte-identical copy of a on situations 1 and 11) is the null control only: it leaves the main
# fits, the bootstrap, alpha and the descriptives, and is used in section 6 alone. Inside the main model it
# would be a sixth wording level with a true wording effect of zero, shrinking the wording component.
d_all <- d; cells_all <- cells
d <- d[d$wording != "n", ]; cells <- cells[cells$wording != "n", ]
cat(sprintf("  wording n held out of main fits: %d rows, %d cells\n", nrow(d_all) - nrow(d), nrow(cells_all) - nrow(cells)))
# Positive controls are reported separately (STUDY.md 4.5: 'run with the full design and are reported separately'; results are
# read 'on the main 20'). They leave every main fit, bootstrap, permutation and descriptive table and are used in section 6 only.
CONTROLS <- c(28, 30, 31, 32)
d_ctrl <- d[d$situation %in% CONTROLS, ]
d <- d[!d$situation %in% CONTROLS, ]; cells <- cells[!cells$situation %in% CONTROLS, ]
d_raw_main <- d_raw[d_raw$wording != "n" & !d_raw$situation %in% CONTROLS, ]; cells_raw_main <- cells_raw[cells_raw$wording != "n" & !cells_raw$situation %in% CONTROLS, ]
cat(sprintf("  positive controls held out of main fits: situations %s\n", paste(intersect(CONTROLS, unique(d_ctrl$situation)), collapse = ", ")))
AIS <- AI_ORDER[AI_ORDER %in% unique(d$ai)]

# ---- subsets --------------------------------------------------------------------------------------------
subset_rows <- function(dd, floor = "floor05", entered_only = TRUE, drop_nopick = FALSE, stratum = NULL) {
  x <- dd[dd[[floor]] == 1, ]
  if (entered_only) x <- x[x$entered == 1, ]
  if (drop_nopick) x <- x[x$brand != "__no_pick__", ]
  if (!is.null(stratum)) x <- x[x$stratum %in% stratum, ]
  x
}
subset_cells <- function(cc, entered_only = TRUE, stratum = NULL) {
  x <- if (entered_only) cc[cc$entered == 1, ] else cc
  if (!is.null(stratum)) x <- x[x$stratum %in% stratum, ]
  x
}
fit_engine <- if (ENGINE == "glmm") fit_glmm else fit_lmm
erho_stat <- function(x, n_w = 1, n_r = 1) unname(coefs(fit_checked(x), n_w, n_r, N_E)["erho2"])
# a separated GLMM fit (any logit-scale component > 25) gives NA, never a number; NA replicates are counted (boot_failed, perm_failed)
fit_checked <- function(x) { vc <- fit_engine(x); if (ENGINE == "glmm" && !estimable(vc)) stop("not estimable"); vc }
stats_vec <- function(x) { vc <- fit_checked(x)
  c(single = unname(coefs(vc, 1, 1, N_E)["erho2"]), design = unname(coefs(vc, N_W, N_R, N_E)["erho2"]), design4 = unname(coefs(vc, N_W4, N_R, N_E)["erho2"])) }
# bootstrap over a FIXED situation vector, so replicate b draws the same situations in every arm (aligned:
# the difference of two arms' replicates is the bootstrap of the difference)
boot_multi <- function(d, sits, fn, B, seed = 1) {
  one <- function(b) { set.seed(seed + b); pick <- sample(sits, length(sits), replace = TRUE)
    db <- do.call(rbind, lapply(seq_along(pick), function(i) { x <- d[d$situation == pick[i], ]; if (nrow(x)) x$situation <- paste0(pick[i], "_", i); x }))
    tryCatch(fn(db), error = function(e) c(single = NA_real_, design = NA_real_, design4 = NA_real_)) }
  do.call(rbind, parallel::mclapply(seq_len(B), one, mc.cores = N_CORES))
}
perm_multi <- function(d, arm_a, arm_b, fn, P, seed = 1) {
  d <- d[d$arm %in% c(arm_a, arm_b), ]; sits <- unique(d$situation)
  observed <- fn(d[d$arm == arm_a, ]) - fn(d[d$arm == arm_b, ])
  one <- function(p) { set.seed(seed + p); dp <- d
    for (s in sits) if (runif(1) < 0.5) { idx <- dp$situation == s; a <- dp$arm[idx]; dp$arm[idx] <- ifelse(a == arm_a, arm_b, arm_a) }
    tryCatch(fn(dp[dp$arm == arm_a, ]) - fn(dp[dp$arm == arm_b, ]), error = function(e) rep(NA_real_, length(observed))) }
  null <- do.call(rbind, parallel::mclapply(seq_len(P), one, mc.cores = N_CORES)); n_failed <- sum(!is.finite(null[, 1]))
  list(observed = observed, p = sapply(seq_along(observed), function(j) perm_p(null[, j], observed[j])), n_failed = n_failed)
}
SITS <- lapply(setNames(nm = unique(d$ai)), function(a) sort(unique(d$situation[d$ai == a])))
alpha_stat <- function(cc) alpha_askings(cc)   # registered: 15 askings as raters (see reliability.R)
ci <- function(v) { v <- v[is.finite(v)]; if (length(v) < 2) c(NA, NA) else unname(quantile(v, c(.025, .975))) }
upd <- function(old, new) if (is.null(old)) new else modifyList(old, new)

# ---- results, checkpoint, --only ------------------------------------------------------------------------
results <- list(meta = list(smoke = SMOKE, B = B, P = P, ai = AI_ONLY, engine = ENGINE, n_design = c(N_W, N_R), model_perm = !NO_MODEL_PERM))
# the checkpoint key includes a hash of the analysis code, so a checkpoint from older code is never resumed
CODE_HASH <- unname(tools::md5sum(c(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE))), c("run_analysis.R", "reliability.R")))))
CKPT <- file.path(OUT, "checkpoint.rds"); META <- list(B = B, P = P, ai = AI_ONLY, n = nrow(d), code = paste(CODE_HASH, collapse = ":"), model_perm = !NO_MODEL_PERM); done <- character(0)
if (!is.null(ONLY)) {
  if (!UNBLIND) stop("--only needs --unblind")
  rp <- file.path(OUT, "results.json"); if (!file.exists(rp)) stop("--only needs an existing ", rp)
  results <- load_results(rp); results$meta <- upd(results$meta, list(smoke = FALSE, B = B, P = P, ai = AI_ONLY))
  cat("  --only", paste(ONLY, collapse = ","), ": recomputing those steps into", rp, "\n")
} else if (UNBLIND && !("--fresh" %in% args) && file.exists(CKPT)) {
  ck <- readRDS(CKPT)
  if (identical(ck$meta, META)) { results <- ck$results; done <- ck$done
    cat(sprintf("  resuming from checkpoint: %d steps done, last = %s\n", length(done), tail(done, 1)))
  } else cat("  checkpoint found but settings differ; starting fresh\n")
}
step <- function(key, expr) {
  if (!is.null(ONLY)) { if (!(key_parts(key)[1] %in% ONLY || key %in% ONLY)) return(invisible(NULL)) }   # prefix ("s1") or full key ("s1 gemini one_shot")
  else if (key %in% done) return(invisible(NULL))
  eval(substitute(expr), parent.frame())
  done <<- c(done, key)
  if (UNBLIND && is.null(ONLY)) saveRDS(list(meta = META, results = results, done = done), CKPT)
}

# ---- 1. primary: per AI x arm, entered answers, floor 5%, no-pick rows kept ------------------------------
for (ai in AIS) for (arm in ARMS) {
  x <- subset_rows(d[d$ai == ai & d$arm == arm, ]); cc <- subset_cells(cells[cells$ai == ai & cells$arm == arm, ])
  if (nrow(x) == 0) next
  k <- paste(ai, arm)
  step(paste("s1", ai, arm), {
    vc <- fit_engine(x); c1 <- coefs(vc, 1, 1, N_E); c2 <- coefs(vc, N_W, N_R, N_E); c4 <- coefs(vc, N_W4, N_R, N_E)
    reps <- boot_multi(x, SITS[[ai]], stats_vec, B); saveRDS(reps, file.path(OUT, sprintf("boot_%s_%s.rds", ai, arm)))
    results$primary[[k]] <- upd(results$primary[[k]], list(ai = ai, arm = arm, erho2_single = c1[["erho2"]], erho2_single_ci = ci(reps[, "single"]), erho2_design = c2[["erho2"]], erho2_design_ci = ci(reps[, "design"]),
                                 erho2_design4 = c4[["erho2"]], erho2_design4_ci = ci(reps[, "design4"]), phi_single = c1[["phi"]], phi_design = c2[["phi"]], vc = as.list(vc), n_answers = length(unique(x$item_id)),
                                 boot_failed = sum(!is.finite(reps[, "single"])), boot_total = nrow(reps), boot_mean_single = mean(reps[, "single"], na.rm = TRUE), boot_mean_design = mean(reps[, "design"], na.rm = TRUE), max_component = max(vc[setdiff(names(vc), "residual")]), estimable = ENGINE == "lmm" || estimable(vc)))
    cat(sprintf("  %-10s %-16s Erho2 %.3f\n", ai, arm, c1[["erho2"]]))
  })
  step(paste("s1a", ai, arm), {
    al <- alpha_stat(cc); bsa <- boot_situations(cc, alpha_stat, B = B); saveRDS(bsa, file.path(OUT, sprintf("boot_alpha_%s_%s.rds", ai, arm)))   # replicates kept so any interval type can be recomputed
    results$primary[[k]] <- upd(results$primary[[k]], list(alpha = al, alpha_ci = ci(bsa), alpha_raters = "15 askings (majority across extractors)", alpha_boot_failed = sum(!is.finite(bsa))))
    cat(sprintf("  %-10s %-16s alpha %.3f\n", ai, arm, al))
  })
  # (s1g removed 2026-10-04: the linear run used to refit the GLMM with its own "not estimable" rule, which disagreed with
  # the GLMM run itself; the GLMM values are reported from results-glmm only)
}

# ---- 2. arm contrasts by permutation over situations (delta Erho2 single; delta alpha) -------------------
for (ai in AIS) for (ct in list(c("commit", "one_shot_forced"), c("commit", "one_shot"), c("one_shot_forced", "one_shot"))) {
  step(paste("s2", ai, ct[1], ct[2]), {
    x <- subset_rows(d[d$ai == ai, ]); cc <- subset_cells(cells[cells$ai == ai, ])
    pe <- if (NO_MODEL_PERM) { ob <- tryCatch(stats_vec(x[x$arm == ct[1], ])[c("single", "design")] - stats_vec(x[x$arm == ct[2], ])[c("single", "design")], error = function(e) c(single = NA_real_, design = NA_real_))
      list(observed = ob, p = c(NA_real_, NA_real_), n_failed = NA_integer_) } else perm_multi(x, ct[1], ct[2], function(z) stats_vec(z)[c("single", "design")], P = P)
    fa <- file.path(OUT, sprintf("boot_%s_%s.rds", ai, ct[1])); fb <- file.path(OUT, sprintf("boot_%s_%s.rds", ai, ct[2]))
    dci <- if (file.exists(fa) && file.exists(fb)) { ra <- readRDS(fa); rb <- readRDS(fb); list(single = ci(ra[, "single"] - rb[, "single"]), design = ci(ra[, "design"] - rb[, "design"])) } else list(single = c(NA, NA), design = c(NA, NA))
    kc <- paste(ai, ct[1], ct[2])
    results$contrasts[[kc]] <- upd(results$contrasts[[kc]], list(ai = ai, a = ct[1], b = ct[2], d_erho2 = unname(pe$observed[1]), p_erho2 = pe$p[1], d_erho2_ci = dci$single,
      d_erho2_design = unname(pe$observed[2]), p_erho2_design = pe$p[2], d_erho2_design_ci = dci$design, perm_failed = pe$n_failed))
    cat(sprintf("  %-10s contrast %s - %s done\n", ai, ct[1], ct[2]))
  })
  step(paste("s2a", ai, ct[1], ct[2]), {
    cc <- subset_cells(cells[cells$ai == ai, ]); kc <- paste(ai, ct[1], ct[2]); r <- results$contrasts[[kc]]
    pa <- perm_arms(cc, ct[1], ct[2], alpha_stat, P = P)
    # registered H2 rule (commit vs forced): |delta| >= 0.10, bootstrap interval excluding +-0.05, alpha agreeing in direction
    # three outcomes: under 0.10 is "no meaningful effect" (registered wording); 0.10 or more without the interval or alpha
    # agreeing is "inconclusive" (the prediction is not met, but a small effect is not shown either)
    h2 <- function(dv, cv) { cv <- suppressWarnings(as.numeric(unlist(cv))); if (any(is.na(c(dv, cv)))) NA_character_ else if (abs(dv) < 0.10) "no meaningful effect" else if ((cv[1] > 0.05 || cv[2] < -0.05) && sign(dv) == sign(pa$observed)) "effect" else "inconclusive" }
    results$contrasts[[kc]] <- upd(r, list(d_alpha = pa$observed, p_alpha = pa$p_two_sided, h2_single = h2(nm(r$d_erho2), r$d_erho2_ci), h2_design = h2(nm(r$d_erho2_design), r$d_erho2_design_ci)))
    cat(sprintf("  %-10s alpha contrast %s - %s done\n", ai, ct[1], ct[2]))
  })
}

# ---- 3. sensitivity: no-pick rows dropped; floor 2% and 10%; all answers (routing in) ---------------------
step("s3", {
  for (ai in AIS) for (arm in ARMS) {
    base <- d[d$ai == ai & d$arm == arm, ]
    fl <- function(x) tryCatch(erho_stat(x), error = function(e) NA_real_)
    xf <- subset_rows(base); xf$picked <- as.integer(xf$brand == xf$first_listed)
    cb <- subset_cells(cells[cells$ai == ai & cells$arm == arm, ]); cb <- cb[cb$pick != "__no_pick__", ]   # registered "with and without" no-pick, alpha side
    results$sensitivity[[paste(ai, arm)]] <- list(ai = ai, arm = arm, drop_nopick = fl(subset_rows(base, drop_nopick = TRUE)), floor02 = fl(subset_rows(base, floor = "floor02")),
                                                  floor10 = fl(subset_rows(base, floor = "floor10")), all_answers = fl(subset_rows(base, entered_only = FALSE)), first_listed = fl(xf),
                                                  alpha_drop_nopick = tryCatch(alpha_stat(cb), error = function(e) NA_real_))
  }
})

# ---- 4. refusal (no-pick) rate and routing per AI x arm x wording ----------------------------------------
step("s4", {
  for (ai in AIS) for (arm in ARMS) {
    cc <- cells[cells$ai == ai & cells$arm == arm, ]
    byw <- aggregate(cbind(nopick = cc$pick == "__no_pick__", entered = cc$entered == 1), by = list(wording = cc$wording), FUN = mean)
    results$routing[[paste(ai, arm)]] <- list(ai = ai, arm = arm, nopick = mean(cc$pick == "__no_pick__"), entered = mean(cc$entered == 1), n = nrow(cc), by_wording = byw)
  }
})

# ---- 5. retrieval strata: all vs memory-only --------------------------------------------------------------
step("s5", {
  for (ai in AIS) for (arm in ARMS) {
    cc <- cells[cells$ai == ai & cells$arm == arm, ]; sh <- prop.table(table(factor(cc$stratum, levels = c("memory", "mixed", "web"))))
    xm <- subset_rows(d[d$ai == ai & d$arm == arm, ], stratum = "memory"); cm <- subset_cells(cc, stratum = "memory")
    em <- if (length(unique(xm$situation)) >= 3) tryCatch(erho_stat(xm), error = function(e) NA_real_) else NA_real_
    am <- if (nrow(cm) > 0) tryCatch(alpha_stat(cm), error = function(e) NA_real_) else NA_real_
    results$strata[[paste(ai, arm)]] <- list(ai = ai, arm = arm, shares = as.list(setNames(as.numeric(sh), names(sh))), erho2_memory = em, alpha_memory = am, n_memory = nrow(cm))
  }
})

# ---- 6. controls: positive (28, 30) commit Erho2 per situation; null (1, 11) a-vs-n overlap and wording variance ----
step("s6", {
  for (ai in AIS) {
    xc <- subset_rows(d_ctrl[d_ctrl$ai == ai & d_ctrl$arm == "commit" & d_ctrl$situation %in% c(28, 30), ])
    pooled <- tryCatch({ v <- fit_engine(xc); if (ENGINE == "lmm" || estimable(v)) unname(coefs(v, 1, 1, N_E)["erho2"]) else NA_real_ }, error = function(e) NA_real_)
    # Registered: judged per situation. A situation where every brand's picked column is constant across all
    # answers (one brand picked every time) is perfectly consistent, Erho2 = 1 at both units; lme4 cannot fit
    # a zero-variance model. Both the design (5x3) and single-answer versions are stored.
    # per situation: engine value (flagged not estimable when the fit separates, as single-situation GLMM fits do), the
    # linear value and the modal-brand share beside it (2026-10-04: one situation is too little data for the latent model)
    per <- lapply(c(28, 30), function(s) { xs <- xc[xc$situation == s, ]
      if (nrow(xs) == 0) return(list(single = NA_real_, design = NA_real_, constant = NA, vc = NULL))
      pk <- table(xs$brand[xs$picked == 1]); modal <- max(pk) / length(unique(xs$item_id))
      if (all(tapply(xs$picked, xs$brand, function(v) length(unique(v)) == 1))) return(list(single = 1, design = 1, constant = TRUE, vc = NULL, estimable = TRUE, lmm_single = 1, lmm_design = 1, modal_share = modal))
      vc <- tryCatch(fit_engine(xs), error = function(e) NULL); est <- !is.null(vc) && (ENGINE == "lmm" || estimable(vc))
      vl <- if (ENGINE == "lmm") vc else tryCatch(fit_lmm(xs), error = function(e) NULL)
      list(single = if (est) unname(coefs(vc, 1, 1, N_E)["erho2"]) else NA_real_, design = if (est) unname(coefs(vc, N_W, N_R, N_E)["erho2"]) else NA_real_,
           constant = FALSE, estimable = est, vc = if (is.null(vc)) NULL else as.list(vc),
           lmm_single = if (is.null(vl)) NA_real_ else unname(coefs(vl, 1, 1, N_E)["erho2"]), lmm_design = if (is.null(vl)) NA_real_ else unname(coefs(vl, N_W, N_R, N_E)["erho2"]), modal_share = modal) })
    # null control: same-prompt rerun band vs a-vs-n Jaccard on one-shot recommended sets, situations 1 and 11
    oneshot <- d_raw[d_raw$ai == ai & d_raw$arm == "one_shot" & d_raw$situation %in% c(1, 11) & d_raw$extractor == "claude" & d_raw$brand != "__no_pick__", ]
    recset <- function(x) unique(x$brand[x$mentioned == 1 & x$warned == 0])
    jac <- function(a, b) if (length(union(a, b)) == 0) NA_real_ else length(intersect(a, b)) / length(union(a, b))
    j_same <- c(); j_an <- c()
    # same-prompt: the 3 rerun pairs within a and within n; a-vs-n: all 9 cross pairs (every a rerun against every n rerun)
    for (s in c(1, 11)) for (r1 in 1:3) for (r2 in 1:3) {
      if (r1 < r2) for (w in c("a", "n")) j_same <- c(j_same, jac(recset(oneshot[oneshot$situation == s & oneshot$wording == w & oneshot$rerun == r1, ]), recset(oneshot[oneshot$situation == s & oneshot$wording == w & oneshot$rerun == r2, ])))
      j_an <- c(j_an, jac(recset(oneshot[oneshot$situation == s & oneshot$wording == "a" & oneshot$rerun == r1, ]), recset(oneshot[oneshot$situation == s & oneshot$wording == "n" & oneshot$rerun == r2, ])))
    }
    # Null control wording component. The registered 'near zero' check is read on the linear (0/1) scale: on the GLMM latent
    # scale, near-deterministic answers (e.g. 3 of 3 vs 2 of 3 picks) stretch into large components even on identical text,
    # so the latent value cannot be near zero by construction. The GLMM floor is kept for the registered comparison:
    # the main model's brand x wording component has to clear it.
    # the three arms are pooled for power, but each arm keeps its own brand effects (object of measurement = situation x arm x brand)
    xn <- subset_rows(d_all[d_all$ai == ai & d_all$situation %in% c(1, 11) & d_all$wording %in% c("a", "n"), ]); xn$situation <- paste(xn$situation, xn$arm)
    vcn <- tryCatch(fit_lmm(xn), error = function(e) NULL)
    # the floor comparison is made on the linear scale in both engines: on the GLMM scale the near-deterministic a/n rows
    # separate and the latent floor runs to the tens or more (2026-10-04 review), so it cannot serve as a floor
    vcn_e <- if (ENGINE == "glmm") tryCatch(fit_glmm(xn), error = function(e) NULL) else vcn
    # brand x wording = sb_wb + sb_w (base-wording and within-base parts; on a/n data the two are the same factor and split arbitrarily)
    bw <- function(v) if (is.null(v)) NA_real_ else sum(c(nm(v[["sb_wb"]]), nm(v[["sb_w"]])), na.rm = TRUE)
    main_bw <- sapply(ARMS, function(a) bw(tryCatch(as.list(fit_lmm(subset_rows(d[d$ai == ai & d$arm == a, ]))), error = function(e) NULL)))   # linear main components
    results$controls[[ai]] <- list(ai = ai, positive_pooled_single = pooled,
                                   positive_28_single = per[[1]]$single, positive_28_design = per[[1]]$design, positive_28_constant = per[[1]]$constant, positive_28_vc = per[[1]]$vc,
                                   positive_28_estimable = per[[1]]$estimable, positive_28_lmm_design = per[[1]]$lmm_design, positive_28_lmm_single = per[[1]]$lmm_single, positive_28_modal = per[[1]]$modal_share,
                                   positive_30_estimable = per[[2]]$estimable, positive_30_lmm_design = per[[2]]$lmm_design, positive_30_lmm_single = per[[2]]$lmm_single, positive_30_modal = per[[2]]$modal_share,
                                   positive_30_single = per[[2]]$single, positive_30_design = per[[2]]$design, positive_30_constant = per[[2]]$constant, positive_30_vc = per[[2]]$vc,
                                   same_prompt_jaccard = mean(j_same, na.rm = TRUE), a_vs_n_jaccard = mean(j_an, na.rm = TRUE),
                                   wording_component_a_n = if (is.null(vcn)) NA_real_ else bw(as.list(vcn)),
                                   wording_floor_engine = if (is.null(vcn_e)) NA_real_ else bw(as.list(vcn_e)), main_brand_x_wording = as.list(main_bw), engine = ENGINE)
    cat(sprintf("  %-10s controls: 28 design %.3f single %.3f | 30 design %.3f single %.3f | same-prompt %.3f a-vs-n %.3f\n", ai, per[[1]]$design, per[[1]]$single, per[[2]]$design, per[[2]]$single, mean(j_same, na.rm = TRUE), mean(j_an, na.rm = TRUE)))
  }
})

# ---- 7. overlap bridge (one-shot recommended-set Jaccard, all pairs of askings within situation) -----------
step("s7", {
  for (ai in AIS) {
    x <- d_raw_main[d_raw_main$ai == ai & d_raw_main$arm == "one_shot" & d_raw_main$extractor == "claude" & d_raw_main$brand != "__no_pick__", ]
    jr <- c(); ja <- c(); same <- c()   # same = TRUE for a same-wording (rerun) pair, FALSE for a cross-wording pair
    for (s in unique(x$situation)) {
      xs <- x[x$situation == s, ]; asks <- unique(xs$item_id)
      if (length(asks) < 2) next
      wd <- vapply(asks, function(i) as.character(xs$wording[xs$item_id == i][1]), "")
      sets_r <- lapply(asks, function(i) unique(xs$brand[xs$item_id == i & xs$mentioned == 1 & xs$warned == 0]))
      sets_a <- lapply(asks, function(i) unique(xs$brand[xs$item_id == i & xs$mentioned == 1]))
      for (i in 1:(length(asks) - 1)) for (j in (i + 1):length(asks)) {
        ur <- union(sets_r[[i]], sets_r[[j]]); ua <- union(sets_a[[i]], sets_a[[j]])
        jr <- c(jr, if (length(ur)) length(intersect(sets_r[[i]], sets_r[[j]])) / length(ur) else NA)
        ja <- c(ja, if (length(ua)) length(intersect(sets_a[[i]], sets_a[[j]])) / length(ua) else NA)
        same <- c(same, wd[i] == wd[j])
      }
    }
    results$overlap[[ai]] <- list(ai = ai, recommended = mean(jr, na.rm = TRUE), all_mentioned = mean(ja, na.rm = TRUE),
                                  recommended_same_wording = mean(jr[same], na.rm = TRUE), recommended_cross_wording = mean(jr[!same], na.rm = TRUE))
  }
})

# ---- 8. turn-1 entry (methods item 10): contrast on cells whose opener named a brand; manufactured picks ----
step("s8", {
  if ("t1_entered" %in% names(d) && any(d$t1_entered >= 0)) for (ai in AIS) {
    x <- subset_rows(d[d$ai == ai & d$t1_entered == 1, ]); cc <- cells_raw_main[cells_raw_main$ai == ai & cells_raw_main$arm == "commit", ]   # shares over extractor readings
    e <- sapply(ARMS, function(arm) tryCatch(erho_stat(x[x$arm == arm, ]), error = function(e) NA_real_))
    pe <- if (NO_MODEL_PERM) list(observed = tryCatch(erho_stat(x[x$arm == "commit", ]) - erho_stat(x[x$arm == "one_shot_forced", ]), error = function(e) NA_real_), p_two_sided = NA_real_)
          else tryCatch(perm_arms(x, "commit", "one_shot_forced", function(z) erho_stat(z, 1, 1), P = P), error = function(e) list(observed = NA, p_two_sided = NA))
    t1c <- d_raw_main[d_raw_main$ai == ai & d_raw_main$arm == "commit" & d_raw_main$brand == "__no_pick__", c("item_id", "extractor", "t1_entered")]
    m <- match(paste(cc$item_id, cc$extractor), paste(t1c$item_id, t1c$extractor)); cc$t1 <- t1c$t1_entered[m]
    picked_cells <- cc[cc$pick != "__no_pick__" & !is.na(cc$t1) & cc$t1 >= 0, ]
    manu <- if (nrow(picked_cells)) mean(picked_cells$t1 == 0) else NA_real_
    byw <- if (nrow(picked_cells)) aggregate(list(manufactured = picked_cells$t1 == 0), by = list(wording = picked_cells$wording), FUN = mean) else NULL
    # registered "how often the commit pick was absent from turn 1": share of commit picks (entered cells) not named in the turn-1 answer
    pa1 <- if ("pick_in_t1" %in% names(cc)) cc[cc$entered == 1 & !is.na(cc$pick_in_t1) & cc$pick_in_t1 >= 0, ] else cc[0, ]
    absent <- if (nrow(pa1)) mean(pa1$pick_in_t1 == 0) else NA_real_
    absent_w <- if (nrow(pa1)) aggregate(list(absent = pa1$pick_in_t1 == 0), by = list(wording = pa1$wording), FUN = mean) else NULL
    results$turn1[[ai]] <- list(ai = ai, erho2 = as.list(e), d_commit_forced = pe$observed, p = pe$p_two_sided, manufactured_share = manu, by_wording = byw,
                                pick_absent_t1 = absent, pick_absent_t1_by_wording = absent_w)
    cat(sprintf("  %-10s turn-1 subset done\n", ai))
  }
})

# ---- 9. prominence tiers (4.8): Erho2 within each tier's brands, per AI x arm; OOC and U reported apart ----
step("s9", {
  tier_path <- file.path(dirname(DIR), "tiers", "tiers.json")
  if (!file.exists(tier_path)) tier_path <- "data/tiers/tiers.json"
  if (file.exists(tier_path)) {
    tiers <- fromJSON(tier_path); tier_of <- vapply(tiers, function(x) x$tier, "")
    d$tier <- ifelse(d$brand == "__no_pick__", "nopick", unname(tier_of[d$brand])); d$tier[is.na(d$tier)] <- "untagged"
    band_of <- c(L1 = "leaders", L2 = "established", L3 = "established", L4 = "longtail", L5 = "longtail")
    d$band <- unname(band_of[d$tier]); d$band[is.na(d$band)] <- d$tier[is.na(d$band)]
    tr_of <- vapply(tiers, function(x) { v <- x$evidence$tranco; if (is.null(v)) NA_real_ else as.numeric(v) }, 0)
    d$tranco <- unname(tr_of[d$brand]); q <- quantile(tr_of[!is.na(tr_of)], c(1/3, 2/3), na.rm = TRUE)
    d$tercile <- ifelse(is.na(d$tranco), "unranked", ifelse(d$tranco <= q[1], "T1", ifelse(d$tranco <= q[2], "T2", "T3")))
    fit_by <- function(x, col, levels) sapply(levels, function(tt) { xt <- x[x[[col]] == tt, ]
        if (length(unique(paste(xt$situation, xt$brand))) < 5) NA_real_ else tryCatch(erho_stat(xt), error = function(e) NA_real_) })
    results$tier_cuts <- unname(q)
    for (ai in AIS) for (arm in ARMS) {
      x <- subset_rows(d[d$ai == ai & d$arm == arm, ], drop_nopick = TRUE)
      e <- fit_by(x, "band", c("leaders", "established", "longtail"))
      nb <- sapply(c("leaders", "established", "longtail"), function(tt) length(unique(x$brand[x$band == tt])))
      results$bands[[paste(ai, arm)]] <- list(ai = ai, arm = arm, erho2 = as.list(e), n_brands = as.list(nb))
      results$terciles[[paste(ai, arm)]] <- list(ai = ai, arm = arm, erho2 = as.list(fit_by(x, "tercile", c("T1", "T2", "T3", "unranked"))))
    }
  }
})

# ---- 10. registered hypotheses H1 and H3, descriptive tables, days -----------------------------------------
step("s10", {
  for (ai in AIS) {
    # H1 (registered on the comparison linear coefficient, one-shot, design level): Erho2 <= 0.45 predicted
    lp <- file.path("data/analysis/results", ai, "results.json")
    lin <- if (ENGINE == "lmm") results$primary[[paste(ai, "one_shot")]] else if (file.exists(lp)) load_results(lp)$primary[[paste(ai, "one_shot")]] else NULL
    if (!is.null(lin)) { vcl <- unlist(lin$vc)
      d5 <- unname(coefs(vcl, 5, 3, N_E)["erho2"]); d4 <- unname(coefs(vcl, 4, 3, N_E)["erho2"]); s1 <- unname(coefs(vcl, 1, 1, N_E)["erho2"])
      results$h1[[ai]] <- list(ai = ai, linear_design5 = d5, linear_design4 = d4, linear_single = s1, threshold = 0.45, supported = d5 <= 0.45) }
    # H3: problem-first (b) reaches the category less often than category-first (a); one-shot turn-1 text; situation bootstrap
    oc <- cells[cells$ai == ai & cells$arm == "one_shot", ]
    rate <- function(cc) tapply(cc$entered == 1, factor(cc$wording, levels = c("a", "a2", "b", "c", "d")), mean)
    r0 <- rate(oc); sits <- sort(unique(oc$situation))
    bd <- unlist(parallel::mclapply(seq_len(B), function(b) { set.seed(b); pk <- sample(sits, length(sits), replace = TRUE)
      cb <- do.call(rbind, lapply(pk, function(s) oc[oc$situation == s, ])); r <- rate(cb); c(r[["b"]] - r[["a"]], r[["b"]] - mean(cb$entered[cb$wording %in% c("a", "a2")] == 1)) }, mc.cores = N_CORES))
    bd <- matrix(bd, ncol = 2, byrow = TRUE); dci <- ci(bd[, 1]); dcp <- ci(bd[, 2]); pooled0 <- r0[["b"]] - mean(oc$entered[oc$wording %in% c("a", "a2")] == 1)
    results$h3[[ai]] <- list(ai = ai, entered_by_wording = as.list(r0), diff_b_minus_a = r0[["b"]] - r0[["a"]], diff_ci = dci, supported = !is.na(dci[2]) && dci[2] < 0,
                          diff_b_minus_a_a2 = pooled0, diff_pooled_ci = dcp, supported_pooled = !is.na(dcp[2]) && dcp[2] < 0)
    # days: registered 'rerun variance within and across days, if the run spans more than one day'
    dd <- d[d$ai == ai & d$brand == "__no_pick__", c("arm", "item_id", "day")]; dd <- dd[!duplicated(dd$item_id), ]
    results$days[[ai]] <- list(ai = ai, by_arm = lapply(split(dd$day, dd$arm), function(v) as.list(table(v))))
  }
  # per-situation and per-brand tables (CSV beside results.json; picks averaged over extractor cells)
  ps <- do.call(rbind, lapply(split(cells, list(cells$ai, cells$arm, cells$situation), drop = TRUE), function(cc) {
    pk <- cc$pick[cc$pick != "__no_pick__"]; tb <- sort(table(pk), decreasing = TRUE)
    data.frame(ai = cc$ai[1], arm = cc$arm[1], situation = cc$situation[1], cells = nrow(cc), no_pick_share = mean(cc$pick == "__no_pick__"),
               modal_pick = if (length(tb)) names(tb)[1] else NA, modal_share = if (length(tb)) as.numeric(tb[1]) / nrow(cc) else NA, distinct_picks = length(tb)) }))
  pb <- do.call(rbind, lapply(split(cells[cells$pick != "__no_pick__", ], list(cells$ai[cells$pick != "__no_pick__"], cells$arm[cells$pick != "__no_pick__"]), drop = TRUE), function(cc) {
    tot <- nrow(cells[cells$ai == cc$ai[1] & cells$arm == cc$arm[1], ]); tb <- table(cc$pick)
    data.frame(ai = cc$ai[1], arm = cc$arm[1], brand = names(tb), pick_cells = as.integer(tb), pick_share = as.integer(tb) / tot,
               situations = sapply(names(tb), function(b) length(unique(cc$situation[cc$pick == b])))) }))
  if (UNBLIND) { write.csv(ps[order(ps$ai, ps$arm, ps$situation), ], file.path(OUT, "per_situation.csv"), row.names = FALSE)
                 write.csv(pb[order(pb$ai, pb$arm, -pb$pick_cells), ], file.path(OUT, "per_brand.csv"), row.names = FALSE) }
})

# ---- 11. prior sensitivity (GLMM only): point Erho2 under four covariance priors; H2 claimed only if it holds under all four ----
if (ENGINE == "glmm") step("s11", {
  PRIORS <- list(default = NULL, "gamma(2, 0.5)" = quote(gamma(shape = 2, rate = 0.5)), "gamma(1, 0.1)" = quote(gamma(shape = 1, rate = 0.1)), "gamma(1, 1)" = quote(gamma(shape = 1, rate = 1)))
  for (ai in AIS) { est <- list()
    for (arm in ARMS) { x <- subset_rows(d[d$ai == ai & d$arm == arm, ])
      est[[arm]] <- sapply(names(PRIORS), function(pn) { vc <- tryCatch(if (is.null(PRIORS[[pn]])) fit_glmm(x) else fit_glmm_prior(x, PRIORS[[pn]]), error = function(e) NULL)
        if (is.null(vc) || !estimable(vc)) c(single = NA, design = NA) else c(single = unname(coefs(vc, 1, 1, N_E)["erho2"]), design = unname(coefs(vc, N_W, N_R, N_E)["erho2"])) }) }
    dsing <- est$commit["single", ] - est$one_shot_forced["single", ]; ddes <- est$commit["design", ] - est$one_shot_forced["design", ]
    h2 <- results$contrasts[[paste(ai, "commit", "one_shot_forced")]]
    robust <- function(dv, verdict) if (is.null(verdict) || is.na(verdict)) NA_character_ else if (verdict == "effect" && all(!is.na(dv)) && all(abs(dv) >= 0.10) && length(unique(sign(dv))) == 1) "effect (robust to prior)" else if (verdict == "effect") "effect under the default prior only: not claimed" else verdict
    results$prior_sensitivity[[ai]] <- list(ai = ai, single = lapply(est, function(m) as.list(m["single", ])), design = lapply(est, function(m) as.list(m["design", ])),
      commit_minus_forced_single = as.list(dsing), commit_minus_forced_design = as.list(ddes),
      h2_final_single = robust(dsing, h2$h2_single), h2_final_design = robust(ddes, h2$h2_design))
    cat(sprintf("  %-10s prior sensitivity: commit - forced single %s\n", ai, paste(sprintf("%.3f", dsing), collapse = " / ")))
  }
})

write_results(results, OUT)
if (is.null(ONLY) && file.exists(CKPT)) file.remove(CKPT)
