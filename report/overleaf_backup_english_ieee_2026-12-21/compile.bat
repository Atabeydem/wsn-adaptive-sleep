@echo off
rem RMIQ template - build script for Windows (MiKTeX or TeX Live).
rem Double-click this file or run it from the folder of main.tex.
cd /d "%~dp0"
pdflatex -interaction=nonstopmode main || goto error
biber main || goto error
makeindex main.nlo -s nomencl.ist -o main.nls || goto error
pdflatex -interaction=nonstopmode main || goto error
pdflatex -interaction=nonstopmode main || goto error
echo Done: main.pdf
pause
exit /b 0
:error
echo.
echo Compilation stopped. See main.log for details.
pause
exit /b 1
