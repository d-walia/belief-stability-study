#!/usr/bin/env Rscript
# Addendum positive controls (ADDENDUM-CONTROLS.md): commit-arm Erho2 per situation (31, 32) per AI, registered statistic
# = primary (penalized GLMM) Erho2 at the design level 5x3, pass at >= 0.80; single-answer and linear values beside it.
# A situation where one brand is picked in every commit answer is scored 1. Pulls situations 28 and 30 from the main
# GLMM results when present, so all four controls sit in one table.
suppressMessages(library(jsonlite)); source("analysis/reliability.R")
OUT <- "data/analysis/controls-addendum"
d <- stream_in(file(file.path(OUT, "dataset.jsonl")), verbose = FALSE); d$brand <- as.character(d$brand)
d <- answer_level(d[d$arm == "commit", ]); d <- d[d$floor05 == 1 & d$entered == 1, ]   # one row per answer (majority, ties to A)
res <- list()
# "32nob": situation 32 without wording b (sensitivity: its "keep our drawings in one place" wording pulled in document tools);
# 4 wordings (a, a2, c, d) on 3 base wordings (a twice), so the design version uses n_w = 4, n_wb = 16/6
NW <- c("31" = 5, "32" = 5, "32nob" = 4); NWB <- c("31" = 25 / 7, "32" = 25 / 7, "32nob" = 16 / 6)   # effective base counts (reliability.R header)
for (ai in c("openai", "gemini", "anthropic")) for (s in c("31", "32", "32nob")) {
  x <- d[d$ai == ai & d$situation == as.integer(substr(s, 1, 2)), ]; if (s == "32nob") x <- x[x$wording != "b", ]; k <- paste(ai, s)
  if (!nrow(x)) { res[[k]] <- list(ai = ai, situation = s, note = "no rows"); next }
  picks <- tapply(x$picked, x$brand, function(v) length(unique(v)) == 1)
  top <- { p <- x[x$picked == 1, ]; tb <- sort(table(p$brand), decreasing = TRUE); paste(sprintf("%s %d", names(tb), as.integer(tb)), collapse = ", ") }
  # transparent companion measure: share of commit answers (all extractor cells) whose pick is the modal brand
  cc <- x[x$picked == 1, ]; modal <- if (nrow(cc)) max(table(cc$brand)) / length(unique(x$item_id)) else NA
  if (all(picks)) { res[[k]] <- list(ai = ai, situation = s, glmm_design = 1, glmm_single = 1, lmm_design = 1, lmm_single = 1, constant = TRUE, commit_picks = top, modal_share = modal); next }
  g <- tryCatch(fit_glmm(x), error = function(e) NULL); l <- tryCatch(fit_lmm(x), error = function(e) NULL)
  res[[k]] <- list(ai = ai, situation = s, constant = FALSE, commit_picks = top, modal_share = modal,
                   glmm_estimable = !is.null(g) && estimable(g),
                   glmm_single = if (is.null(g) || !estimable(g)) NA else unname(coefs(g, 1, 1, 1)["erho2"]), glmm_design = if (is.null(g) || !estimable(g)) NA else unname(coefs(g, NW[[s]], 3, 1, NWB[[s]])["erho2"]),
                   lmm_single = if (is.null(l)) NA else unname(coefs(l, 1, 1, 1)["erho2"]), lmm_design = if (is.null(l)) NA else unname(coefs(l, NW[[s]], 3, 1, NWB[[s]])["erho2"]))
}
f3 <- function(x) { x <- suppressWarnings(as.numeric(unlist(x))); if (!length(x) || is.na(x[1])) "NA" else sprintf("%.3f", x[1]) }
md <- c("# Positive controls: registered (28, 30) and addendum (31, 32)\n",
        "Single-situation latent (GLMM) fits separate easily; a fit with any logit-scale component above 25 is shown as n.e. (not estimable). Linear values and the modal-brand share are shown beside it.\n",
        "Commit arm, primary Erho2 (penalized GLMM) at the design level 5x3, pass at >= 0.80; single-answer and linear beside it. Situations 31 and 32 were added after unblinding by the rule in ADDENDUM-CONTROLS.md (tag v4.5-addendum-controls, pushed before collection).\n",
        "| AI | situation | GLMM design 5x3 | pass | GLMM single | linear design | linear single | modal-brand share | commit picks (majority label) |", "|---|---|---|---|---|---|---|---|---|")
for (ai in c("openai", "gemini", "anthropic")) {
  mp <- sprintf("data/analysis/results-glmm/%s/results.json", ai)
  if (file.exists(mp)) { ct <- fromJSON(mp)$controls[[ai]]
    for (s in c(28, 30)) md <- c(md, sprintf("| %s | %d (registered) | %s | %s | %s | %s | | %s | |", ai, s, f3(ct[[sprintf("positive_%d_design", s)]]), if (isFALSE(ct[[sprintf("positive_%d_estimable", s)]])) "n.e." else if (isTRUE(ct[[sprintf("positive_%d_design", s)]] >= 0.80)) "yes" else "no", f3(ct[[sprintf("positive_%d_single", s)]]), f3(ct[[sprintf("positive_%d_lmm_design", s)]]), f3(ct[[sprintf("positive_%d_modal", s)]]))) }
  for (s in c("31", "32", "32nob")) { r <- res[[paste(ai, s)]]
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s | %s |", ai, if (s == "32nob") "32 without wording b (sensitivity)" else paste(s, "(addendum)"), if (isFALSE(r$glmm_estimable)) "n.e." else f3(r$glmm_design), if (isFALSE(r$glmm_estimable)) "n.e." else if (isTRUE(r$glmm_design >= 0.80)) "yes" else "no", if (isFALSE(r$glmm_estimable)) "n.e." else f3(r$glmm_single), f3(r$lmm_design), f3(r$lmm_single), f3(r$modal_share), if (is.null(r$commit_picks)) "" else r$commit_picks)) }
}
write_json(res, file.path(OUT, "controls.json"), auto_unbox = TRUE, pretty = TRUE, na = "null"); writeLines(md, file.path(OUT, "controls.md"))
cat(paste(md, collapse = "\n"), "\n")
