#!/bin/sh
# RMIQ template - build script for macOS / Linux.  Usage:  sh compile.sh
set -e
cd "$(dirname "$0")"
pdflatex -interaction=nonstopmode main
biber main
makeindex main.nlo -s nomencl.ist -o main.nls
pdflatex -interaction=nonstopmode main
pdflatex -interaction=nonstopmode main
echo "Done: main.pdf"
