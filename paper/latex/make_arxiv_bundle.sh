#!/bin/sh
# Builds arxiv-upload.zip: the .tex files, the figure and table files, both .bib files and the main.bbl that tectonic generates.
# arXiv compiles with pdfLaTeX; main.tex switches from fontspec to T1/lmodern under pdfLaTeX.
set -e
cd "$(dirname "$0")"
tectonic --keep-intermediates main.tex >/dev/null
rm -rf arxiv-upload arxiv-upload.zip && mkdir arxiv-upload
sed 's#\\bibliography{../related,../methods}#\\bibliography{related,methods}#' main.tex > arxiv-upload/main.tex
cp title.tex abstract.tex sections.tex endmatter.tex appendix_checks.tex appendix_record.tex fig1.tex fig1.csv fig2.tex fig3.tex fig3.csv tab1.tex main.bbl arxiv-upload/
cp ../related.bib ../methods.bib arxiv-upload/
(cd arxiv-upload && zip -q ../arxiv-upload.zip *)
rm -f main.aux main.log main.out main.blg
echo "wrote $(pwd)/arxiv-upload.zip"; unzip -l arxiv-upload.zip | tail -n +4 | sed '$d' | sed '$d'
