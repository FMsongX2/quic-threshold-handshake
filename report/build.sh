#!/usr/bin/env bash
# Draws the figures and renders report.md to a PDF.
#
# usage: report/build.sh [OUTPUT.pdf]
# Needs Python 3 with matplotlib, pandoc 3 and typst. REPORT_AUTHORS and
# REPORT_AFFILIATION, when set, are printed under the title; the copy in the
# repository carries no names. REPORT_FALLBACK_FONT sets the font of the
# characters that REPORT_FONT lacks, such as Hangul in the names.
set -eu
cd "$(dirname "$0")"
out=${1:-report.pdf}
"${PYTHON:-python3}" figures.py
# pandoc's template writes mainfont as one quoted string, so the fallback is
# joined to it with the quotes that close and reopen that string.
fonts="${REPORT_FONT:-New Computer Modern}\", \"${REPORT_FALLBACK_FONT:-AppleMyungjo}"
pandoc report.md -f markdown-implicit_figures --columns=1000 --lua-filter title.lua --lua-filter keep.lua \
  -M authors="${REPORT_AUTHORS:-}" -M affiliation="${REPORT_AFFILIATION:-}" -o "$out" --pdf-engine=typst \
  -H preamble.typ -V mainfont="$fonts" -V fontsize=10pt -V papersize=a4 -V margin.x=25mm -V margin.y=25mm
