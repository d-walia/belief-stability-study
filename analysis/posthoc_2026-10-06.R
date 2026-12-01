#!/usr/bin/env Rscript
# Post-hoc tables added 2026-10-06 after the final recompute (STUDY.md 2026-10-05/06). No new data, no API, no change to
# any registered output. Reads the final data and the saved bootstrap replicates; writes data/analysis/posthoc/.
#   1. H2 (commit - one_shot_forced) on alpha and the linear coefficient: aligned-bootstrap 95% interval, bias-corrected
#      interval, 90% interval for the equivalence test at +-0.10 (TOST), jackknife SE over situations; pooled across AIs
#   2. Plain agreement table: pairwise agreement of the 15 askings, modal-brand share, no-pick rate, per AI x arm
#   3. Tier check on alpha and the linear coefficient (the registered GLMM version is not estimable): other-tier value
#      against the paid-tier 95% bootstrap interval, six situations, extractors Sonnet 5 + Haiku 4.5
#   Rscript analysis/posthoc_2026-10-06.R [--B 2000]
suppressMessages(library(jsonlite)); source("analysis/reliability.R")
args <- commandArgs(trailingOnly = TRUE); B <- { i <- match("--B", args); if (is.na(i)) 2000L else as.integer(args[i + 1]) }
OUT <- "data/analysis/posthoc"; dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
AIS <- c("openai", "gemini", "anthropic"); ARMS <- c("one_shot", "one_shot_forced", "commit")
f3 <- function(x) ifelse(is.na(x), "NA", sprintf("%.3f", x)); fs <- function(x) ifelse(is.na(x), "NA", sprintf("%+.3f", x))
q <- function(v, p) { v <- v[is.finite(v)]; if (length(v) < 2) rep(NA_real_, length(p)) else unname(quantile(v, p)) }
bc <- function(reps, est) { reps <- reps[is.finite(reps)]; if (length(reps) < 2 || !is.finite(est)) return(c(NA, NA))
  z0 <- qnorm(min(max(mean(reps < est) + 0.5 * mean(reps == est), 1e-4), 1 - 1e-4)); unname(quantile(reps, pnorm(2 * z0 + qnorm(c(.025, .975))))) }

# ---- main data, exactly as the final run prepares it -----------------------------------------------------------
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
cells <- stream_in(file("data/analysis/cells.jsonl"), verbose = FALSE); cells$pick <- as.character(cells$pick)
d <- d[d$wording != "n" & !d$situation %in% c(28, 30), ]; cells <- cells[cells$wording != "n" & !cells$situation %in% c(28, 30), ]
d <- answer_level(d); cells <- cells_from_rows(d, cells); d <- d[d$floor05 == 1 & d$entered == 1, ]; cells <- cells[cells$entered == 1, ]
L <- fromJSON("data/analysis/results/results.json")
res <- list(meta = list(made = format(Sys.time(), "%F %T %Z"), B_tier = B, note = "post-hoc; not registered; see STUDY.md 2026-10-06"))

