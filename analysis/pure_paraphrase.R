#!/usr/bin/env Rscript
# EXPLORATORY (added 2026-10-03, after unblinding; see STUDY.md): consistency under purely cosmetic rewording.
# Same analysis as the registered primary, restricted to the two wordings that differ by one word ("best" vs "top",
# wordings a and a2), 20 main situations, entered answers, brand floor 5%. Compared with all five wordings.
suppressMessages(library(jsonlite)); source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
cells <- stream_in(file("data/analysis/cells.jsonl"), verbose = FALSE); cells$pick <- as.character(cells$pick)
main <- function(x) x[!x$situation %in% c(28, 30) & x$wording != "n", ]
d <- answer_level(main(d)); cells <- cells_from_rows(d, main(cells))   # one row per answer (majority, ties to A)
d <- d[d$floor05 == 1 & d$entered == 1, ]; cells <- cells[cells$entered == 1, ]
OUT <- "data/analysis/exploratory"; dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
f3 <- function(x) if (is.null(x) || is.na(x)) "NA" else sprintf("%.3f", x)
res <- list(); md <- c("# Exploratory: consistency under purely cosmetic rewording (wordings a and a2 only)\n",
  "Added after unblinding. Same model as the registered primary (penalized GLMM) and the linear comparison, restricted to the two wordings that differ by one word ('best' vs 'top'). 'Five wordings' columns repeat the registered primary for comparison. Single answer = one asking; the averaged value for a and a2 is over 2 wordings x 3 reruns.\n",
  "| AI | arm | GLMM single, a+a2 | GLMM single, five wordings | linear single, a+a2 | linear single, five wordings | alpha, a+a2 | alpha, five wordings |", "|---|---|---|---|---|---|---|---|")
for (ai in c("openai", "gemini", "anthropic")) {
  prim <- fromJSON(sprintf("data/analysis/results-glmm/%s/results.json", ai))$primary
  for (arm in c("one_shot", "one_shot_forced", "commit")) {
    x5 <- d[d$ai == ai & d$arm == arm, ]; x2 <- x5[x5$wording %in% c("a", "a2"), ]
    c2 <- cells[cells$ai == ai & cells$arm == arm & cells$wording %in% c("a", "a2"), ]; c5 <- cells[cells$ai == ai & cells$arm == arm, ]
    g2 <- tryCatch(coefs(fit_glmm(x2), 1, 1, 1)["erho2"], error = function(e) NA); g2d <- tryCatch(coefs(fit_glmm(x2), 2, 3, 1, 1)["erho2"], error = function(e) NA)
    l2 <- tryCatch(coefs(fit_lmm(x2), 1, 1, 1)["erho2"], error = function(e) NA); l5 <- tryCatch(coefs(fit_lmm(x5), 1, 1, 1)["erho2"], error = function(e) NA)
    a2 <- alpha_askings(c2); a5 <- prim[[paste(ai, arm)]]$alpha; g5 <- prim[[paste(ai, arm)]]$erho2_single
    res[[paste(ai, arm)]] <- list(ai = ai, arm = arm, glmm_single_a_a2 = unname(g2), glmm_design_2x3_a_a2 = unname(g2d), glmm_single_five = g5,
                                  lmm_single_a_a2 = unname(l2), lmm_single_five = unname(l5), alpha_a_a2 = a2, alpha_five = a5)
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s |", ai, arm, f3(g2), f3(g5), f3(l2), f3(l5), f3(a2), f3(a5)))
  }
}
write_json(res, file.path(OUT, "pure_paraphrase.json"), auto_unbox = TRUE, pretty = TRUE, na = "null"); writeLines(md, file.path(OUT, "pure_paraphrase.md"))
cat(paste(md, collapse = "\n"), "\n")
