# RMIQ LaTeX template / Plantilla LaTeX de la RMIQ

Official template of the *Revista Mexicana de Ingeniería Química* (RMIQ).
It compiles on Overleaf and on any standard TeX distribution
(TeX Live, MiKTeX, MacTeX).

## Files / Archivos

| File | Purpose |
|---|---|
| `main.tex` | Your manuscript, with examples of every element. Edit this file. / Su manuscrito, con ejemplos de cada elemento. Edite este archivo. |
| `rmiq-autores.cls` | Journal format (same commands as the production files). Do not modify. / Formato de la revista. No lo modifique. |
| `references.bib` | Your references (BibLaTeX/BibTeX format). / Sus referencias. |
| `images/` | Your figures (`example-figure.pdf` is only an example). / Sus figuras. |
| `latexmkrc` | Build rules for latexmk (Biber + nomenclature). / Reglas de compilación. |
| `compile.bat`, `compile.sh` | Build scripts for Windows and macOS/Linux. / Scripts de compilación. |

## Writing your manuscript / Cómo escribir su manuscrito

The rules are at the top of `main.tex`. In short: fill in the commands of the
preamble (`\tituloen`, `\autores`, `\afiliacion`, `\resumenen`, `\keywords`, ...);
do not number sections by hand; use `\section*{Conclusions}` and
`\seccionfinal{...}` for the final sections; write tables with `threeparttable`
and `\notatabla`, without vertical lines or `\resizebox`; put each figure in its
own file inside `images/`; cross-reference with `\label` and `\ref`; cite with
`\citet`/`\citep`; appendices, if any, go after the references (`\appendix`,
then `\section{...}`). Use `\documentclass[espanol]{rmiq-autores}` for a manuscript
in Spanish and `[nolineno]` to hide the line numbers.

Las reglas están al inicio de `main.tex`. Si las sigue, su artículo aceptado
pasa a formación casi sin cambios.

## Requirements / Requisitos

* Compiler / Compilador: **pdfLaTeX**
* Bibliography / Bibliografía: **Biber** (not BibTeX / no BibTeX)
* Nomenclature / Nomenclatura: **MakeIndex** with `nomencl.ist`
* Encoding / Codificación: **UTF-8**

MiKTeX installs missing packages automatically the first time you compile.
On TeX Live, the `scheme-full` installation includes everything; a smaller one
needs at least the collections `latexextra`, `fontsrecommended`, `science`,
`pictures` and `bibtexextra` (biblatex-apa) plus `biber`.

MiKTeX instala los paquetes faltantes la primera vez que compila. En TeX Live,
la instalación completa (`scheme-full`) ya incluye todo.

To work offline, download the project from Overleaf (Menu → Download → Source)
and unzip it. / Para trabajar sin Overleaf, descargue el proyecto
(Menu → Download → Source) y descomprímalo.

## How to compile / Cómo compilar

### Option 1: latexmk (recommended / recomendado)

```
latexmk main.tex
```

latexmk reads `latexmkrc` and runs pdfLaTeX, Biber and MakeIndex as many times
as needed. It needs Perl (included in TeX Live and MacTeX; on Windows with
MiKTeX install Strawberry Perl, or use option 2).

### Option 2: build scripts / scripts

* Windows: double-click `compile.bat`
* macOS / Linux: `sh compile.sh`

### Option 3: by hand / a mano

```
pdflatex main
biber main
makeindex main.nlo -s nomencl.ist -o main.nls
pdflatex main
pdflatex main
```

### Editors / Editores

* **TeXstudio**: Options → Configure TeXstudio → Build → *Default Compiler* =
  pdfLaTeX, *Default Bibliography Tool* = Biber. (The `% !BIB program = biber`
  line at the top of `main.tex` already tells TeXstudio to use Biber.)
  Then use *Build & View* (F5). If the nomenclature does not appear, run
  Tools → Index (or use option 2).
* **TeXworks**: choose *LaTeXmk* in the typesetting menu, or use option 2.
  The *pdfLaTeX+MakeIndex+BibTeX* tool does not work because the template
  uses Biber.
* **TeXShop (macOS)**: the `% !TEX program` lines are read automatically; choose
  *latexmk* in Typeset → Typeset Engine, or use option 2.
* **VS Code + LaTeX Workshop**: the default recipe *latexmk* works as is.

## Common problems / Problemas frecuentes

* **References appear as bold keys / las citas salen como claves en negritas**:
  Biber was not run (BibTeX was used instead). Run `biber main` and compile
  twice more.
* **Nomenclature is missing / no aparece la nomenclatura**: run
  `makeindex main.nlo -s nomencl.ist -o main.nls` and compile again.
* **`Unicode character ... not set up for use with LaTeX`**: a special
  character was pasted from Word or a reference manager. Replace it with a
  plain character, or write it with a LaTeX command.
* **Accents look wrong / los acentos salen mal**: save your files as UTF-8.
* After changing packages or the bibliography, delete the auxiliary files
  (`latexmk -C`, or remove `main.aux`, `main.bbl`, `main.bcf`, `main.nlo`,
  `main.nls`) and compile again.

## Contact / Contacto

Revista Mexicana de Ingeniería Química — https://rmiq.org/iqfvp/index.html
