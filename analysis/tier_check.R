#!/usr/bin/env Rscript
# Registered tier check (PREREGISTRATION.md section 9) plus the exploratory top-tier check (STUDY.md 2026-09-24).
#
#   Rscript analysis/tier_check.R [--B 2000] [--smoke]       # -> data/analysis/results-glmm/tier_check.{json,md}
#
# Six situations (1, 4, 6, 10, 13, 16). For each comparison, primary Erho2 (penalized binary mixed model,
# latent scale) per way of asking, paid and other tier side by side, with the commit - one_shot_forced gap for
# each. Paid-tier bootstrap intervals over the six situations; the registered reading is whether the other
# tier's value falls inside the paid interval. For like-for-like extraction the paid side uses the same two
# extractors the tier-check answers had (Sonnet 5 and Haiku 4.5), and wording n is excluded as in the main run.
#   registered:  gpt-5.6-sol vs gpt-5.6-luna; gemini-3.8-flash vs gemini-3.5-flash
#   exploratory: claude-sonnet-5 vs claude-opus-5-5 (not registered; reported in its own row)
suppressMessages({ library(jsonlite) })
args <- commandArgs(trailingOnly = TRUE)
opt <- function(flag, default) { i <- match(flag, args); if (is.na(i) || i == length(args)) default else args[i + 1] }
SMOKE <- "--smoke" %in% args
B <- as.integer(opt("--B", if (SMOKE) 3 else 2000))
OUT <- opt("--out", if (SMOKE) "data/analysis/smoke-tier-check" else "data/analysis/tier-check")   # its own folder: never inside a results folder that a rerun clears
dir.create(OUT, showWarnings = FALSE, recursive = TRUE)
source(file.path(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE))), "reliability.R"))
SIX <- c(1, 4, 6, 10, 13, 16); ARMS <- c("one_shot", "one_shot_forced", "commit"); N_W <- 5; N_R <- 3; N_E <- 1

load_d <- function(dir) { d <- stream_in(file(file.path(dir, "dataset.jsonl")), verbose = FALSE); d$brand <- as.character(d$brand)
  d <- answer_level(d[d$situation %in% SIX & d$wording != "n" & d$extractor %in% c("claude", "haiku"), ])   # one row per answer (ties to A)
  d[d$floor05 == 1 & d$entered == 1, ] }
paid <- load_d("data/analysis"); free <- load_d("data/analysis/tier-free"); top <- load_d("data/analysis/tier-top")
if (SMOKE) for (nm in c("paid", "free", "top")) { x <- get(nm); set.seed(99)
  x$picked <- ave(x$picked, x$item_id, FUN = function(v) if (length(v) > 1) sample(v) else v); assign(nm, x) }

# a separated fit (any logit-scale component > 25) is not estimable: NA, never a number (2026-10-04)
sv <- function(x) { vc <- fit_glmm(x); if (!estimable(vc)) return(c(single = NA_real_, design = NA_real_)); c(single = unname(coefs(vc, 1, 1, N_E)["erho2"]), design = unname(coefs(vc, N_W, N_R, N_E)["erho2"])) }
boot <- function(x, b_n) do.call(rbind, parallel::mclapply(seq_len(b_n), function(b) { set.seed(b); pk <- sample(SIX, length(SIX), replace = TRUE)
  db <- do.call(rbind, lapply(seq_along(pk), function(i) { z <- x[x$situation == pk[i], ]; if (nrow(z)) z$situation <- paste0(pk[i], "_", i); z }))
  tryCatch(sv(db), error = function(e) c(single = NA_real_, design = NA_real_)) }, mc.cores = N_CORES))
ci <- function(v) { v <- v[is.finite(v)]; if (length(v) < 2) c(NA, NA) else unname(quantile(v, c(.025, .975))) }

comparisons <- list(
  list(key = "openai", registered = TRUE, paid_ai = "openai", other = free, other_ai = "openai", paid_model = "gpt-5.6-sol", other_model = "gpt-5.6-luna (free)"),
  list(key = "gemini", registered = TRUE, paid_ai = "gemini", other = free, other_ai = "gemini", paid_model = "gemini-3.8-flash", other_model = "gemini-3.5-flash (free)"),
  list(key = "anthropic", registered = FALSE, paid_ai = "anthropic", other = top, other_ai = "anthropic", paid_model = "claude-sonnet-5", other_model = "claude-opus-5-5 (top, exploratory)"))

