#!/usr/bin/env Rscript
# Read-only convergence check of the main GLMM for all 9 AI x arm cells (added 2026-10-05 after the PC cross-machine check).
# Run from the repo root:  Rscript portability/diagnostics/check_all_groups.R [n_cores]     Writes nothing to the repo.
# Same data prep as portability/fingerprint.R and the same model as fit_glmm(); only the search changes:
#   A  = fit_glmm's setting (bobyqa, maxfun 2e4)
#   B  = Nelder-Mead, long search;  C = bobyqa restarted from B;  R1, R2 = random starts (Nelder-Mead, then bobyqa)
# Every endpoint is scored on the same penalized objective (devfun of A). "best" = lowest objective found.
suppressMessages({ library(jsonlite); library(blme); library(parallel) }); source("analysis/reliability.R")
args <- commandArgs(trailingOnly = TRUE); cores <- if (length(args)) as.integer(args[1]) else 4
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
cells <- stream_in(file("data/analysis/cells.jsonl"), verbose = FALSE); cells$pick <- as.character(cells$pick)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30), ]; cells <- cells[cells$wording != "n" & !cells$situation %in% c(28, 30), ]
d <- answer_level(d); cells <- cells_from_rows(d, cells); d <- d[d$floor05 == 1 & d$entered == 1, ]; cells <- cells[cells$entered == 1, ]

check_cell <- function(ai, arm) {
  x <- prep(d[d$ai == ai & d$arm == arm, ]); f <- formula_for(x, FORMULA_GLMM)
  ctl <- function(opt, maxfun) glmerControl(check.conv.singular = "ignore", calc.derivs = TRUE, optimizer = opt, optCtrl = list(maxfun = maxfun))
  fit <- function(opt, start = NULL, maxfun = 1e5) tryCatch(suppressWarnings(suppressMessages(
    bglmer(f, data = x, family = binomial, nAGQ = 1, start = start, control = ctl(opt, maxfun)))), error = function(e) NULL)
  A <- suppressWarnings(suppressMessages(bglmer(f, data = x, family = binomial, nAGQ = 1, control = ctl("bobyqa", 2e4))))
  dvf <- update(A, devFunOnly = TRUE)
  st <- function(m) list(theta = getME(m, "theta"), fixef = fixef(m))
  info <- function(m) { vc <- vc_of(m); vc["residual"] <- pi^2 / 3; g <- m@optinfo$derivs$gradient
    c(obj = dvf(m@optinfo$val), grad = if (is.null(g)) NA else max(abs(g)), evals = m@optinfo$feval,
      erho2 = unname(coefs(vc, 1, 1, 1)["erho2"]), erho2_design = unname(coefs(vc, 5, 3, 1)["erho2"]),
      maxvc = max(vc[names(vc) != "residual"]), estimable = estimable(vc)) }
  B <- fit("Nelder_Mead"); C <- if (!is.null(B)) fit("bobyqa", st(B)) else NULL
  th0 <- getME(if (is.null(B)) A else B, "theta"); fe0 <- fixef(if (is.null(B)) A else B)
  R <- lapply(1:2, function(i) { set.seed(100 + i)
    s <- list(theta = pmax(th0 * exp(rnorm(length(th0), 0, 0.7)), 1e-3) + (th0 == 0) * runif(length(th0), 0, 0.5), fixef = fe0)
    a <- fit("Nelder_Mead", s); if (is.null(a)) NULL else { b <- fit("bobyqa", st(a)); if (is.null(b)) a else b } })
  runs <- Filter(Negate(is.null), c(list(A = A, B = B, C = C), setNames(R, c("R1", "R2"))))
  tab <- do.call(rbind, lapply(runs, info)); best <- tab[which.min(tab[, "obj"]), ]
  list(ai = ai, arm = arm, alpha = alpha_askings(cells[cells$ai == ai & cells$arm == arm, ]),
       linear = unname(coefs(fit_lmm(d[d$ai == ai & d$arm == arm, ]), 1, 1, 1)["erho2"]),
       runs = tab, study = tab["A", ], best = best, n_agree = sum(abs(tab[, "obj"] - best["obj"]) < 0.01))
}
grid <- expand.grid(arm = c("one_shot", "one_shot_forced", "commit"), ai = c("openai", "gemini", "anthropic"), stringsAsFactors = FALSE)
cat("checking 9 cells on", cores, "cores (roughly 30-90 minutes)...\n")
res <- mclapply(seq_len(nrow(grid)), function(i) check_cell(grid$ai[i], grid$arm[i]), mc.cores = cores, mc.preschedule = FALSE)

cat("\n=== per-cell detail (obj = penalized objective, lower is better; grad = max|gradient|) ===\n")
for (r in res) { if (inherits(r, "try-error")) { cat("\nERROR:", r, "\n"); next }
  cat(sprintf("\n%s %s\n", r$ai, r$arm)); print(round(r$runs, 4)) }
cat("\n=== summary ===\n")
cat(sprintf("%-10s %-16s %6s %6s | %8s %8s %6s | %8s %8s %6s %5s | %s\n", "ai", "arm", "alpha", "linear",
            "study", "study", "study", "best", "best", "best", "agree", "verdict"))
cat(sprintf("%-10s %-16s %6s %6s | %8s %8s %6s | %8s %8s %6s %5s |\n", "", "", "", "", "Erho2", "maxvc", "est", "Erho2", "maxvc", "est", "/runs"))
for (r in res) { if (inherits(r, "try-error")) next
  s <- r$study; b <- r$best; gap <- s["obj"] - b["obj"]
  verdict <- if (gap < 0.01) "study fit converged" else sprintf("study fit stopped early (objective %.2f above best)", gap)
  verdict <- paste0(verdict, if (b["estimable"] == 1) "; best fit estimable" else "; best fit NOT ESTIMABLE (component > 25)")
  cat(sprintf("%-10s %-16s %6.3f %6.3f | %8.3f %8.2f %6s | %8.3f %8.2f %6s %2d/%-2d | %s\n", r$ai, r$arm, r$alpha, r$linear,
              s["erho2"], s["maxvc"], s["estimable"] == 1, b["erho2"], b["maxvc"], b["estimable"] == 1, r$n_agree, nrow(r$runs), verdict)) }
cat("\nCHECK-ALL-DONE\n")
