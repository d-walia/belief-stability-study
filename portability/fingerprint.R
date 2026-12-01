#!/usr/bin/env Rscript
# Cross-machine check (added 2026-10-05). On the reference Mac:  Rscript portability/fingerprint.R --write
# On another machine:  Rscript portability/fingerprint.R --compare   (exit 0 = PASS, exit 1 = STOP, do not run)
# 1. environment: R and package versions must equal the reference
# 2. inputs: MD5 of every input file the run reads (line endings normalised for code, raw bytes for data)
# 3. numbers: GLMM and linear coefficients for all 9 AI x arm cells, alpha, and 20 seeded bootstrap replicates
#    for two cells, computed serially so the result does not depend on the number of cores
suppressMessages(library(jsonlite)); source("analysis/reliability.R")
args <- commandArgs(trailingOnly = TRUE); REF <- "portability/reference.json"
PKGS <- c("lme4", "blme", "jsonlite", "Matrix", "minqa", "nloptr")
INPUTS <- c("data/analysis/dataset.jsonl", "data/analysis/cells.jsonl", "data/analysis/tier-free/dataset.jsonl", "data/analysis/tier-free/cells.jsonl",
            "data/analysis/tier-top/dataset.jsonl", "data/analysis/tier-top/cells.jsonl", "data/analysis/controls-addendum/dataset.jsonl",
            "data/analysis/controls-addendum/cells.jsonl", "data/answers.jsonl", "data/tier-free/answers.jsonl", "data/tier-top/answers.jsonl", "data/tiers/tiers.json", "data/aliases.json")
CODE <- c(file.path("analysis", c("run_analysis.R", "reliability.R", "tier_check_modelfree.R", "pure_paraphrase.R", "addendum_controls.R", "run_final_2026-10-05.sh")))
md5_code <- function(f) { x <- gsub("\r\n", "\n", readChar(f, file.size(f), useBytes = TRUE), fixed = TRUE); tf <- tempfile(); writeChar(x, tf, eos = NULL, useBytes = TRUE); unname(tools::md5sum(tf)) }
env <- list(R = paste(R.version$major, R.version$minor, sep = "."), packages = setNames(lapply(PKGS, function(p) as.character(packageVersion(p))), PKGS),
            blas = tryCatch(extSoftVersion()[["BLAS"]], error = function(e) NA), os = R.version$platform)
inputs <- setNames(lapply(INPUTS, function(f) if (file.exists(f)) unname(tools::md5sum(f)) else "MISSING"), INPUTS)
code <- setNames(lapply(CODE, function(f) if (file.exists(f)) md5_code(f) else "MISSING"), CODE)
cat("computing numbers (about 2-4 minutes)...\n")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
cells <- stream_in(file("data/analysis/cells.jsonl"), verbose = FALSE); cells$pick <- as.character(cells$pick)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30), ]; cells <- cells[cells$wording != "n" & !cells$situation %in% c(28, 30), ]
d <- answer_level(d); cells <- cells_from_rows(d, cells); d <- d[d$floor05 == 1 & d$entered == 1, ]; cells <- cells[cells$entered == 1, ]
num <- list()
for (ai in c("openai", "gemini", "anthropic")) for (arm in c("one_shot", "one_shot_forced", "commit")) {
  x <- d[d$ai == ai & d$arm == arm, ]; g <- fit_glmm(x); l <- fit_lmm(x)
  num[[paste(ai, arm)]] <- list(glmm_single = unname(coefs(g, 1, 1, 1)["erho2"]), glmm_design = unname(coefs(g, 5, 3, 1)["erho2"]),
    lmm_single = unname(coefs(l, 1, 1, 1)["erho2"]), lmm_design = unname(coefs(l, 5, 3, 1)["erho2"]), alpha = alpha_askings(cells[cells$ai == ai & cells$arm == arm, ])) }
N_CORES <- 1
for (k in list(c("openai", "commit"), c("gemini", "one_shot_forced"))) { x <- d[d$ai == k[1] & d$arm == k[2], ]
  num[[paste("boot", k[1], k[2])]] <- as.list(boot_situations(x, function(z) { v <- fit_glmm(z); unname(coefs(v, 1, 1, 1)["erho2"]) }, B = 20)) }
me <- list(env = env, inputs = inputs, code = code, numbers = num, made = format(Sys.time(), "%F %T %Z"))
if ("--write" %in% args) { write_json(me, REF, auto_unbox = TRUE, pretty = TRUE, digits = NA); cat("wrote", REF, "\n"); quit(status = 0) }
ref <- fromJSON(REF, simplifyVector = FALSE); fail <- character(0); warn <- character(0)
if (!identical(env$R, ref$env$R)) fail <- c(fail, sprintf("R version %s (reference %s)", env$R, ref$env$R))
for (p in PKGS) if (!identical(env$packages[[p]], ref$env$packages[[p]])) fail <- c(fail, sprintf("package %s %s (reference %s)", p, env$packages[[p]], ref$env$packages[[p]]))
for (f in INPUTS) if (!identical(inputs[[f]], ref$inputs[[f]])) fail <- c(fail, sprintf("input file differs or missing: %s", f))
for (f in CODE) if (!identical(code[[f]], ref$code[[f]])) fail <- c(fail, sprintf("code file differs or missing: %s", f))
TOL <- c(alpha = 1e-9, lmm_single = 1e-4, lmm_design = 1e-4, glmm_single = 2e-3, glmm_design = 2e-3)
worst <- 0
for (k in names(ref$numbers)) { a <- unlist(num[[k]]); b <- unlist(ref$numbers[[k]])
  if (startsWith(k, "boot")) { dd <- abs(a - b); dd[is.na(a) & is.na(b)] <- 0; worst <- max(worst, dd, na.rm = TRUE)
    cat(sprintf("  %-28s max |diff| over 20 replicates %.2e\n", k, max(dd, na.rm = TRUE))); if (any(is.na(dd)) || max(dd, na.rm = TRUE) > 5e-3) fail <- c(fail, sprintf("bootstrap replicates differ: %s", k)) }
  else for (s in names(TOL)) { dd <- abs(a[[s]] - b[[s]]); cat(sprintf("  %-28s %-12s this %.6f  Mac %.6f  diff %.1e\n", k, s, a[[s]], b[[s]], dd))
    if (!is.finite(dd) || dd > TOL[[s]]) fail <- c(fail, sprintf("%s %s differs by %.1e (tolerance %.0e)", k, s, dd, TOL[[s]])) } }
cat(sprintf("\nBLAS here: %s | Mac: %s\n", env$blas, ref$env$blas))
if (length(fail)) { cat("\nSTOP - do not run. Differences:\n", paste(" -", fail, collapse = "\n"), "\n"); quit(status = 1) }
cat("\nPASS - environment, inputs, code and numbers match the Mac reference.\n"); quit(status = 0)