# ---- 1. H2 on alpha and linear ------------------------------------------------------------------------------------
lin1 <- function(x) tryCatch(unname(coefs(fit_lmm(x), 1, 1, 1)["erho2"]), error = function(e) NA_real_)
h2 <- list(); pooled <- list(alpha = 0, linear = 0)
for (ai in AIS) {
  ra <- lapply(c(c = "commit", f = "one_shot_forced"), function(a) readRDS(sprintf("data/analysis/results/%s/boot_alpha_%s_%s.rds", ai, ai, a)))
  rl <- lapply(c(c = "commit", f = "one_shot_forced"), function(a) readRDS(sprintf("data/analysis/results/%s/boot_%s_%s.rds", ai, ai, a))[, "single"])
  pa <- L$primary[[paste(ai, "commit")]]; pf <- L$primary[[paste(ai, "one_shot_forced")]]
  est <- c(alpha = pa$alpha - pf$alpha, linear = pa$erho2_single - pf$erho2_single)
  reps <- list(alpha = ra$c - ra$f, linear = rl$c - rl$f)
  # jackknife over situations (alpha exact, linear refit)
  xc <- d[d$ai == ai & d$arm == "commit", ]; xf <- d[d$ai == ai & d$arm == "one_shot_forced", ]
  cc <- cells[cells$ai == ai & cells$arm == "commit", ]; cf <- cells[cells$ai == ai & cells$arm == "one_shot_forced", ]
  sits <- sort(unique(c(xc$situation, xf$situation)))
  jk <- do.call(rbind, parallel::mclapply(sits, function(s) c(alpha = alpha_askings(cc[cc$situation != s, ]) - alpha_askings(cf[cf$situation != s, ]),
    linear = lin1(xc[xc$situation != s, ]) - lin1(xf[xf$situation != s, ])), mc.cores = N_CORES))
  out <- list()
  for (m in c("alpha", "linear")) { n <- sum(is.finite(jk[, m])); se <- sqrt((n - 1) / n * sum((jk[, m] - mean(jk[, m], na.rm = TRUE))^2, na.rm = TRUE))
    ci95 <- q(reps[[m]], c(.025, .975)); ci90 <- q(reps[[m]], c(.05, .95))
    out[[m]] <- list(delta = unname(est[m]), ci95 = ci95, ci95_bc = bc(reps[[m]], est[m]), ci90 = ci90, equivalent_at_0.10 = isTRUE(ci90[1] > -0.10 && ci90[2] < 0.10),
                     jackknife_se = se, jackknife_ci95 = unname(est[m]) + c(-1.96, 1.96) * se, boot_failed = sum(!is.finite(reps[[m]]))) }
  h2[[ai]] <- out; pooled$alpha <- pooled$alpha + reps$alpha / 3; pooled$linear <- pooled$linear + reps$linear / 3
  pooled[[paste0("est_", ai)]] <- est
}
pe <- Reduce(`+`, lapply(AIS, function(ai) pooled[[paste0("est_", ai)]])) / 3
h2$pooled <- lapply(c(alpha = "alpha", linear = "linear"), function(m) list(delta = unname(pe[m]), ci95 = q(pooled[[m]], c(.025, .975)), ci90 = q(pooled[[m]], c(.05, .95)),
  equivalent_at_0.10 = { c9 <- q(pooled[[m]], c(.05, .95)); isTRUE(c9[1] > -0.10 && c9[2] < 0.10) }))
res$h2 <- h2

# ---- 2. plain agreement table -----------------------------------------------------------------------------------
agree <- list()
for (ai in AIS) for (arm in ARMS) { cc <- cells[cells$ai == ai & cells$arm == arm, ]
  by <- split(cc$pick, cc$situation)
  pw <- mean(vapply(by, function(p) { if (length(p) < 2) return(NA_real_); tb <- table(p); (sum(tb^2) - length(p)) / (length(p) * (length(p) - 1)) }, 0), na.rm = TRUE)
  modal <- mean(vapply(by, function(p) max(table(p)) / length(p), 0))
  agree[[paste(ai, arm)]] <- list(pairwise_agreement = pw, modal_share = modal, nopick = mean(cc$pick == "__no_pick__"), n_answers = nrow(cc)) }
res$agreement <- agree

# ---- 3. tier check on alpha and linear ---------------------------------------------------------------------------
SIX <- c(1, 4, 6, 10, 13, 16)
ld <- function(dir) { x <- stream_in(file(file.path(dir, "dataset.jsonl")), verbose = FALSE); x$brand <- as.character(x$brand)
  cx <- stream_in(file(file.path(dir, "cells.jsonl")), verbose = FALSE); cx$pick <- as.character(cx$pick)
  keep <- function(z) z[z$situation %in% SIX & z$wording != "n" & z$extractor %in% c("claude", "haiku"), ]
  x <- answer_level(keep(x)); cx <- cells_from_rows(x, keep(cx)); list(d = x[x$floor05 == 1 & x$entered == 1, ], c = cx[cx$entered == 1, ]) }
paid <- ld("data/analysis"); free <- ld("data/analysis/tier-free"); top <- ld("data/analysis/tier-top")
stat2 <- function(D, ai, arm) c(alpha = tryCatch(alpha_askings(D$c[D$c$ai == ai & D$c$arm == arm, ]), error = function(e) NA_real_), linear = lin1(D$d[D$d$ai == ai & D$d$arm == arm, ]))
tier <- list()
for (cp in list(list("openai", free, "gpt-5.6-sol vs gpt-5.6-luna (registered)"), list("gemini", free, "gemini-3.8-flash vs gemini-3.5-flash (registered)"),
                list("anthropic", top, "claude-sonnet-5 vs claude-opus-5-5 (exploratory)"))) for (arm in ARMS) {
  ai <- cp[[1]]; p0 <- stat2(paid, ai, arm); o0 <- stat2(cp[[2]], ai, arm)
  bt <- do.call(rbind, parallel::mclapply(seq_len(B), function(b) { set.seed(b); pk <- sample(SIX, length(SIX), replace = TRUE)
    rel <- function(z) do.call(rbind, lapply(seq_along(pk), function(i) { y <- z[z$situation == pk[i], ]; if (nrow(y)) y$situation <- paste0(pk[i], "_", i); y }))
    stat2(list(d = rel(paid$d[paid$d$ai == ai & paid$d$arm == arm, ]), c = rel(paid$c[paid$c$ai == ai & paid$c$arm == arm, ])), ai, arm) }, mc.cores = N_CORES))
  ci <- lapply(c(alpha = "alpha", linear = "linear"), function(m) q(bt[, m], c(.025, .975)))
  tier[[paste(ai, arm)]] <- list(comparison = cp[[3]], arm = arm, paid = as.list(p0), other = as.list(o0), paid_ci = ci,
    inside = lapply(c(alpha = "alpha", linear = "linear"), function(m) isTRUE(o0[[m]] >= ci[[m]][1] && o0[[m]] <= ci[[m]][2])),
    boot_failed = lapply(c(alpha = "alpha", linear = "linear"), function(m) sum(!is.finite(bt[, m])))) }