res <- list(meta = list(B = B, smoke = SMOKE, situations = SIX, n_design = c(N_W, N_R), extractors = c("claude", "haiku")))
for (cp in comparisons) {
  out <- list(registered = cp$registered, paid_model = cp$paid_model, other_model = cp$other_model, arms = list()); reps <- list()
  for (arm in ARMS) {
    xp <- paid[paid$ai == cp$paid_ai & paid$arm == arm, ]; xo <- cp$other[cp$other$ai == cp$other_ai & cp$other$arm == arm, ]
    pp <- tryCatch(sv(xp), error = function(e) c(single = NA, design = NA)); po <- tryCatch(sv(xo), error = function(e) c(single = NA, design = NA))
    reps[[arm]] <- boot(xp, B); cs <- ci(reps[[arm]][, "single"]); cd <- ci(reps[[arm]][, "design"])
    out$arms[[arm]] <- list(paid_single = unname(pp["single"]), paid_single_ci = cs, paid_design = unname(pp["design"]), paid_design_ci = cd,
                            other_single = unname(po["single"]), other_design = unname(po["design"]), paid_boot_failed = sum(!is.finite(reps[[arm]][, "single"])),
                            other_inside_paid_single = !is.na(po["single"]) && po["single"] >= cs[1] && po["single"] <= cs[2],
                            other_inside_paid_design = !is.na(po["design"]) && po["design"] >= cd[1] && po["design"] <= cd[2])
    cat(sprintf("  %-9s %-16s paid %.3f [%.3f, %.3f]  other %.3f\n", cp$key, arm, pp["single"], cs[1], cs[2], po["single"]))
  }
  g <- function(side, unit) out$arms$commit[[paste0(side, "_", unit)]] - out$arms$one_shot_forced[[paste0(side, "_", unit)]]
  out$gap <- list(paid_single = g("paid", "single"), paid_single_ci = ci(reps$commit[, "single"] - reps$one_shot_forced[, "single"]),
                  paid_design = g("paid", "design"), paid_design_ci = ci(reps$commit[, "design"] - reps$one_shot_forced[, "design"]),
                  other_single = g("other", "single"), other_design = g("other", "design"))
  res$comparisons[[cp$key]] <- out
}
write_json(res, file.path(OUT, "tier_check.json"), auto_unbox = TRUE, pretty = TRUE, digits = 6, na = "null")

f3 <- function(x) ifelse(is.na(x), "NA", sprintf("%.3f", x))
md <- c(sprintf("# Tier check (primary Erho2, penalized GLMM; situations %s; extractors Sonnet 5 + Haiku 4.5; B=%d)%s\n", paste(SIX, collapse = ", "), B, if (SMOKE) " SMOKE, scrambled" else ""),
        "Registered reading (PREREGISTRATION.md section 9): if the other tier's values fall inside the paid-tier bootstrap intervals, the tier does not change the result. The Claude row is exploratory (not registered). NA = not estimable: with six situations the latent model separates in some cells (a logit-scale component above 25); tier_check_modelfree.md carries the model-free comparison.\n",
        "| comparison | arm | paid single [CI] | other single | inside? | paid design 5x3 [CI] | other design | inside? |", "|---|---|---|---|---|---|---|---|")
for (k in names(res$comparisons)) { cp <- res$comparisons[[k]]; lab <- paste0(cp$paid_model, " vs ", cp$other_model)
  for (arm in ARMS) { a <- cp$arms[[arm]]
    md <- c(md, sprintf("| %s | %s | %s [%s, %s] | %s | %s | %s [%s, %s] | %s | %s |", lab, arm, f3(a$paid_single), f3(a$paid_single_ci[1]), f3(a$paid_single_ci[2]), f3(a$other_single),
                        if (is.na(a$other_single)) "n.e." else if (a$other_inside_paid_single) "yes" else "no", f3(a$paid_design), f3(a$paid_design_ci[1]), f3(a$paid_design_ci[2]), f3(a$other_design), if (is.na(a$other_design)) "n.e." else if (a$other_inside_paid_design) "yes" else "no")) } }
md <- c(md, "\n| comparison | commit - forced, paid single [CI] | other single | paid design [CI] | other design |", "|---|---|---|---|---|")
for (k in names(res$comparisons)) { cp <- res$comparisons[[k]]; g <- cp$gap
  md <- c(md, sprintf("| %s vs %s | %s [%s, %s] | %s | %s [%s, %s] | %s |", cp$paid_model, cp$other_model, f3(g$paid_single), f3(g$paid_single_ci[1]), f3(g$paid_single_ci[2]), f3(g$other_single),
                      f3(g$paid_design), f3(g$paid_design_ci[1]), f3(g$paid_design_ci[2]), f3(g$other_design))) }
writeLines(md, file.path(OUT, "tier_check.md")); cat(sprintf("wrote %s/tier_check.json and tier_check.md\n", OUT))
