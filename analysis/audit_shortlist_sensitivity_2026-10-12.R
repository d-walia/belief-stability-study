# Shortlist null sensitivity, linear Erho2 (2026-10-12, post-hoc, third audit). Run from the repo root.
# Nulls per forced/commit cell: uniform over the full shortlist (every brand picked in any arm, as in audit_shortlist_2026-10-12.R);
# frequency-weighted (pooled and per arm; these keep each brand's share, so they keep a favourite); uniform over brands picked
# at least twice (trim2); uniform over the shortlist of the other forcing arm (heldout). Prints single/15-asking means and sds.
# Output: data/analysis/posthoc/audit_shortlist_sensitivity_2026-10-12.txt
source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
d <- answer_level(d); d <- d[d$wording != "n" & !d$situation %in% c(28,30), ]
pk <- d[d$picked == 1 & d$brand != "__no_pick__", ]
key <- function(ai, s) paste(ai, s)
# counts per ai x situation pooled over arms, and per arm
cnt_all <- tapply(pk$brand, paste(pk$ai, pk$situation), table)
cnt_arm <- tapply(pk$brand, paste(pk$ai, pk$arm, pk$situation), table)
# grid size per ai x situation (floor05, excl no-pick)
g <- d[d$floor05==1 & d$brand!="__no_pick__", ]; gs <- tapply(g$brand, paste(g$ai,g$situation), function(v) length(unique(v)))
cat("floor05 grid size by ai: "); print(tapply(gs, sub(" .*","",names(gs)), range)); print(tapply(gs, sub(" .*","",names(gs)), mean))
set.seed(11); REPS <- as.integer(Sys.getenv("REPS", 5))
draw <- function(probs) names(probs)[sample.int(length(probs), 1, prob = probs)]
run_null <- function(x, ai, arm, mode) {
  y <- x
  for (iid in unique(y$item_id[y$picked == 1 & y$brand != "__no_pick__"])) {
    idx <- which(y$item_id == iid); s <- y$situation[idx[1]]; present <- y$brand[idx]
    tb <- switch(mode,
      uniform = { t <- cnt_all[[key(ai,s)]]; t[] <- 1; t },
      freq_pooled = cnt_all[[key(ai,s)]],
      freq_arm = cnt_arm[[paste(ai, arm, s)]],
      trim2 = { t <- cnt_all[[key(ai,s)]]; t <- t[t >= 2]; t[] <- 1; t },
      heldout = { other <- if (arm == "commit") "one_shot_forced" else "commit"; t <- cnt_arm[[paste(ai, other, s)]]; if (is.null(t)) t <- table(character(0)); t[] <- 1; t })
    tb <- tb[names(tb) %in% present]
    if (length(tb) == 0) next   # nothing to draw from: keep observed pick
    y$picked[idx] <- 0; b <- draw(as.numeric(tb) |> setNames(names(tb))); y$picked[idx[y$brand[idx] == b]] <- 1
  }
  vc <- fit_lmm(y); c(coefs(vc,1,1,1)["erho2"], coefs(vc,5,3,1)["erho2"])
}
modes <- strsplit(Sys.getenv("MODES", "uniform,freq_pooled,freq_arm,trim2,heldout"), ",")[[1]]
for (ai in c("openai","gemini","anthropic")) for (arm in c("one_shot_forced","commit")) {
  x <- d[d$ai == ai & d$arm == arm & d$floor05 == 1 & d$entered == 1, ]
  obs <- fit_lmm(x); o <- c(coefs(obs,1,1,1)["erho2"], coefs(obs,5,3,1)["erho2"])
  out <- sprintf("%s %s obs %.3f/%.3f", ai, arm, o[1], o[2])
  for (m in modes) { nl <- replicate(REPS, run_null(x, ai, arm, m)); out <- paste0(out, sprintf(" | %s %.3f/%.3f (sd %.3f/%.3f)", m, mean(nl[1,]), mean(nl[2,]), sd(nl[1,]), sd(nl[2,]))) }
  cat(out, "\n")
}