res$tier <- tier
write_json(res, file.path(OUT, "posthoc.json"), auto_unbox = TRUE, pretty = TRUE, digits = 6, na = "null")

# ---- markdown ----------------------------------------------------------------------------------------------------
md <- c("# Post-hoc tables (2026-10-06; not registered; no new data)\n",
  "## 1. H2, commit - one_shot_forced, on alpha (registered co-primary) and the linear coefficient\n",
  "Single-answer unit. 95% = aligned situation bootstrap (percentile); BC = bias-corrected; 90% = equivalence test at +-0.10 (equivalent if the 90% interval lies inside +-0.10); jackknife = leave one situation out.\n",
  "| AI | measure | delta | 95% | BC 95% | 90% | equivalent at 0.10 | jackknife SE |", "|---|---|---|---|---|---|---|---|")
for (k in c(AIS)) for (m in c("alpha", "linear")) { r <- h2[[k]][[m]]
  md <- c(md, sprintf("| %s | %s | %s | [%s, %s] | [%s, %s] | [%s, %s] | %s | %s |", k, m, fs(r$delta), fs(r$ci95[1]), fs(r$ci95[2]), fs(r$ci95_bc[1]), fs(r$ci95_bc[2]),
                      fs(r$ci90[1]), fs(r$ci90[2]), if (r$equivalent_at_0.10) "yes" else "no", f3(r$jackknife_se))) }
for (m in c("alpha", "linear")) { r <- h2$pooled[[m]]
  md <- c(md, sprintf("| pooled (exploratory) | %s | %s | [%s, %s] | | [%s, %s] | %s | |", m, fs(r$delta), fs(r$ci95[1]), fs(r$ci95[2]), fs(r$ci90[1]), fs(r$ci90[2]), if (r$equivalent_at_0.10) "yes" else "no")) }
md <- c(md, "\n## 2. Plain agreement per AI x arm (entered answers, merged labels)\n",
  "Pairwise agreement = share of pairs among a situation's askings that picked the same brand (no-pick counts as a label), averaged over situations.\n",
  "| AI | arm | pairwise agreement | modal-brand share | no-pick rate | answers |", "|---|---|---|---|---|---|")
for (k in names(agree)) { r <- agree[[k]]; kp <- strsplit(k, " ")[[1]]
  md <- c(md, sprintf("| %s | %s | %s | %s | %s | %d |", kp[1], kp[2], f3(r$pairwise_agreement), f3(r$modal_share), f3(r$nopick), as.integer(r$n_answers))) }
md <- c(md, sprintf("\n## 3. Tier check on alpha and the linear coefficient (six situations; paid-tier 95%% bootstrap, B = %d)\n", B),
  "The registered tier check uses the GLMM, which is not estimable; this version applies the same reading (other tier inside the paid interval) to alpha and the linear coefficient.\n",
  "| comparison | arm | alpha paid [95%] | alpha other | inside | linear paid [95%] | linear other | inside |", "|---|---|---|---|---|---|---|---|")
for (k in names(tier)) { r <- tier[[k]]
  md <- c(md, sprintf("| %s | %s | %s [%s, %s] | %s | %s | %s [%s, %s] | %s | %s |", r$comparison, r$arm, f3(r$paid$alpha), f3(r$paid_ci$alpha[1]), f3(r$paid_ci$alpha[2]), f3(r$other$alpha),
                      if (r$inside$alpha) "yes" else "no", f3(r$paid$linear), f3(r$paid_ci$linear[1]), f3(r$paid_ci$linear[2]), f3(r$other$linear), if (r$inside$linear) "yes" else "no")) }
writeLines(md, file.path(OUT, "posthoc.md")); cat(paste(md, collapse = "\n"), "\n")
