%% rmiq-autores.cls -- Author template of the
%% Revista Mexicana de Ingenieria Quimica (RMIQ)
%%
%% This class uses the same commands as the class the journal uses for the
%% final proofs (rmiq.cls). Please do not modify it: if you use the commands
%% shown in main.tex, your manuscript can go to production almost unchanged.
%%
%%   \documentclass{rmiq-autores}            % manuscript in English
%%   \documentclass[espanol]{rmiq-autores}   % manuscript in Spanish
%%
%% Compile with pdfLaTeX + Biber (see README.md).
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{rmiq-autores}[2026/12/15 v2.0 RMIQ author template]

%% ---------------------------------------------------------------- options
\newif\ifrmiq@es \rmiq@esfalse
\DeclareOption{espanol}{\rmiq@estrue}
\DeclareOption{english}{\rmiq@esfalse}
\newif\ifrmiq@lineas \rmiq@lineastrue
\DeclareOption{nolineno}{\rmiq@lineasfalse}   % without line numbers
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

\LoadClass[10pt,twocolumn]{article}

%% ------------------------------------------------------- encoding and fonts
\RequirePackage[T1]{fontenc}
\RequirePackage[utf8]{inputenc}
\RequirePackage{amsmath}
\RequirePackage{amssymb}
\RequirePackage{mathtools}
\RequirePackage{txfonts}          % Times; must come after amsmath/amssymb
\RequirePackage{textcomp}
\RequirePackage{bm}
\ifdefined\pdfgentounicode
  \input{glyphtounicode}\pdfgentounicode=1
\fi
%% Characters that often arrive pasted from Word or reference managers
\DeclareUnicodeCharacter{2010}{-}
\DeclareUnicodeCharacter{2011}{-}
\DeclareUnicodeCharacter{2212}{\ensuremath{-}}
\DeclareUnicodeCharacter{00A0}{~}
\DeclareUnicodeCharacter{202F}{\,}
\DeclareUnicodeCharacter{2009}{\,}

