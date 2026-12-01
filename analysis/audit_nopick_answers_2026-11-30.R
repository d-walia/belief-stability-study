#!/usr/bin/env Rscript
# H1 with the no-pick answers left out, 2026-11-30 (exploratory diagnostic; the registered H1 values are unchanged).
# For the one-shot arm, per AI, the linear Erho2 for a single answer and at the registered design level (5 wordings x 3
# reruns) three ways: as registered (no pick counted as an answer), with the no-pick rows left out
# (analysis/audit_nopick_2026-10-11.R), and with every answer that makes no pick left out. The last subset is unbalanced
# and differs from the registered design, so it is not a new test of H1. $0, no API calls; prints to the console.
#   Rscript analysis/audit_nopick_answers_2026-11-30.R
# Output on the final data (answers, single answer, 15 askings):
#   openai     original 229 0.1297 0.4006 | rows left out 229 0.1959 0.5385 | answers left out 179 0.2992 0.6511
#   gemini     original 298 0.4116 0.8060 | rows left out 298 0.2457 0.6515 | answers left out 124 0.6067 0.8704
#   anthropic  original 291 0.4064 0.8165 | rows left out 291 0.1328 0.5134 | answers left out 109 0.4576 0.8392
suppressMessages(library(jsonlite))
source("analysis/reliability.R")
d <- answer_level(stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE))
d$brand <- as.character(d$brand)
d <- d[d$situation <= 20 & d$wording != "n" & d$floor05 == 1 & d$entered == 1, ]
stat <- function(z) {
  v <- fit_lmm(z)
  c(answers = length(unique(z$item_id)), single = unname(coefs(v, 1, 1, 1)["erho2"]), design = unname(coefs(v, 5, 3, 1)["erho2"]))
}
for (ai in c("openai", "gemini", "anthropic")) {
  x <- d[d$ai == ai & d$arm == "one_shot", ]
  picked <- unique(x$item_id[x$picked == 1 & x$brand != "__no_pick__"])
  cat(ai, "\n  original        ", round(stat(x), 4),
      "\n  rows left out   ", round(stat(x[x$brand != "__no_pick__", ]), 4),
      "\n  answers left out", round(stat(x[x$brand != "__no_pick__" & x$item_id %in% picked, ]), 4), "\n")
}
