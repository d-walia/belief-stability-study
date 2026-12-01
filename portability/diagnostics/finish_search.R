# Read-only extended search for the anthropic one_shot GLMM (2026-10-05). Run from the repo root: Rscript portability/diagnostics/finish_search.R
# Read-only: does the anthropic one_shot GLMM have a real bottom? Same model as fit_glmm(); only the search changes.
suppressMessages({ library(jsonlite); library(blme); library(parallel) }); source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30), ]; d <- answer_level(d); d <- d[d$floor05 == 1 & d$entered == 1, ]
x <- prep(d[d$ai == "anthropic" & d$arm == "one_shot", ]); f <- formula_for(x, FORMULA_GLMM)
fit <- function(opt, start = NULL, maxfun = 1e5) suppressWarnings(suppressMessages(bglmer(f, data = x, family = binomial, nAGQ = 1, start = start,
  control = glmerControl(check.conv.singular = "ignore", calc.derivs = TRUE, optimizer = opt, optCtrl = list(maxfun = maxfun)))))
base <- suppressWarnings(suppressMessages(bglmer(f, data = x, family = binomial, nAGQ = 1,
  control = glmerControl(check.conv.singular = "ignore", calc.derivs = TRUE, optimizer = "bobyqa", optCtrl = list(maxfun = 2e4)))))
dvf <- update(base, devFunOnly = TRUE)
summ <- function(label, m) { vc <- vc_of(m); vc["residual"] <- pi^2 / 3; g <- m@optinfo$derivs$gradient
  sprintf("%-38s score %9.4f  max|slope| %.1e  steps %5d  Erho2 %.4f  largest variance %6.2f  estimable %s", label, dvf(m@optinfo$val),
          if (is.null(g)) NA else max(abs(g)), m@optinfo$feval, coefs(vc, 1, 1, 1)["erho2"], max(vc[names(vc) != "residual"]), estimable(vc)) }
st <- function(m) list(theta = getME(m, "theta"), fixef = fixef(m))
cat(summ("A. bobyqa, study settings", base), "\n")
nm <- fit("Nelder_Mead"); cat(summ("B. Nelder-Mead, long search", nm), "\n")
r1 <- fit("bobyqa", st(nm)); cat(summ("C. bobyqa restarted from B", r1), "\n")
r2 <- fit("Nelder_Mead", st(r1)); cat(summ("D. Nelder-Mead restarted from C", r2), "\n")
# 6 random starting points, each searched with Nelder-Mead then polished with bobyqa
th0 <- getME(nm, "theta")
res <- mclapply(1:6, function(i) { set.seed(100 + i); s <- list(theta = pmax(th0 * exp(rnorm(length(th0), 0, 0.7)), ifelse(th0 == 0, 0, 1e-3)) + (th0 == 0) * runif(length(th0), 0, 0.5), fixef = fixef(nm))
  a <- tryCatch(fit("Nelder_Mead", s), error = function(e) NULL); if (is.null(a)) return(sprintf("start %d failed", i))
  b <- tryCatch(fit("bobyqa", st(a)), error = function(e) a); summ(sprintf("E%d. random start %d (NM, then bobyqa)", i, i), b) }, mc.cores = 5)
cat(unlist(res), sep = "\n"); cat("FINISH-DONE\n")