%% Languages: English and (if installed) Spanish hyphenation.
\IfFileExists{spanish.ldf}{\def\rmiq@haveES{1}}{}
\ifdefined\rmiq@haveES
  \ifrmiq@es
    \RequirePackage[english,spanish,es-tabla,es-nodecimaldot,es-noshorthands]{babel}
  \else
    \RequirePackage[spanish,english,es-tabla,es-nodecimaldot,es-noshorthands]{babel}
  \fi
  \newcommand\rmiq@enES[1]{\foreignlanguage{spanish}{#1}}
\else
  \RequirePackage[english]{babel}
  \newcommand\rmiq@enES[1]{#1}
\fi
\RequirePackage{csquotes}

%% --------------------------------------------------------------- page
\RequirePackage[%
  paperwidth=200mm, paperheight=280mm,
  top=18.2mm, textheight=682pt, hmargin=19mm,
  headheight=14pt, headsep=12pt, footskip=25pt,
  columnsep=7mm]{geometry}

\RequirePackage[protrusion=true,expansion=true]{microtype}
\tolerance=600
\emergencystretch=1.2em
\clubpenalty=10000
\widowpenalty=10000
\displaywidowpenalty=10000
\frenchspacing
\setlength{\parindent}{1.2em}

%% --------------------------------------------------------------- packages
\RequirePackage{etoolbox}
\RequirePackage{graphicx}
\graphicspath{{./}{images/}}
\RequirePackage{booktabs,multirow,array,longtable}
\RequirePackage[table]{xcolor}
\RequirePackage[version=4]{mhchem}
\RequirePackage{fancyhdr}
\RequirePackage{titlesec}
\RequirePackage{caption}
\RequirePackage{threeparttable}
\RequirePackage{xspace}
\RequirePackage{lineno}

\definecolor{green_rmiq}{RGB}{0,128,128}
\colorlet{rmiq}{green_rmiq}

%% --------------------------------------------------------------- metadata
%% Same commands as the production class. The editorial office fills in
%% volume, number, year and article code; authors may leave them out.
\newcommand\rmiq@vol{}\newcommand\rmiq@no{}\newcommand\rmiq@ano{}
\newcommand\rmiq@clave{}
\newcommand\volumen[1]{\renewcommand\rmiq@vol{#1}}
\newcommand\numero[1]{\renewcommand\rmiq@no{#1}}
\newcommand\anio[1]{\renewcommand\rmiq@ano{#1}}
\newcommand\clave[1]{\renewcommand\rmiq@clave{#1}}
\newcommand\area[1]{}

\newcommand\rmiq@titen{}\newcommand\rmiq@tites{}
\newcommand\tituloen[1]{\renewcommand\rmiq@titen{#1}}
\newcommand\tituloes[1]{\renewcommand\rmiq@tites{#1}}

\newcommand\rmiq@autores{}\newcommand\rmiq@autorcorto{}
\newcommand\autores[1]{\renewcommand\rmiq@autores{#1}}
\newcommand\autorcorto[1]{\renewcommand\rmiq@autorcorto{#1}}

\newcommand\afil[1]{\texorpdfstring{\textsuperscript{#1}}{}}
\newcommand\corresp{\texorpdfstring{\textsuperscript{$\ast$}}{}}

\newcommand\rmiq@afils{}
\newcommand\afiliacion[2]{%
  \appto\rmiq@afils{\par\textsuperscript{#1}\,#2}}

\newcommand\rmiq@correo{}
\newcommand\correo[1]{\renewcommand\rmiq@correo{#1}}

\newcommand\rmiq@recibido{\today}\newcommand\rmiq@aceptado{}\newcommand\rmiq@publicado{}
\newcommand\recibido[1]{\renewcommand\rmiq@recibido{#1}}
\newcommand\aceptado[1]{\renewcommand\rmiq@aceptado{#1}}
\newcommand\publicado[1]{\renewcommand\rmiq@publicado{#1}}

\newcommand\rmiq@absen{}\newcommand\rmiq@abses{}
\newcommand\rmiq@kwen{}\newcommand\rmiq@kwes{}
\newcommand\resumenen[1]{\renewcommand\rmiq@absen{#1}}
\newcommand\resumenes[1]{\renewcommand\rmiq@abses{#1}}
\newcommand\keywords[1]{\renewcommand\rmiq@kwen{#1}}
\newcommand\palabrasclave[1]{\renewcommand\rmiq@kwes{#1}}

%% Keywords: the author separates them with commas, without final period.
\newcommand\rmiq@kw[1]{%
  \begingroup\def\rmiq@sep{}%
  \renewcommand*{\do}[1]{\rmiq@sep##1\def\rmiq@sep{, }}%
  \expandafter\docsvlist\expandafter{#1}.\endgroup}

%% Journal name with green I and Q
\newcommand\rmiqnombre{Revista Mexicana de \textcolor{rmiq}{I}ngenier\'ia
  \textcolor{rmiq}{Q}u\'imica}

%% "et al." in italics: (Smith \etal, 2024), Smith \etal (2024)
\newcommand\etal{\textit{et~al.}\@\xspace}

%% --------------------------------------------------------------- title
\newcommand\rmiq@etiq[1]{{\normalsize\bfseries\color{rmiq}#1}\par\vspace{3pt}}
\newcommand\rmiq@regla[1]{\par\vspace{5pt}{\color{black}\hrule height #1}\vspace{6pt}}

\renewcommand\maketitle{%
  \thispagestyle{rmiqprimera}%
  \twocolumn[{%
    \begin{center}
      {\fontsize{13.5}{16.5}\selectfont\bfseries\rmiq@titen\par}
      \vspace{6pt}
      \vspace{4pt}
      {\normalsize\rmiq@autores\par}
      \vspace{6pt}
      {\footnotesize\itshape\rmiq@afils\par}
      \vspace{6pt}
      {\footnotesize Submitted: \rmiq@recibido\par
       \vspace{2pt}%
       \ifdefempty{\rmiq@correo}{}{$^{\ast}$\textit{Corresponding author}:
         \href{mailto:\rmiq@correo}{\rmiq@correo}\par}}
    \end{center}
    \rmiq@regla{0.6pt}
    \rmiq@numsi
    \rmiq@etiq{Abstract}%
    {\small\rmiq@absen\par\vspace{4pt}
     \noindent\textit{Keywords}: \rmiq@kw{\rmiq@kwen}\par}
    \rmiq@numno
    \rmiq@regla{0.6pt}
    \vspace{6pt}
  }]%
}

%% --------------------------------------------------- headers and footers
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0pt}
\fancyhead[C]{\small\itshape\rmiq@autorcorto}
\fancyfoot[C]{\small\itshape\href{https://www.rmiq.org}{www.rmiq.org}}
\fancyfoot[R]{\small\thepage}
\fancypagestyle{rmiqprimera}{%
  \fancyhf{}%
  \fancyfoot[R]{\small\thepage}}

%% Line numbers for the reviewers: they start at the abstract (inside the
%% full-width title block they need \internallinenumbers) and continue in
%% the body of the paper.
\renewcommand\linenumberfont{\normalfont\tiny\color{gray}}
\ifrmiq@lineas
  \newcommand\rmiq@numsi{\begin{internallinenumbers}}
  \newcommand\rmiq@numno{\end{internallinenumbers}}
  \AtBeginDocument{\linenumbers}
\else
  \newcommand\rmiq@numsi{}\newcommand\rmiq@numno{}
\fi

%% --------------------------------------------------------------- sections
%% Do not type the numbers of the sections: the class numbers them.
\setcounter{secnumdepth}{3}
\titleformat{\section}[hang]
  {\large\bfseries\color{rmiq}\raggedright}{\thesection}{1em}{\Large}
  [\vspace{3pt}{\color{black}\titlerule[1pt]}]
\titlespacing*{\section}{0pt}{2.6ex plus 1ex minus .4ex}{1.4ex plus .3ex}
\titleformat{\subsection}[hang]
  {\large\itshape}{\thesubsection}{1em}{}
\titlespacing*{\subsection}{0pt}{1.8ex plus .8ex minus .3ex}{0.8ex plus .2ex}
\titleformat{\subsubsection}[hang]
  {\normalsize\itshape}{\thesubsubsection}{0.6em}{}
\titlespacing*{\subsubsection}{0pt}{1.4ex plus .5ex}{0.5ex plus .2ex}

%% Unnumbered final sections (Acknowledgements, Funding, CRediT,
%% Conflict of interest, Data availability, Use of AI, ...)
\newcommand\seccionfinal[1]{\section*{#1}}

%% Appendices: after the references, with \appendix and then \section{...}.
%% They are labelled Appendix A, B, ...; equations, tables and figures
%% inside them are numbered A.1, A.2, ...
\g@addto@macro\appendix{%
  \titleformat{\section}[hang]
    {\large\bfseries\color{rmiq}\raggedright}{Appendix \thesection.}{0.5em}{\Large}
    [\vspace{3pt}{\color{black}\titlerule[1pt]}]%
  \numberwithin{equation}{section}%
  \numberwithin{table}{section}%
  \numberwithin{figure}{section}}

%% --------------------------------------------------------------- floats
\AtBeginDocument{\renewcommand{\figurename}{Fig.}%
  \ifrmiq@es\renewcommand{\tablename}{Tabla}\else\renewcommand{\tablename}{Table}\fi}
\captionsetup{font=small,labelfont={bf,color=rmiq},labelsep=period,
  justification=justified,singlelinecheck=true,skip=4pt}
\captionsetup[table]{position=top}
\renewcommand{\fps@figure}{tbp}
\renewcommand{\fps@table}{tbp}
\renewcommand{\topfraction}{0.9}
\renewcommand{\bottomfraction}{0.6}
\renewcommand{\textfraction}{0.1}
\renewcommand{\floatpagefraction}{0.75}
\renewcommand{\dbltopfraction}{0.9}
\renewcommand{\dblfloatpagefraction}{0.75}
\setcounter{topnumber}{3}\setcounter{dbltopnumber}{3}
\setlength{\textfloatsep}{12pt plus 12pt minus 2pt}
\setlength{\dbltextfloatsep}{12pt plus 12pt minus 2pt}
\setlength{\floatsep}{10pt plus 6pt minus 2pt}
\setlength{\dblfloatsep}{10pt plus 6pt minus 2pt}
\setlength{\intextsep}{10pt plus 6pt minus 2pt}

%% Tables and figures are centred; tables are set in \small.
\g@addto@macro\@floatboxreset{\centering}
\AtBeginEnvironment{table}{\let\rmiq@tab\relax}
\AtBeginEnvironment{table*}{\let\rmiq@tab\relax}
\g@addto@macro\@floatboxreset{\ifdefined\rmiq@tab\small\fi}
\setlength{\tabcolsep}{5pt}

%% Table note (inside threeparttable, so it never separates from the table)
\newcommand\notatabla[1]{%
  \begin{tablenotes}[flushleft]\footnotesize\setlength{\labelsep}{0pt}%
  \item[] #1\end{tablenotes}}
%% Column heading on several lines: \encab{Yield\\(\%)}
\newcommand\encab[1]{\begin{tabular}[b]{@{}c@{}}#1\end{tabular}}
%% Subtitle row inside a table, spanning N columns: \filagrupo{3}{Group A}
\newcommand\filagrupo[2]{\multicolumn{#1}{@{}l}{\textit{#2}}\\}

%% --------------------------------------------------------------- hyperref
\PassOptionsToPackage{hyphens}{url}
\RequirePackage{hyperref}
\hypersetup{unicode=true,colorlinks=true,linkcolor=rmiq,citecolor=rmiq,
  urlcolor=rmiq,filecolor=rmiq,bookmarksnumbered=true,pdfstartview={FitH}}
\AtBeginDocument{%
  \hypersetup{pdftitle={\rmiq@titen},pdfauthor={\rmiq@autores},
    pdfkeywords={\rmiq@kwen}}}

%% --------------------------------------------------------------- nomenclature
%% \nomenclature[A]{$c$}{...}  A: normal symbols, G: Greek symbols,
%% S: subscripts, T: superscripts. Needs MakeIndex (see README.md).
\RequirePackage{nomencl}
\makenomenclature
\renewcommand\nomgroup[1]{%
  \item[\bfseries
  \ifstrequal{#1}{A}{Normal symbols}{%
  \ifstrequal{#1}{G}{Greek symbols}{%
  \ifstrequal{#1}{S}{Subscripts}{%
  \ifstrequal{#1}{T}{Superscripts}{}}}}]}
\renewcommand{\nomname}{Nomenclature}
\renewcommand{\nompreamble}{\small}

%% --------------------------------------------------------------- references
%% APA 7 with biblatex. The backend is Biber, NOT BibTeX.
%% Cite with \citet{key} -> Smith (2020) and \citep{key} -> (Smith, 2020).
\RequirePackage[style=apa,backend=biber,natbib=true,sortcites=true,
  hyperref=true]{biblatex}
\renewcommand*{\bibfont}{\small}
\setlength{\bibitemsep}{1.5pt}
\setlength{\bibhang}{1em}
\DefineBibliographyStrings{english}{%
  andothers = {\mkbibemph{et\addabbrvspace al\adddot}},
  references = {References}}

\endinput