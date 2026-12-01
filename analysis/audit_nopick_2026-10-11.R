#!/usr/bin/env Rscript
# H1 and the no-pick row, 2026-10-11 (post-hoc sensitivity; the registered H1 values are unchanged).
# For the one-shot arm, per AI: the registered design-level linear Erho2 (5 wordings x 3 reruns, no pick counted as
# an answer), the same value with the no-pick rows left out, and a no-brand-preference null: every answer keeps its
# no-pick status, and every real pick is moved to a brand drawn uniformly over the situation's grid brands (the answer's rows).
# 20 null replicates. Writes data/analysis/posthoc/audit_nopick_2026-10-11.{json,md}. $0, no API calls.
#   Rscript analysis/audit_nopick_2026-10-11.R
source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
d <- answer_level(d)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30, 31, 32), ]
x0 <- d[d$arm == "one_shot" & d$floor05 == 1 & d$entered == 1, ]
des <- function(x) { vc <- fit_lmm(x); c(single = unname(coefs(vc, 1, 1, 1)["erho2"]), design = unname(coefs(vc, 5, 3, 1)["erho2"])) }
set.seed(11); out <- list(); md <- c("# H1 and the no-pick row (2026-10-11, post-hoc)", "",
  "One-shot arm, linear Erho2, design = 5 wordings x 3 reruns (the registered H1 unit). Null: same no-pick answers, real picks moved to a random brand from the answer's own brand rows (no brand preference), 20 replicates.", "",
  "| AI | no-pick rate | registered (no pick counted) | no-pick rows left out | null mean [min, max] |", "|---|---|---|---|---|")
for (ai in c("openai", "gemini", "anthropic")) {
  x <- x0[x0$ai == ai, ]
  w <- des(x); wo <- des(x[x$brand != "__no_pick__", ])
  nulls <- replicate(20, { y <- x
    for (iid in unique(y$item_id[y$brand != "__no_pick__" & y$picked == 1])) {
      idx <- which(y$item_id == iid & y$brand != "__no_pick__"); y$picked[idx] <- 0; y$picked[idx[sample.int(length(idx), 1)]] <- 1 }
    des(y)["design"] })
  np <- mean(x$picked[x$brand == "__no_pick__"])
  out[[ai]] <- list(nopick_rate = np, with = as.list(w), without = as.list(wo), null_design = list(mean = mean(nulls), min = min(nulls), max = max(nulls)))
  md <- c(md, sprintf("| %s | %.2f | %.3f | %.3f | %.3f [%.3f, %.3f] |", ai, np, w[["design"]], wo[["design"]], mean(nulls), min(nulls), max(nulls)))
}
dir.create("data/analysis/posthoc", showWarnings = FALSE)
write_json(out, "data/analysis/posthoc/audit_nopick_2026-10-11.json", auto_unbox = TRUE, pretty = TRUE, digits = 6)
writeLines(md, "data/analysis/posthoc/audit_nopick_2026-10-11.md"); cat(md, sep = "\n")
