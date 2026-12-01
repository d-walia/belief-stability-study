# LaTeX version of the paper

The writing page is the source of the text, and the study record is the source of the appendix tables. These files are generated:

1. Save the page's "Rewrite in your own words" tab and its main tab with the docs `read` tool (full view, JSON dumps), then `python3 build_from_page.py <rewrite-dump.json> --main <main-dump.json>` writes `title.tex`, `abstract.tex`, `sections.tex`, `endmatter.tex` and `appendix_checks.tex`. The text is the "Your sentence" column. The conflict-of-interest and AI-use statements come from the main tab. Edit the page, not these files. The page's boxes are smaller than paragraphs, so `PARAGRAPHS` in the script lists the boxes that open a new paragraph; the build stops if an entry no longer matches a box, or if something still looks like an unmapped citation.
2. `python3 build_appendix.py` writes `appendix_record.tex`: the binary mixed model table (`data/analysis/results-glmm/results.json`, needs the local data), the reader agreement table (`APPENDIX.md`, A6) and the changes to the plan (`DEVIATIONS.md`, sections 1 to 3). Edit those documents, not the .tex.
3. `python3 make_fig1_data.py` writes `fig1.csv` from `data/analysis/results/results.json` (needs the local data).
   `python3 make_fig3_tab1.py` writes `fig3.csv` (follow-up minus same message) and `tab1.tex` (Table 1) from the same file. `fig2.tex` is the design diagram (drawn by hand in TikZ; its counts are the ones in Method). On the page, a box that starts `Figure N caption:` or `Table 1 caption:` places the figure or table there.
4. `tectonic main.tex` builds `main.pdf` (Figure 1 is drawn by pgfplots from `fig1.csv`, so it always matches the data).

Bibliography: `../related.bib` and `../methods.bib`. natbib letters repeated author-years in the order of the reference list, so a letter in the PDF can differ from the page (the page's "Żatuchin (2026c)" prints as 2026b while only two of his papers are cited).

For arXiv: `./make_arxiv_bundle.sh` writes `arxiv-upload.zip` (the .tex files, the figure data, both .bib files and `main.bbl`, with the bibliography path made local). arXiv compiles with pdfLaTeX, so `main.tex` loads T1/lmodern there and fontspec under tectonic. Check arXiv's own preview PDF before confirming.
