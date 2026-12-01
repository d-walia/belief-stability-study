#!/usr/bin/env Rscript
# Reliability engine for STUDY.md 4.8. Sourced by run_analysis.R; also runnable on its own
# for the synthetic check:  Rscript analysis/reliability.R --selftest
#
# Object of measurement: brand within situation (sb = situation:brand). Random facets: wording (a2 nested under its
# base wording a) and rerun. Per AI, per arm. Fitted on ONE ROW PER ANSWER x BRAND: the three extractors' readings of
# an answer are first merged into one label by majority (ties to extractor A, Sonnet 5; hand-coded answers carry the
# human value), so an answer counts once. The residual is then the answer-level (brand x wording x rerun) term.
#   picked ~ 1 + (1|sb) + (1|sb:wbase) + (1|sb:wording) + (1|sb:rerun) + (1|wbase) + (1|wording) + (1|rerun)
# Relative error  = sb:wbase/n_wb + sb:wording/n_w + sb:rerun/n_r + residual/(n_w n_r)
# Absolute error  = relative error + wbase/n_wb + wording/n_w + rerun/n_r
# n_wb is the effective number of base wordings when the askings are averaged equally: 5 wordings on 4 bases (a twice)
# gives 1 / (2/5^2 * 2 + 3 * (1/5)^2) = 25/7; 4 distinct bases give 4; one wording gives 1.
# Erho2 = sb / (sb + relative);  Phi = sb / (sb + absolute).
# Krippendorff's alpha (nominal): unit = situation, raters = the 15 wording x rerun
# askings (majority-merged across extractors), category = pick label ("__no_pick__" is a category).
suppressMessages({ library(lme4); library(blme); library(jsonlite); library(parallel) })
N_CORES <- max(1L, as.integer(Sys.getenv("N_CORES", detectCores() - 1L)))

# Corrected 2026-10-04 to the registered facets (base-wording nesting) and fitted at answer level (see answer_level below)
FORMULA_LMM  <- picked ~ 1 + (1 | sb) + (1 | sb_wb) + (1 | sb_w) + (1 | sb_r) + (1 | wb) + (1 | wording) + (1 | rerun)
FORMULA_GLMM <- FORMULA_LMM
VC_NAMES <- c("sb", "sb_wb", "sb_w", "sb_r", "sb_wr", "sb_e", "wb", "wording", "rerun", "extractor", "residual")

prep <- function(d) {
  if ("extractor" %in% names(d) && length(unique(d$extractor)) > 1) stop("fit on answer-level rows: call answer_level() first")
  d$sb   <- factor(paste(d$situation, d$brand, sep = ":"))
  if (is.null(d$wording_base)) d$wording_base <- ifelse(d$wording == "a2", "a", as.character(d$wording))
  d$wb    <- factor(d$wording_base)
  d$sb_wb <- factor(paste(d$sb, d$wording_base))
  d$sb_w <- factor(paste(d$sb, d$wording))
  d$sb_r <- factor(paste(d$sb, d$rerun))
  d$sb_e <- factor(paste(d$sb, d$extractor))
  d$wording <- factor(d$wording); d$rerun <- factor(d$rerun)
  d
}

# With a single base wording (e.g. only a and a2) sb_wb is the same factor as sb, so the nesting terms are dropped.
formula_for <- function(d, f = FORMULA_LMM) if (length(unique(d$wording_base)) > 1) f else update(f, . ~ . - (1 | sb_wb) - (1 | wb))

vc_of <- function(m) {
  v <- as.data.frame(VarCorr(m))
  out <- setNames(v$vcov, ifelse(v$grp == "Residual", "residual", v$grp))
  for (k in VC_NAMES) if (is.na(out[k])) out[k] <- 0
  out
}

