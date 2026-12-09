#!/usr/bin/env bash
# Draws the figures and renders report.md to a PDF.
#
# usage: report/build.sh [OUTPUT.pdf]
# Needs Python 3 with matplotlib, pandoc 3 and typst. REPORT_AUTHORS, when
# set, is appended to the line under the title, so that the pages break as in
# the copy in the repository, which carries no names.
set -eu
cd "$(dirname "$0")"
out=${1:-report.pdf}
"${PYTHON:-python3}" figures.py
source=report.md
if [ -n "${REPORT_AUTHORS:-}" ]; then
  source=$(mktemp ./report-named-XXXXXX)
  trap 'rm -f "$source"' EXIT
  awk -v authors="$REPORT_AUTHORS" '/^빅데이터처리 Term Project/ { print $0 " · " authors; next } { print }' \
    report.md > "$source"
fi
pandoc "$source" -f markdown-implicit_figures --columns=1000 --lua-filter keep.lua -o "$out" --pdf-engine=typst \
  -H preamble.typ -V mainfont="${REPORT_FONT:-AppleMyungjo}" -V fontsize=10pt -V papersize=a4 -V margin.x=22mm \
  -V margin.y=24mm
