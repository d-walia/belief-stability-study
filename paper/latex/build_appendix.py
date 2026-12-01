"""Write appendix_record.tex: the appendix sections that come from the study record, not from the writing page.

Usage: python3 build_appendix.py [--data <data dir>]     (default: ../../data, which is not in git)

Binary mixed model values: data/analysis/results-glmm/results.json.
Labeling checks: the reader table in APPENDIX.md (A6) and the per-reader sentence in DEVIATIONS.md (section 4).
Changes to the preregistered plan, corrected errors and added analyses: DEVIATIONS.md, sections 1 to 3.
Every number is read from those files; a source that no longer matches stops the build.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).parent
REPO = HERE.parent.parent
args = sys.argv[1:]
DATA = Path(args[args.index("--data") + 1]) if "--data" in args else REPO / "data"
AI = {"openai": "GPT-5.6", "gemini": "Gemini 3.8 Flash", "anthropic": "Claude Sonnet 5"}
ARM = {"one_shot": "Plain", "one_shot_forced": "Same message", "commit": "Follow-up"}
ARM_WORD = {"One-shot": "Plain", "Forced": "Same message", "Commit": "Follow-up"}


def plain(s):
    s = s.replace("Dhruv", "the author").replace("\\", r"\textbackslash{}")
    for a, b in (("%", r"\%"), ("$", r"\$"), ("&", r"\&"), ("#", r"\#"), ("_", r"\_")):
        s = s.replace(a, b)
    s = re.sub(r'"([^"]*)"', r"``\1''", s)
    s = s.replace("Eρ²", r"$E\rho^2$").replace("Erho2", r"$E\rho^2$").replace("±", r"$\pm$")
    assert not re.search(r"[^\x00-\x7f]", s), f"character not handled: {re.findall(r'[^\x00-\x7f]', s)} in {s[:60]}"
    return re.sub(r"(?<![\w.])-(?=\d)", r"$-$", s)


def md(s):
    """Inline Markdown -> LaTeX: `code` becomes \\path{}, the rest is escaped."""
    return "".join(r"\path{" + seg + "}" if i % 2 else plain(seg) for i, seg in enumerate(s.strip().split("`")))


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split(" | ")]


def table_rows(block):
    rows = [l for l in block.splitlines() if l.startswith("|")]
    return [cells(l) for l in rows[2:]]            # drop the header and the rule


dev = (REPO / "DEVIATIONS.md").read_text(encoding="utf-8")
cut = lambda a, b: dev[dev.index(a):dev.index(b)]
legend = table_rows(cut("**When each change was made**", "**Effect**"))
changes = table_rows(cut("## 1. Changes to the registered plan", "## 2. Implementation errors"))
sec2 = cut("## 2. Implementation errors", "## 3. Additions not in the registration")
errors = table_rows(sec2)
sec3 = cut("## 3. Additions not in the registration", "## 4. Disclosures")
assert [r[0] for r in legend] == ["A", "B", "C"], legend
assert [r[0] for r in changes] == [str(i) for i in range(1, len(changes) + 1)] and all(len(r) == 6 for r in changes)
assert all(len(r) == 3 for r in errors)
m = re.search(r"Haiku 4\.5 reads (\d+) GPT and (\d+) Gemini forced answers that name a brand as no pick\. "
              r"On Haiku's labels alone, commit minus forced alpha is \+([\d.]+) \(GPT\) and \+([\d.]+) \(Gemini\)", dev)
assert m, "the per-reader sentence in DEVIATIONS.md section 4 has changed"
haiku_gpt_n, haiku_gem_n, haiku_gpt_d, haiku_gem_d = m.groups()

app = (REPO / "APPENDIX.md").read_text(encoding="utf-8")
kappa = table_rows(app[app.index("## A6."):app.index("## A7.")])
assert [r[0].split(" ")[0] for r in kappa] == ["One-shot", "Forced", "Commit"] and all(len(r) == 6 for r in kappa), kappa
plain_kappa = dict(zip(["Sonnet 5", "Haiku 4.5", "Fable 5.1", "Gemini 4 Argon", "Majority"], map(float, kappa[0][1:])))
assert plain_kappa["Sonnet 5"] < 0.80 and plain_kappa["Haiku 4.5"] < 0.80 <= plain_kappa["Fable 5.1"]

glmm = json.load(open(DATA / "analysis" / "results-glmm" / "results.json"))
assert glmm["meta"]["engine"] == "glmm"
num = lambda v, ci: f"{v:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]"
out = []

# ---- binary mixed model
out.append(r"""\section{Binary mixed model values}\label{app:binary}

Table~\ref{tab:binary} gives the values from our preregistered binary mixed model. The fits did not converge (Section~\ref{sec:method}), so we show them for the record only and draw no conclusion from them.