n_base_eff <- function(n_w) if (n_w == 5) 25 / 7 else n_w   # see header: 5 wordings on 4 bases; 4 bases; 1 wording
coefs <- function(vc, n_w, n_r, n_e, n_wb = n_base_eff(n_w)) {
  vc <- vc[VC_NAMES]; vc[is.na(vc)] <- 0; names(vc) <- VC_NAMES
  rel <- vc["sb_wb"] / n_wb + vc["sb_w"] / n_w + vc["sb_r"] / n_r + vc["sb_wr"] / (n_w * n_r) + vc["sb_e"] / n_e + vc["residual"] / (n_w * n_r * n_e)
  abs <- rel + vc["wb"] / n_wb + vc["wording"] / n_w + vc["rerun"] / n_r + vc["extractor"] / n_e
  c(erho2 = unname(vc["sb"] / (vc["sb"] + rel)), phi = unname(vc["sb"] / (vc["sb"] + abs)))
}

fit_lmm <- function(d) {
  d <- prep(d)
  m <- suppressWarnings(suppressMessages(lmer(formula_for(d), data = d, REML = TRUE,
        control = lmerControl(check.conv.singular = "ignore", calc.derivs = FALSE))))
  vc <- vc_of(m)
  # guard: a residual at zero means the data were not at answer level (identical extractor copies); never report it
  if (vc["residual"] < 1e-6 || max(getME(m, "theta")) > 1e3) stop("degenerate linear fit (residual ", signif(vc["residual"], 3), ")")
  vc
}

# GLMM (Laplace) latent-scale reliability: residual on the logit scale is pi^2/3.
fit_glmm <- function(d) {
  d <- prep(d)
  # Penalized (weakly informative) GLMM: blme::bglmer with the package's default covariance prior
  # (Chung et al. 2013). Plain glmer diverges here because many brand x wording cells are never picked
  # (complete separation); the prior keeps variance components finite. Decided 2026-10-01, see STUDY.md.
  m <- suppressWarnings(suppressMessages(bglmer(formula_for(d, FORMULA_GLMM), data = d, family = binomial, nAGQ = 1,
        control = glmerControl(check.conv.singular = "ignore", calc.derivs = FALSE,
                               optimizer = "bobyqa", optCtrl = list(maxfun = 2e4)))))
  vc <- vc_of(m); vc["residual"] <- pi^2 / 3; vc
}

# Same GLMM under an explicit covariance prior (a quoted blme prior call), for the prior-sensitivity table.
fit_glmm_prior <- function(d, prior) {
  d <- prep(d)
  m <- suppressWarnings(suppressMessages(eval(bquote(bglmer(.(formula_for(d, FORMULA_GLMM)), data = d, family = binomial, nAGQ = 1, cov.prior = .(prior),
        control = glmerControl(check.conv.singular = "ignore", calc.derivs = FALSE, optimizer = "bobyqa", optCtrl = list(maxfun = 2e4)))))))
  vc <- vc_of(m); vc["residual"] <- pi^2 / 3; vc
}

# estimability: on the logit scale a component above 25 means the fit has run off to separation (a pick pattern the
# model can only fit with infinite variance); such a fit is reported as not estimable, never as a number
estimable <- function(vc, cap = 25) all(is.finite(vc)) && max(vc[setdiff(names(vc), "residual")], na.rm = TRUE) <= cap

reliability <- function(d, n_w = 1, n_r = 1, n_e = 1, glmm = FALSE) {
  vc <- if (glmm) fit_glmm(d) else fit_lmm(d)
  c(coefs(vc, n_w, n_r, n_e), vc)
}

# ---- merge the extractors' readings into one row per answer x brand ------------------------------------
# majority pick per answer (ties to extractor A "claude", else the first tied label); entered and t1_entered by majority
# (ties to extractor A). The brand grid is the same for every extractor (build_dataset.py checks it), so extractor A's
# rows are the template; mentioned / warned / first_listed keep extractor A's values (not used by any model).
vote <- function(v, ex) { tb <- table(v); top <- names(tb)[tb == max(tb)]; if (length(top) == 1) return(top)
  a <- v[ex == "claude"]; if (length(a) && as.character(a[1]) %in% top) as.character(a[1]) else sort(top)[1] }
