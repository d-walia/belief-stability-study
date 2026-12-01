#!/usr/bin/env Rscript
# Read-only convergence diagnostics for the two fits that differed between the Mac and the Windows/WSL PC
# in portability/fingerprint.R --compare (2026-10-05). Writes nothing; run from the repo root:
#   Rscript /path/to/glmm_diagnostics.R
# Same data prep as fingerprint.R. Same model as fit_glmm(), but with derivatives and warnings switched back on,
# then refit with other optimizers: if they reach the same deviance but different Erho2, the likelihood is flat there.
suppressMessages({ library(jsonlite); library(blme) }); source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
cells <- stream_in(file("data/analysis/cells.jsonl"), verbose = FALSE); cells$pick <- as.character(cells$pick)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30), ]; cells <- cells[cells$wording != "n" & !cells$situation %in% c(28, 30), ]
d <- answer_level(d); cells <- cells_from_rows(d, cells); d <- d[d$floor05 == 1 & d$entered == 1, ]
ref <- fromJSON("portability/reference.json", simplifyVector = FALSE)

fit_diag <- function(x, optimizer) {
  x <- prep(x); w <- character(0)
  m <- withCallingHandlers(suppressMessages(bglmer(formula_for(x, FORMULA_GLMM), data = x, family = binomial, nAGQ = 1,
         control = glmerControl(check.conv.singular = "ignore", calc.derivs = TRUE, optimizer = optimizer, optCtrl = list(maxfun = 2e4)))),
         warning = function(e) { w <<- c(w, conditionMessage(e)); invokeRestart("muffleWarning") })
  vc <- vc_of(m); vc["residual"] <- pi^2 / 3
  g <- m@optinfo$derivs$gradient
  list(m = m, vc = vc, erho2 = unname(coefs(vc, 1, 1, 1)["erho2"]), dev = deviance(m),
       grad = if (is.null(g)) NA else max(abs(g)), singular = isSingular(m), warn = unique(c(w, unlist(m@optinfo$conv$lme4$messages))))
}
report <- function(label, x) {
  cat("\n==========", label, "==========\n")
  for (opt in c("bobyqa", "Nelder_Mead", "nloptwrap")) {
    f <- tryCatch(fit_diag(x, opt), error = function(e) { cat(sprintf("  %-12s ERROR %s\n", opt, conditionMessage(e))); NULL })
    if (is.null(f)) next
    cat(sprintf("  %-12s Erho2 %.6f  deviance %.4f  max|gradient| %.2e  singular %s\n", opt, f$erho2, f$dev, f$grad, f$singular))
    if (length(f$warn)) cat(paste0("               warning: ", f$warn, "\n"), sep = "")
    if (opt == "bobyqa") { cat("               variance components (bobyqa):\n"); print(round(f$vc, 4)) }
  }
}

# 1. anthropic one_shot (glmm_single 0.686830 on the Mac, 0.694637 on the PC)
x <- d[d$ai == "anthropic" & d$arm == "one_shot", ]
cat(sprintf("Mac reference glmm_single for anthropic one_shot: %.6f\n", ref$numbers[["anthropic one_shot"]]$glmm_single))
report("anthropic one_shot", x)

# 2. gemini one_shot_forced bootstrap: rebuild the 20 replicates exactly as boot_situations() does, find the one that moves
x <- d[d$ai == "gemini" & d$arm == "one_shot_forced", ]; sits <- unique(x$situation)
resample <- function(b) { set.seed(1 + b); pick <- sample(sits, length(sits), replace = TRUE)
  do.call(rbind, lapply(seq_along(pick), function(i) { y <- x[x$situation == pick[i], ]; y$situation <- paste0(pick[i], "_", i); y })) }
mac <- unlist(ref$numbers[["boot gemini one_shot_forced"]])
here <- sapply(1:20, function(b) tryCatch(unname(coefs(fit_glmm(resample(b)), 1, 1, 1)["erho2"]), error = function(e) NA_real_))
cat("\n========== gemini one_shot_forced bootstrap, replicate by replicate ==========\n")
print(data.frame(replicate = 1:20, this_machine = round(here, 6), mac = round(mac, 6), diff = signif(abs(here - mac), 2)))
worst <- which.max(abs(here - mac))
report(sprintf("gemini one_shot_forced bootstrap replicate %d (largest difference)", worst), resample(worst))
