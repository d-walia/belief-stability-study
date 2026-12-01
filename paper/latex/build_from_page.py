"""Build the LaTeX parts of the paper from the Claude Docs writing page.

Usage: python3 build_from_page.py <rewrite-tab-dump.json> [--main <main-tab-dump.json>]

The source is the page's "Rewrite in your own words" tab. Under each section heading sits a table whose second
column ("Your sentence") holds the paper text. A box that starts "Figure N caption:" or "Table 1 caption:" places
figN.tex or tab1.tex there with that caption. The boxes are smaller than paragraphs, so PARAGRAPHS below lists, per
section, the boxes that open a new paragraph; the others continue the paragraph before them. A dump is the docs `read`
result for one tab (full view), saved as JSON. The conflict-of-interest and AI-use statements stay on
the main tab: pass its dump with --main to refresh them, otherwise the two paragraphs already in endmatter.tex are kept.

Writes title.tex, abstract.tex, sections.tex, endmatter.tex and appendix_checks.tex. Edit the page, not these files.
Citations in the page's author-year form are mapped to related.bib keys below; anything that still looks like a
citation after mapping stops the build.
"""
import json, re, sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).parent
COLUMN = 1  # "Your sentence"
SECTIONS = [  # page heading prefix -> (LaTeX command, label); the subsection titles come from the page headings
    ("Introduction", r"\section", "sec:intro"),
    ("Method", r"\section", "sec:method"),
    ("Results 3.1", r"\subsection", "sec:r1"),
    ("Results 3.2", r"\subsection", "sec:r2"),
    ("Results 3.3", r"\subsection", "sec:r3"),
    ("Results 3.4", r"\subsection", "sec:r4"),
    ("Limitations", r"\section", "sec:limits"),
    ("Discussion", r"\section", "sec:discussion"),
    ("Related work", r"\section", "sec:related"),
]
SINGLE = {"Schulte et al.": "schulte2026", "Busch-Geertsema et al.": "buschgeertsema2026", "Malthouse et al.": "malthouse2026",
          "Yu et al.": "yu2026", "Dies et al.": "dies2026", "Parikh": "parikh2026", "LLMtel": "llmtel2026"}
CITES = [
    (r"Jack et al\. \((2026[abcd]), sec\. ([\d.]+)\)", lambda m: rf"\citet[sec.~{m[2]}]{{jack{m[1]}}}"),
    (r"\(Jack et al\., (2026[abcd])\)", lambda m: rf"\citep{{jack{m[1]}}}"),
    (r"Jack et al\. \((2026[abcd])\)", lambda m: rf"\citet{{jack{m[1]}}}"),
    (r"Żatuchin \((2026[abc])\)", lambda m: rf"\citet{{zatuchin{m[1]}}}"),
    (r"Laban et al\. \((2023|2025)\)", lambda m: rf"\citet{{laban{m[1]}}}"),
    (r"\(Rudnai, 2026\)", lambda m: r"\citep{rudnai2026}"),
    (r"(" + "|".join(re.escape(k) for k in SINGLE) + r") \(2026\)", lambda m: rf"\citet{{{SINGLE[m[1]]}}}"),
]
PARAGRAPHS = {  # section prefix -> opening words of each box that starts a new paragraph (the first box always does)
    "Introduction": ("These reports can tell", "The existing research", "Other work measured", "This paper focuses on two questions",
                     "We asked three assistants", "This paper makes three contributions", "This experiment intentionally"),
    "Method": ("Each buying situation had five phrasings", "When setting up the buying situation", "Every question itself had",
               "We used two buying situations", "A brand was considered a top pick", "Three AI readers reviewed",
               "We used two approaches", "The preregistration is on OSF"),
    "Results 3.1": ("One brand usually received", "Plain answers were less consistent", "Gemini and Claude's H1 scores"),
    "Results 3.2": ("For all three assistants", "An equivalence test"),
    "Results 3.3": ("We predicted the answers",),
    "Results 3.4": ("To check our labeling strategy",),
    "Limitations": ("Finding no change of 0.10", "Including a follow-up question", "These runs did not use a subscription",
                    "Some answers were difficult to label", "When a pick is asked for", "Several analyses were exploratory"),
    "Discussion": ("Our preregistered test found", "Three open questions remain"),
    "Related work": ("Schulte et al. (2026)", "Jack et al. (2026c)", "Malthouse et al. (2026)", "Laban et al. (2025)",
                     "Jack et al. (2026a, sec. 7.4)", "Laban et al. (2023)", "Dies et al. (2026)", "Żatuchin (2026c)"),
    "Appendix": ("When we sent the same phrasing twice", "Consistency was higher for leading brands", "This check is exploratory",
                 "The three assistants ran at different thinking settings", "As an exploratory check, we ran",
                 "We first committed the analysis code"),
}
ENDMATTER = [("(MIT)", "Data and code availability"), ("cost", "Cost and funding"), ("has since been discontinued", "Conflict of interest"),
             ("Claude Code", "Use of AI tools"), ("preregistered on OSF", "Preregistration and deviations")]