answer_level <- function(d) {
  if (!"extractor" %in% names(d) || length(unique(d$extractor)) == 1) return(d)
  pk <- d[d$picked == 1, c("item_id", "extractor", "brand", "entered", "t1_entered")]
  stopifnot(!anyDuplicated(paste(pk$item_id, pk$extractor)))      # exactly one pick row per answer x extractor
  by <- split(seq_len(nrow(pk)), pk$item_id)
  pick <- vapply(by, function(i) vote(pk$brand[i], pk$extractor[i]), "")
  ent  <- vapply(by, function(i) as.integer(vote(pk$entered[i], pk$extractor[i])), 0L)
  t1   <- vapply(by, function(i) as.integer(vote(pk$t1_entered[i], pk$extractor[i])), 0L)
  ref <- if ("claude" %in% d$extractor) "claude" else sort(unique(d$extractor))[1]
  x <- d[d$extractor == ref, ]
  stopifnot(setequal(unique(x$item_id), names(pick)))
  x$picked <- as.integer(x$brand == pick[x$item_id]); x$entered <- ent[x$item_id]; x$t1_entered <- t1[x$item_id]; x$extractor <- "majority"
  stopifnot(all(tapply(x$picked, x$item_id, sum) == 1))
  x
}
# matching cells (one per answer) from the merged rows
cells_from_rows <- function(x, cells) {
  pk <- x[x$picked == 1, ]; ref <- if ("claude" %in% cells$extractor) "claude" else sort(unique(cells$extractor))[1]
  c1 <- cells[cells$extractor == ref, ]; m <- match(c1$item_id, pk$item_id); stopifnot(!anyNA(m))
  c1$pick <- pk$brand[m]; c1$entered <- pk$entered[m]; c1$t1_entered <- pk$t1_entered[m]; c1$extractor <- "majority"; c1
}

# ---- Krippendorff's alpha, nominal, from a units x raters matrix of category labels (NA = missing)
kripp_alpha_nominal <- function(mat) {
  mat <- as.matrix(mat); n_u <- nrow(mat)
  vals <- sort(unique(na.omit(as.vector(mat)))); k <- length(vals)
  if (k < 2) return(NA_real_)
  # coincidence matrix
  o <- matrix(0, k, k, dimnames = list(vals, vals))
  for (u in seq_len(n_u)) {
    row <- na.omit(mat[u, ]); m_u <- length(row)
    if (m_u < 2) next
    for (i in seq_along(row)) for (j in seq_along(row)) if (i != j) o[row[i], row[j]] <- o[row[i], row[j]] + 1 / (m_u - 1)
  }
  n_c <- rowSums(o); n <- sum(n_c)
  if (n <= 1) return(NA_real_)
  D_o <- (n - sum(diag(o))) / n                  # observed disagreement (nominal: delta = 1 off-diagonal)
  D_e <- (n^2 - sum(n_c^2)) / (n * (n - 1))      # expected disagreement
  if (D_e == 0) return(NA_real_)
  1 - D_o / D_e
}

# cells: one row per answer x extractor with situation, wording, rerun, extractor, pick
alpha_from_cells <- function(cells, raters = c("wording", "rerun", "extractor")) {
  cells$rater <- do.call(paste, c(cells[raters], sep = "|"))
  units <- sort(unique(cells$situation)); rs <- sort(unique(cells$rater))
  mat <- matrix(NA_character_, length(units), length(rs), dimnames = list(units, rs))
  for (i in seq_len(nrow(cells))) mat[as.character(cells$situation[i]), cells$rater[i]] <- cells$pick[i]
  kripp_alpha_nominal(mat)
}

