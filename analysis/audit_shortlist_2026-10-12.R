# Shortlist null for the linear Erho2 (2026-10-12, post-hoc, second audit). Forced and commit arms, entered answers,
# floor-05 grid. Null: every real pick moved to a brand drawn uniformly from the assistant's shortlist for the situation
# (every brand it picked there in any arm). Same narrowing, no favourite within it. 5 replicates per cell.
# Output: data/analysis/posthoc/audit_shortlist_2026-10-12.md. Alpha version: audit_shortlist_2026-10-12.py
source("analysis/reliability.R")
d <- stream_in(file("data/analysis/dataset.jsonl"), verbose = FALSE); d$brand <- as.character(d$brand)
d <- answer_level(d); d <- d[d$wording != "n" & !d$situation %in% c(28,30), ]
pk <- d[d$picked == 1 & d$brand != "__no_pick__", ]
cand <- tapply(pk$brand, paste(pk$ai, pk$situation), function(v) sort(unique(v)))
set.seed(3)
lines <- c("# Shortlist null, linear Erho2 (2026-10-12, post-hoc)", "", "| AI | arm | observed single | null single | observed 15 askings | null 15 askings |", "|---|---|---|---|---|---|")
for (ai in c("openai","gemini","anthropic")) for (arm in c("one_shot_forced","commit")) {
  x <- d[d$ai == ai & d$arm == arm & d$floor05 == 1 & d$entered == 1, ]
  obs <- fit_lmm(x); o <- c(coefs(obs,1,1,1)["erho2"], coefs(obs,5,3,1)["erho2"])
  nl <- replicate(5, { y <- x
    for (iid in unique(y$item_id[y$picked == 1 & y$brand != "__no_pick__"])) {
      idx <- which(y$item_id == iid); cs <- intersect(cand[[paste(ai, y$situation[idx[1]])]], y$brand[idx])
      y$picked[idx] <- 0; b <- cs[sample.int(length(cs), 1)]; y$picked[idx[y$brand[idx] == b]] <- 1 }
    vc <- fit_lmm(y); c(coefs(vc,1,1,1)["erho2"], coefs(vc,5,3,1)["erho2"]) })
  lines <- c(lines, sprintf("| %s | %s | %.3f | %.3f | %.3f | %.3f |", ai, arm, o[1], mean(nl[1,]), o[2], mean(nl[2,])))
}
writeLines(lines, "data/analysis/posthoc/audit_shortlist_2026-10-12.md"); cat(lines, sep = "
")