\begin{table}[ht]\centering\small
\caption{Consistency scores from the preregistered binary mixed model (penalized fit, latent scale), with 95\% bootstrap intervals. These fits did not converge.}\label{tab:binary}
\begin{tabular}{llcc}
\toprule
Assistant & Format & One answer & Average of 15 answers \\
\midrule""")
for ai in AI:
    for arm in ARM:
        r = glmm["primary"][f"{ai} {arm}"]
        out.append(f"{AI[ai]} & {ARM[arm]} & {num(r['erho2_single'], r['erho2_single_ci'])} & {num(r['erho2_design'], r['erho2_design_ci'])} \\\\")
out.append(r"""\bottomrule
\end{tabular}
\end{table}
""")

# ---- labeling checks
out.append(r"""\section{Labeling checks}\label{app:labels}

Table~\ref{tab:kappa} shows how closely each reader agreed with the 400 hand labels on the pick, by format. Every analysis uses the majority of the three Claude readers. Gemini 4 Argon read the answers as an outside check, and its labels enter no analysis. In plain answers, Sonnet 5 and Haiku 4.5 scored below 0.80, the pass mark we had preregistered. Section~\ref{sec:r4} reports the re-read that followed.

\begin{table}[ht]\centering\small
\caption{Agreement with the hand labels on the pick (Cohen's kappa), by reader and format.}\label{tab:kappa}
\begin{tabular}{lccccc}
\toprule
Format (hand-coded answers) & Sonnet 5 & Haiku 4.5 & Fable 5.1 & Gemini 4 Argon & Majority of three \\
\midrule""")
for r in kappa:
    arm, n = re.match(r"(\S+) \(n (\d+)\)", r[0]).groups()
    out.append(f"{ARM_WORD[arm]} ({n}) & " + " & ".join(f"{float(v):.3f}" for v in r[1:]) + r" \\")
out.append(rf"""\bottomrule
\end{{tabular}}
\end{{table}}

The follow-up result depends on the reader. Haiku 4.5 read {haiku_gpt_n} GPT and {haiku_gem_n} Gemini same-message answers that name a brand as no pick. On Haiku's labels alone, alpha is {float(haiku_gpt_d):.2f} higher for GPT and {float(haiku_gem_d):.2f} higher for Gemini in the follow-up format than in the same-message format. On Sonnet 5's or Fable 5.1's labels alone, the result matches the majority.
""")

# ---- changes to the plan
out.append(r"""\section{Changes to the preregistered plan}\label{app:changes}

This section reproduces the study's working record of every change to the preregistered plan. The record uses the study's internal names. ``One-shot'' is the plain format, ``forced'' is a pick asked for in the same message, and ``commit'' is a pick asked for in a follow-up turn. An ``extractor'' is an AI reader, a ``wording'' is a phrasing, an ``asking'' is one answer, ``GLMM'' is the binary mixed model, and $E\rho^2$ is the consistency score from the mixed models. Dates are month and day in 2026. File names refer to the study repository, which holds the full record with further disclosures (\path{DEVIATIONS.md}).

Each change is marked with when it was made:
\begin{itemize}[leftmargin=*,itemsep=0pt,topsep=2pt]""")
for code, meaning, dates in legend:
    out.append(rf"\item \textbf{{{code}}}: {md(meaning)}, {md(dates)}.")
out.append(r"""\end{itemize}

\subsection{Changes to the registered plan}
{\small
\begin{enumerate}[leftmargin=*,itemsep=3pt]""")
for _, registered, done, when, why, effect in changes:
    out.append(rf"\item \textbf{{Registered:}} {md(registered)}. \textbf{{Done instead:}} {md(done)}. \textbf{{When:}} {md(when)}. "
               rf"\textbf{{Why:}} {md(why)}. \textbf{{Effect on conclusions:}} {md(effect)}.")
out.append(r"""\end{enumerate}
}

\subsection{Errors found and corrected to match the registration}
""")
intro = [l for l in sec2.splitlines()[1:] if l.strip() and not l.startswith("|")]
assert len(intro) == 1, intro
out.append(md(intro[0]) + "\n\n{\\small\n\\begin{enumerate}[leftmargin=*,itemsep=3pt]")
for date, error, fix in errors:
    out.append(rf"\item ({md(date)}) \textbf{{Error:}} {md(error)}. \textbf{{Correction:}} {md(fix)}.")
out.append(r"""\end{enumerate}
}

\subsection{Analyses added after registration}
{\small""")
depth = 0
for line in sec3.splitlines()[1:]:
    if not line.strip():
        continue
    k = re.match(r"( *)- (.*)", line)
    assert k, f"unexpected line in section 3: {line[:60]}"
    d = len(k[1]) // 2 + 1
    while depth < d:
        out.append(r"\begin{itemize}[leftmargin=*,itemsep=1pt,topsep=2pt]"); depth += 1
    while depth > d:
        out.append(r"\end{itemize}"); depth -= 1
    out.append(r"\item " + md(k[2]))
out.extend([r"\end{itemize}"] * depth)
out.append("}\n")

tex = "\n".join(out)
tex = re.sub(r"([.:;])\.( |$)", r"\1\2", tex, flags=re.M)      # a cell that already ends its sentence
(HERE / "appendix_record.tex").write_text(tex, encoding="utf-8")
print(f"wrote appendix_record.tex: {len(changes)} changes, {len(errors)} corrected errors, {len(tex.split())} words")