# Registered alpha (PREREGISTRATION.md section 8): unit = situation, raters = the 15 wording-by-rerun askings,
# category = the picked brand or no pick. With three extractors, each asking's label is the majority pick across
# extractors (ties go to extractor A, Sonnet 5; hand-coded answers carry the human value in every extractor row).
# Corrected 2026-10-04: alpha had been computed with each extractor's copy as a separate rater (45 raters).
collapse_askings <- function(cells) {
  # keyed by situation as well as item: a bootstrap resample relabels each drawn copy of a situation ("<sit>_<i>")
  # but keeps its item_ids, so keying by item_id alone would merge the copies back into one unit
  do.call(rbind, lapply(split(cells, paste(cells$situation, cells$item_id)), function(s) {
    tb <- table(s$pick); top <- names(tb)[tb == max(tb)]
    out <- s[1, , drop = FALSE]; out$pick <- if (length(top) == 1) top else { a <- s$pick[s$extractor == "claude"]; if (length(a)) a[1] else top[1] }; out }))
}
alpha_askings <- function(cells) alpha_from_cells(collapse_askings(cells), raters = c("wording", "rerun"))

# ---- resampling over situations (keeping every rerun attached)
boot_situations <- function(d, stat_fn, B = 2000, seed = 1) {
  sits <- unique(d$situation)
  one <- function(b) {
    set.seed(seed + b)
    pick <- sample(sits, length(sits), replace = TRUE)
    db <- do.call(rbind, lapply(seq_along(pick), function(i) { x <- d[d$situation == pick[i], ]; x$situation <- paste0(pick[i], "_", i); x }))
    tryCatch(stat_fn(db), error = function(e) NA_real_)
  }
  unlist(parallel::mclapply(seq_len(B), one, mc.cores = N_CORES))
}

# permutation test: within-situation relabelling of arm, statistic = delta(stat) between two arms
# two-sided permutation p with the +1 correction (Phipson & Smyth 2010), so it is never printed as 0
perm_p <- function(null, observed) { null <- null[is.finite(null)]; if (!is.finite(observed) || !length(null)) NA_real_ else (1 + sum(abs(null) >= abs(observed))) / (length(null) + 1) }
perm_arms <- function(d, arm_a, arm_b, stat_fn, P = 5000, seed = 1) {
  d <- d[d$arm %in% c(arm_a, arm_b), ]
  observed <- stat_fn(d[d$arm == arm_a, ]) - stat_fn(d[d$arm == arm_b, ])
  sits <- unique(d$situation)
  one <- function(p) {
    set.seed(seed + p); dp <- d
    for (s in sits) {                       # swap the two arms' cells within a situation with prob 1/2
      if (runif(1) < 0.5) { idx <- dp$situation == s; a <- dp$arm[idx]; dp$arm[idx] <- ifelse(a == arm_a, arm_b, arm_a) }
    }
    tryCatch(stat_fn(dp[dp$arm == arm_a, ]) - stat_fn(dp[dp$arm == arm_b, ]), error = function(e) NA_real_)
  }
  null <- unlist(parallel::mclapply(seq_len(P), one, mc.cores = N_CORES))
  list(observed = observed, p_two_sided = perm_p(null, observed), null = null)
}