END_ORDER = [h for _, h in ENDMATTER]
FIGURES = {1: "alpha", 2: "design", 3: "followup"}   # page number -> label; figN.tex holds the drawing, the page holds the caption
problems = []


def esc(s):
    s = s.replace("\\", r"\textbackslash{}")
    for a, b in (("%", r"\%"), ("$", r"\$"), ("&", r"\&"), ("#", r"\#"), ("_", r"\_")):
        s = s.replace(a, b)
    s = re.sub(r'"([^"]*)"', r"``\1''", s).replace("“", "``").replace("”", "''")
    return re.sub(r"(?<![\w.])-(?=\d)", r"$-$", s)  # a minus sign before a number


def cite(s, refs=True):
    for pat, fn in CITES:
        s = re.sub(pat, fn, s)
    rest = re.sub(r"\\cite\w*(\[[^]]*\])?\{[^}]*\}", "", s)
    left = re.findall(r"[\w-]+ et al\.?|\((?:19|20)\d\d[a-d]?[,)]|\b20\d\d[a-d]\b", rest)
    if left:
        problems.append(f"unmapped citation {left} in: {s[:90]}")
    for n in "1234":
        s = s.replace(f"Section 3.{n}", rf"Section~\ref{{sec:r{n}}}")
    if refs:
        for n, label in FIGURES.items():
            s = s.replace(f"Figure {n}", rf"Figure~\ref{{fig:{label}}}")
        s = s.replace("Table 1", r"Table~\ref{tab:main}")
    return s


def tex(s):
    return cite(esc(s))


def load(path):
    """Docs read dump -> {section heading: [rows]}, a row = list of cells, a cell = list of ('p', text) / ('list', [items])."""
    raw = json.load(open(path, encoding="utf-8"))
    blob = "\n".join(x["text"] for x in raw) if isinstance(raw, list) else raw
    obj, _ = json.JSONDecoder().raw_decode(blob[blob.index('{"verdict'):])
    assert obj["data"].get("complete", True), "the dump is a partial read"
    out, cur = {}, None
    text = lambda e: re.sub(r"\s+", " ", "".join(e.itertext())).strip()
    for b in ET.fromstring(obj["data"]["xml"]):
        if b.tag == "paragraph" and b.get("heading"):
            cur = text(b); out[cur] = []
        elif b.tag == "table" and cur is not None:
            for r in b.findall("row"):
                cells = []
                for c in r.findall("cell"):
                    kids = []
                    for k in c:
                        if k.tag == "paragraph":
                            kids.append(("p", text(k)))
                        elif k.tag == "list":
                            kids.append(("list", [text(li) for li in k.iter("listItem")]))
                    cells.append(kids)
                out[cur].append(cells)
    return out


def column(secs, prefix, col=COLUMN):
    """The non-empty blocks of one column of a section's table, header row dropped."""
    keys = [k for k in secs if k.startswith(prefix)]
    assert len(keys) == 1, f"section {prefix!r}: found {keys}"
    blocks = []
    for row in secs[keys[0]][1:]:
        for kind, val in row[col]:
            if kind == "p" and val:
                blocks.append(("p", val))
            elif kind == "list" and val:
                blocks.append(("list", val))
    return keys[0], blocks


def heading_title(heading):
    t = re.sub(r"\s*\(now [^)]*\)\s*$", "", heading)           # drop the word count
    t = re.sub(r"^Results 3\.\d:\s*", "", t)
    t = re.sub(r", (H\d|exploratory)$", r" (\1)", t)
    return t[0].upper() + t[1:]


