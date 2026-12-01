#!/usr/bin/env Rscript
# Model-free companion to tier_check.R (added 2026-10-04 after the GPT-5.6 Luna commit value of 0.08 on the GLMM):
# same six situations, same two extractors, wording n excluded; per comparison and arm: Krippendorff's alpha, the linear
# single-answer Erho2, the share of answers picking the modal brand, the no-pick rate and median answer length.
suppressMessages(library(jsonlite)); source("analysis/reliability.R")
SIX <- c(1, 4, 6, 10, 13, 16); ARMS <- c("one_shot", "one_shot_forced", "commit")
ld <- function(dir) { d <- stream_in(file(file.path(dir, "dataset.jsonl")), verbose = FALSE); d$brand <- as.character(d$brand)
  c <- stream_in(file(file.path(dir, "cells.jsonl")), verbose = FALSE); c$pick <- as.character(c$pick)
  keep <- function(x) x[x$situation %in% SIX & x$wording != "n" & x$extractor %in% c("claude", "haiku"), ]
  d <- answer_level(keep(d)); list(d = d, c = cells_from_rows(d, keep(c))) }   # one row per answer (majority of the two extractors, ties to A)
paid <- ld("data/analysis"); free <- ld("data/analysis/tier-free"); top <- ld("data/analysis/tier-top")
ans <- function(f) { a <- lapply(readLines(f), fromJSON); data.frame(ai = sapply(a, `[[`, "ai"), arm = sapply(a, `[[`, "arm"), sit = sapply(a, `[[`, "situation"), len = sapply(a, function(r) nchar(r$response %||% ""))) }
`%||%` <- function(a, b) if (is.null(a)) b else a
A <- list(paid = ans("data/answers.jsonl"), free = ans("data/tier-free/answers.jsonl"), top = ans("data/tier-top/answers.jsonl"))
one <- function(D, ai, arm, src) {
  x <- D$d[D$d$ai == ai & D$d$arm == arm & D$d$floor05 == 1 & D$d$entered == 1, ]; cc <- D$c[D$c$ai == ai & D$c$arm == arm, ]
  ce <- cc[cc$entered == 1, ]; pk <- ce$pick[ce$pick != "__no_pick__"]
  modal <- mean(sapply(split(ce, ce$situation), function(s) { p <- s$pick; max(table(p)) / length(p) }))
  a <- A[[src]]; L <- median(a$len[a$ai == ai & a$arm == arm & a$sit %in% SIX])
  c(alpha = alpha_askings(ce), linear = tryCatch(unname(coefs(fit_lmm(x), 1, 1, 1)["erho2"]), error = function(e) NA),
    modal = modal, nopick = mean(cc$pick == "__no_pick__"), median_len = L) }
rows <- list(); md <- c("# Tier check, model-free companion (six situations; extractors Sonnet 5 + Haiku 4.5)\n",
  "| comparison | arm | alpha paid | alpha other | linear paid | linear other | modal-brand share paid | other | no-pick paid | other | median answer length paid | other |", "|---|---|---|---|---|---|---|---|---|---|---|---|")
f3 <- function(x) ifelse(is.na(x), "NA", sprintf("%.3f", x))
for (cp in list(list("openai", free, "free", "gpt-5.6-sol vs gpt-5.6-luna"), list("gemini", free, "free", "gemini-3.8-flash vs gemini-3.5-flash"), list("anthropic", top, "top", "claude-sonnet-5 vs claude-opus-5-5 (exploratory)")))
  for (arm in ARMS) { p <- one(paid, cp[[1]], arm, "paid"); o <- one(cp[[2]], cp[[1]], arm, cp[[3]]); rows[[paste(cp[[1]], arm)]] <- list(paid = as.list(p), other = as.list(o))
    md <- c(md, sprintf("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %d | %d |", cp[[4]], arm, f3(p["alpha"]), f3(o["alpha"]), f3(p["linear"]), f3(o["linear"]), f3(p["modal"]), f3(o["modal"]), f3(p["nopick"]), f3(o["nopick"]), as.integer(p["median_len"]), as.integer(o["median_len"]))) }
write_json(rows, "data/analysis/tier-check/tier_check_modelfree.json", auto_unbox = TRUE, pretty = TRUE, na = "null"); writeLines(md, "data/analysis/tier-check/tier_check_modelfree.md")
cat(paste(md, collapse = "\n"), "\n")