# ---- synthetic check: known components, 20 situations x 6 brands x 4 wordings x 3 reruns x 2 extractors
selftest <- function() {
  # answer-level synthetic data: 5 wordings on 4 bases (a2 shares base a), 3 reruns, one row per answer x brand
  set.seed(7); S <- 20; Bn <- 6; R <- 3; WD <- c("a", "a2", "b", "c", "d"); WB <- c(a = "a", a2 = "a", b = "b", c = "c", d = "d")
  sd_b <- 0.30; sd_bwb <- 0.12; sd_bw <- 0.10; sd_br <- 0.10; sd_res <- 0.20
  g <- expand.grid(situation = 1:S, brand = 1:Bn, wording = WD, rerun = 1:R, stringsAsFactors = FALSE); g$wording_base <- WB[g$wording]
  eff <- function(k, sd) { u <- unique(k); setNames(rnorm(length(u), 0, sd), u)[k] }
  g$y <- 0.3 + eff(paste(g$situation, g$brand), sd_b) + eff(paste(g$situation, g$brand, g$wording_base), sd_bwb) +
    eff(paste(g$situation, g$brand, g$wording), sd_bw) + eff(paste(g$situation, g$brand, g$rerun), sd_br) + rnorm(nrow(g), 0, sd_res)
  g$picked <- g$y  # continuous outcome for the component check
  vc <- fit_lmm(g)
  truth <- c(sb = sd_b^2, sb_wb = sd_bwb^2, sb_w = sd_bw^2, sb_r = sd_br^2, residual = sd_res^2)
  cat("component   true   estimated\n")
  for (k in names(truth)) cat(sprintf("%-10s %6.4f  %6.4f\n", k, truth[k], vc[k]))
  co1 <- coefs(vc, 1, 1, 1); co2 <- coefs(vc, 5, 3, 1)
  tr1 <- coefs(truth, 1, 1, 1); tr2 <- coefs(truth, 5, 3, 1)
  cat(sprintf("Erho2 single-answer: true %.3f est %.3f | design 5x3: true %.3f est %.3f\n", tr1["erho2"], co1["erho2"], tr2["erho2"], co2["erho2"]))
  # simulation check of the design coefficient: draw many independent sets of 15 askings for the same brands and compare
  # two independent 15-asking means; their correlation is the reliability of the mean, which coefs(truth, 5, 3) must match
  nb <- 40000; tb <- rnorm(nb, 0, sd_b)
  sim <- function() { rr <- matrix(rnorm(nb * R, 0, sd_br), nb); m <- 0; wbe <- matrix(rnorm(nb * 4, 0, sd_bwb), nb)
    for (w in WD) { we <- rnorm(nb, 0, sd_bw); bi <- match(WB[[w]], c("a", "b", "c", "d")); for (r in 1:R) m <- m + tb + wbe[, bi] + we + rr[, r] + rnorm(nb, 0, sd_res) }
    m / 15 }
  cat(sprintf("simulated reliability of the 15-asking mean: %.3f (formula with 25/7: %.3f)\n", cor(sim(), sim()), tr2["erho2"]))
  # alpha check: perfectly consistent raters -> 1; random -> ~0
  m1 <- matrix(rep(c("a", "b", "c", "d"), each = 6), 4, 6, byrow = TRUE)
  m0 <- matrix(sample(c("a", "b", "c"), 240, TRUE), 40, 6)
  cat(sprintf("alpha consistent %.3f, alpha random %.3f\n", kripp_alpha_nominal(m1), kripp_alpha_nominal(m0)))
  # binary outcome + GLMM smoke test on a forced-pick structure
  g$picked <- as.integer(g$y > quantile(g$y, 0.8))
  vg <- tryCatch(fit_glmm(g), error = function(e) { cat("glmm error:", conditionMessage(e), "\n"); NULL })
  if (!is.null(vg)) cat(sprintf("GLMM latent Erho2 (single) %.3f\n", coefs(vg, 1, 1, 1)["erho2"]))
  t0 <- Sys.time(); bs <- boot_situations(g, function(x) coefs(fit_lmm(x), 1, 1, 1)["erho2"], B = 20)
  # answer_level: three extractor copies, one disagreeing, merge to the majority
  dd <- data.frame(item_id = rep(c("i1", "i2"), each = 6), extractor = rep(rep(c("claude", "haiku", "fable"), each = 2), 2), brand = rep(c("X", "__no_pick__"), 6),
                   picked = c(1,0, 0,1, 1,0,  0,1, 1,0, 0,1), entered = 1, t1_entered = -1)
  al <- answer_level(dd); cat(sprintf("answer_level: i1 -> %s (expect X), i2 -> %s (expect __no_pick__), rows %d (expect 4)\n",
    al$brand[al$item_id == "i1" & al$picked == 1], al$brand[al$item_id == "i2" & al$picked == 1], nrow(al)))
  cat(sprintf("bootstrap 20 resamples (binary outcome, linear): point %.3f, mean %.3f sd %.3f, %.1fs per fit\n", coefs(fit_lmm(g), 1, 1, 1)["erho2"], mean(bs, na.rm = TRUE), sd(bs, na.rm = TRUE), as.numeric(Sys.time() - t0, units = "secs") / 20))
}

if (!interactive() && any(commandArgs(trailingOnly = TRUE) == "--selftest")) selftest()
