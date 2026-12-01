#!/usr/bin/env Rscript
# H2 turn-1 subset with the same filter on both arms (post-hoc, 2026-10-11).
# The registered subset (results.md section 8) keeps commit cells whose opener named a brand, but filters forced cells
# on their own text, which always names one, so it drops commit cells only. Here a forced cell is kept only when the
# commit opener for the same situation x wording x rerun named a brand, so both arms cover the same askings.
# Linear single-answer Erho2, commit minus forced; situation bootstrap B = 500 (aligned situations across arms).
# Writes data/analysis/posthoc/audit_turn1_2026-10-11.{json,md}. $0, no API calls.
source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
d <- answer_level(d)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30, 31, 32) & d$floor05 == 1 & d$entered == 1, ]
key <- function(x) paste(x$ai, x$situation, x$wording, x$rerun)
cm <- unique(d[d$arm == "commit", c("ai", "situation", "wording", "rerun", "t1_entered")])
ok <- key(cm)[cm$t1_entered == 1]
est <- function(x) unname(coefs(fit_lmm(x), 1, 1, 1)["erho2"])
out <- list(); md <- c("# H2 turn-1 subset, same filter on both arms (2026-10-11, post-hoc)", "",
  "Both arms keep only the askings whose commit opener named a brand. Linear single-answer Erho2; 95% situation bootstrap, B = 500.", "",
  "| AI | askings kept (of 300) | forced | commit | commit minus forced [95% CI] | registered subset (commit cells only) |", "|---|---|---|---|---|---|")
reg <- fromJSON("data/analysis/results/results.json")$turn1
set.seed(7)
for (ai in c("openai", "gemini", "anthropic")) {
  x <- d[d$ai == ai & d$arm %in% c("commit", "one_shot_forced") & key(d) %in% ok, ]
  f <- est(x[x$arm == "one_shot_forced", ]); c1 <- est(x[x$arm == "commit", ])
  sits <- sort(unique(x$situation))
  bs <- unlist(parallel::mclapply(1:500, function(b) { set.seed(100 + b); pk <- sample(sits, length(sits), replace = TRUE)
    xb <- do.call(rbind, lapply(seq_along(pk), function(i) { y <- x[x$situation == pk[i], ]; y$situation <- paste0(pk[i], "_", i); y }))
    tryCatch(est(xb[xb$arm == "commit", ]) - est(xb[xb$arm == "one_shot_forced", ]), error = function(e) NA_real_) }, mc.cores = N_CORES))
  ci <- quantile(bs, c(.025, .975), na.rm = TRUE); n <- sum(cm$ai == ai & cm$t1_entered == 1)
  out[[ai]] <- list(askings_kept = n, forced = f, commit = c1, diff = c1 - f, ci95 = unname(ci), boot_failed = sum(is.na(bs)), registered_diff = reg[[ai]]$d_commit_forced)
  md <- c(md, sprintf("| %s | %d | %.3f | %.3f | %+.3f [%+.3f, %+.3f] | %+.3f |", ai, n, f, c1, c1 - f, ci[1], ci[2], reg[[ai]]$d_commit_forced))
}
write_json(out, "data/analysis/posthoc/audit_turn1_2026-10-11.json", auto_unbox = TRUE, pretty = TRUE, digits = 6)
writeLines(md, "data/analysis/posthoc/audit_turn1_2026-10-11.md"); cat(md, sep = "\n")