def body(blocks, prefix):
    starts, used, parts, para = PARAGRAPHS.get(prefix, ()), set(), [], []

    def flush():
        if para:
            parts.append(" ".join(para)); para.clear()

    for kind, val in blocks:
        if kind == "list":
            flush()
            parts.append("\\begin{enumerate}\\setlength{\\itemsep}{0pt}\n" + "\n".join(f"\\item {tex(i)}" for i in val) + "\n\\end{enumerate}")
        elif re.match(r"(Figure|Table) \d caption:", val):
            flush()
            kind, n, cap = re.match(r"(Figure|Table) (\d) caption:\s*(.*)", val).groups()
            cap = cite(esc(cap), refs=False)                    # a caption names other figures as plain text
            if kind == "Figure":
                assert int(n) in FIGURES, f"no figure file for Figure {n}"
                parts.append(f"\\begin{{figure}}[t]\\centering\\input{{fig{n}.tex}}\n\\caption{{{cap}}}\\label{{fig:{FIGURES[int(n)]}}}\\end{{figure}}")
            else:
                assert n == "1", "only Table 1 is built from the page"
                parts.append(f"\\begin{{table}}[t]\\centering\\small\n\\caption{{{cap}}}\\label{{tab:main}}\n\\input{{tab1.tex}}\\end{{table}}")
        else:
            hit = next((st for st in starts if val.startswith(st)), None)
            if hit:
                used.add(hit); flush()
            para.append(tex(val))
    flush()
    stale = [st for st in starts if st not in used]
    if stale:
        problems.append(f"{prefix}: no box starts with {stale} (update PARAGRAPHS)")
    return "\n\n".join(parts) + "\n"


args = sys.argv[1:]
main_dump = args.pop(args.index("--main") + 1) if "--main" in args else None
args = [a for a in args if a != "--main"]
secs = load(args[0])

parts, results_open = [], False
for prefix, cmd, label in SECTIONS:
    heading, blocks = column(secs, prefix)
    if prefix.startswith("Results") and not results_open:
        parts.append("\\section{Results}\\label{sec:results}\n"); results_open = True
    parts.append(f"{cmd}{{{esc(heading_title(heading))}}}\\label{{{label}}}\n")
    parts.append(body(blocks, prefix))
(HERE / "sections.tex").write_text("\n".join(parts), encoding="utf-8")

_, ab = column(secs, "Abstract")
abstract = " ".join(tex(v) for k, v in ab if k == "p")
(HERE / "abstract.tex").write_text(abstract + "\n", encoding="utf-8")

_, ti = column(secs, "Title")
(HERE / "title.tex").write_text(esc(ti[0][1]), encoding="utf-8")

_, ap = column(secs, "Appendix")
(HERE / "appendix_checks.tex").write_text(body(ap, "Appendix"), encoding="utf-8")

label_of = lambda r: next((h for k, h in ENDMATTER if k in r), None)
end = {}
for _, r in column(secs, "End matter")[1]:
    assert label_of(r), f"end-matter row has no label: {r[:60]}"
    end[label_of(r)] = tex(r)
if main_dump:                                                  # the two statements kept on the main tab (its first column)
    for _, r in column(load(main_dump), "End matter", col=0)[1]:
        if label_of(r) in ("Conflict of interest", "Use of AI tools"):
            end[label_of(r)] = tex(r)
else:
    for m in re.finditer(r"\\paragraph\{(Conflict of interest|Use of AI tools)\.\} (.*)", (HERE / "endmatter.tex").read_text(encoding="utf-8")):
        end[m[1]] = m[2].strip()
missing = [h for h in END_ORDER if h not in end]
assert not missing, f"end matter is missing: {missing}"
(HERE / "endmatter.tex").write_text("\n\n".join(f"\\paragraph{{{h}.}} {end[h]}" for h in END_ORDER) + "\n", encoding="utf-8")

if problems:
    sys.exit("\n".join(problems))
words = lambda p: len((HERE / p).read_text(encoding="utf-8").split())
print(f"wrote sections.tex ({words('sections.tex')} words), abstract.tex ({len(abstract.split())} words, {len(abstract)} characters), "
      f"endmatter.tex, appendix_checks.tex ({words('appendix_checks.tex')} words), title.tex")
