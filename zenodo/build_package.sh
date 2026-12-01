#!/usr/bin/env bash
# Assemble the Zenodo upload at publication. Needs the finished paper at zenodo/paper.pdf.
#   ./zenodo/build_package.sh            # the real build
#   ./zenodo/build_package.sh --draft    # a test build without the paper, to check contents
# Output: zenodo/belief-stability-zenodo-<date>.zip plus its SHA-256. Upload the files in zenodo/package/ on zenodo.org.
# The deposit follows the registered sharing plan (sections 14 and 15): code under MIT, queries and data under CC BY 4.0.
set -eu
cd "$(dirname "$0")/.."
DRAFT=0
case "${1:-}" in "") ;; --draft) DRAFT=1 ;; *) echo "usage: $0 [--draft]"; exit 2 ;; esac
# code.zip is `git archive HEAD` of the folder this runs in: run it in the PUBLIC copy (scripts/export_public.sh),
# never in the private working repo, whose HEAD holds planning notes and reviews that are not released.
! git ls-files --error-unmatch CONTEXT.md > /dev/null 2>&1 || { echo "this is the private repo: run build_package.sh from the public copy (scripts/export_public.sh)"; exit 1; }
[ "$DRAFT" = 1 ] || [ -f zenodo/paper.pdf ] || { echo "put the finished paper at zenodo/paper.pdf first (or use --draft)"; exit 1; }
[ -z "$(git status --porcelain -- . ':!data')" ] || { echo "commit or stash changes first: code.zip is built from HEAD"; exit 1; }
shasum -a 256 -c DATA-SHA256SUMS.txt > /dev/null || { echo "data fingerprints do not match DATA-SHA256SUMS.txt"; exit 1; }
P=zenodo/package
rm -rf "$P"; mkdir -p "$P"
python3 zenodo/make_summary_tables.py > /dev/null
[ "$DRAFT" = 1 ] || cp zenodo/paper.pdf "$P/paper.pdf"
cp PREREGISTRATION.md "$P/preregistration.md"
cp DEVIATIONS.md "$P/deviations.md"
cp zenodo/README-deposit.md "$P/README.md"
cp zenodo/LICENSE-at-publication "$P/LICENSE"
# code, queries and documents: the repository at HEAD (no data/, no .env; both are untracked)
git archive --format=zip -o "$P/code.zip" HEAD
# data: everything under data/ except the rerun scratch outputs, with its fingerprint list
cp DATA-SHA256SUMS.txt "$P/DATA-SHA256SUMS.txt"
zip -q -r "$P/data.zip" data -x 'data/rerun/*' -x '*.DS_Store'
if grep -qE "sk-(proj|ant)-[A-Za-z0-9]{10}|AIza[0-9A-Za-z_-]{20}" <(unzip -p "$P/code.zip") <(unzip -p "$P/data.zip"); then
  echo "a string that looks like an API key is in the package; stopping"; exit 1; fi
Z="zenodo/belief-stability-zenodo-$(date +%F)$([ "$DRAFT" = 1 ] && echo -draft || true).zip"
rm -f "$Z"; (cd "$P" && zip -q -r "../$(basename "$Z")" .)
shasum -a 256 "$Z" | tee "$Z.sha256"
echo "contents:"; unzip -l "$Z"
