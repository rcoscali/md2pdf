---
title: MD2PDF
section: 1
header: md2pdf manual
---

# NAME

md2pdf - convert Markdown to PDF, rendering diagrams, code and math

# SYNOPSIS

**md2pdf** [*OPTIONS*] *input.md* [*output.pdf*\|*output_dir*]

**md2pdf** [*OPTIONS*] *input.md* [*input.md* ...] *output_dir*

# DESCRIPTION

**md2pdf** converts Markdown to PDF through **pandoc**(1) and a pinned
WeasyPrint. The PDF has a linked table of contents, working internal links
and "page N / total" footers.

Before pandoc runs, md2pdf turns the blocks that pandoc does not know into
images: DOT, Mermaid and PlantUML diagrams, ASCII directory trees, ASCII box
art and math formulas. Code blocks are syntax-highlighted. The blocks md2pdf
recognises, and the words that tune one of them, are described in
**md2pdf**(7).

If the output argument is a directory (an existing one, a path ending with
a slash, or a path without an extension), the PDF is written to
*output_dir*/*input basename*.pdf and the derived path is printed. A missing
directory is created. Without an output argument the PDF is written beside
the input. Any extension other than *.pdf* is refused.

With several inputs, the last argument must be such a directory. Two inputs
that share a basename are refused before anything is converted. A failed
conversion does not stop the others.

# OPTIONS

## General

**-h**, **\--help**
: Show the usage and exit.

**\--version**
: Show the version and exit.

**-v**, **\--verbose**
: List on standard error the layouts tried for each diagram, tree and ASCII
  drawing, best first, and the one applied, and each step of the conversion.

**\--pdf-engine** *ENGINE*
: The **pandoc** *\--pdf-engine* to use. The default is WeasyPrint, pinned
  to 67.0 in a virtual environment of md2pdf's own. A path selects that exact
  executable. **wkhtmltopdf** turns internal links into links to a temporary
  file and ignores the page numbers: a warning is printed.

**\--gen-completion** *STYLE*
: Print a shell completion script on standard output and exit. *STYLE* is
  **sh** (bash), **csh** (tcsh) or **zsh**.

## Page and document

**\--no-page-numbers**
: Omit the "page N / total" footer and the running head.

**\--toc-depth** *N*
: Deepest heading level in the table of contents. The default is 3; 0 leaves
  the table of contents out.

**\--no-toc**
: Leave the table of contents out, as **\--toc-depth 0** does.

**\--no-title**
: Do not print the title at the top of the document. It stays in the PDF
  properties.

**\--number-sections**
: Number the headings (1, 1.1, ...) in the body and in the table of contents.
  Do not use it on a document whose headings carry their own numbers.

**\--toc-leaders**
: Draw the table of contents with dotted leaders and a right-aligned page
  number on each entry.

**\--toc-page**
: Give the table of contents pages of its own, so that the body starts on a
  fresh page.

**\--css** *FILE*
: A stylesheet applied after the built-in one, so that its rules win at equal
  specificity. Repeatable; the last one named wins. The path is resolved from
  the directory md2pdf runs in. A missing file is a warning, not an error.

## Links

**\--link-base** [*REPO*=]*URL*
: Rewrite a relative link to an existing file of the repository *REPO* to
  *URL* followed by the file's path in *REPO*. Without *REPO*, the git
  repository of the input; an input outside git gets a warning and keeps its
  links. A **.md** file becomes its **.pdf**, and its anchor a
  **#nameddest=** open parameter; any other file keeps its name. When *REPO*
  is in git, only tracked files count: a **.md** file whose **.pdf** is not
  tracked links to the **.md** itself, and an untracked file keeps its link.
  The original file name is the link's title. A URL, an absolute path, an anchor, a
  missing file or a file of no declared repository is left as written.
  Repeatable; when repositories are nested, the innermost wins.

## Bookmarks

**\--bookmarks-depth** *N*
: Deepest heading level that gets a bookmark in the PDF outline. The default
  is 6, every heading, whatever **\--toc-depth** is; 0 writes no outline.

**\--check-bookmarks**
: After the conversion, read the outline of the PDF back and fail if it is
  not the headings of the document: same order, same levels, same text, down
  to **\--bookmarks-depth**.

## History

**\--history**
: Append a section that lists the amendments of the document, read from git:
  what changed its source, when, in which sections and by whom. The Markdown
  file is not modified. A shallow clone is refused, because a truncated
  history would read as a complete one.

**\--history-tags** *PATTERN*
: Group the amendments by the release that first contained them: the tags
  that match this git pattern, for example *v\**. Later amendments are listed
  as unreleased. Without it there is one list.

**\--history-unit** *UNIT*
: What one amendment is. **merge** (the default) is whatever reached the main
  line in one step: a merge or a pull request with its commits, or a commit
  made on the main line. **commit** is every commit.

**\--history-path** *PATH*
: A file or directory that makes the document, relative to the current
  directory. Repeatable. The default is the input file, followed through its
  renames. Name here what the document is built from when that is more than
  its Markdown file.

**\--history-trailer** *KEY*
: The commit trailer that words an amendment for a document, written
  *KEY: <document id>: <text>*. The default is *Doc-Change*. Without one, the
  title of the merge request or the subject of the commit is used.

**\--history-id** *ID*
: The document id that trailers name. The default is the path of the first
  source, relative to the repository.

**\--history-ignore-line** *REGEX*
: A changed line that matches this pattern does not make an amendment, for
  example a version stamp or a generation date. Repeatable. An amendment that
  changes nothing else is left out.

**\--history-title** *TEXT*
: Heading of the section. The default is *History*.

**\--history-extra** *FILE.json*
: Lines to print under a version, computed by another tool: a JSON object of
  version to list of lines, with *unreleased* for the amendments not released
  yet.

**\--history-json** *FILE*
: Write the history as JSON to *FILE* (*-* for standard output) and stop: no
  PDF is written, and the input file is optional when **\--history-path** is
  given. It is for a tool that lays the history out itself.

## DOT diagrams

**\--no-dot**
: Do not render DOT blocks and trees as diagrams, even if graphviz is
  available.

**\--dpi** *DPI*
: Resolution of the PNG a diagram is rendered to. The default is 150.

**\--dot-engine** *ENGINE*
: Graphviz layout engine: **dot** (the default), **neato**, **fdp**,
  **sfdp**, **circo**, **twopi** or **osage**.

**\--dot-attr** *KEY=VALUE*
: A graph attribute forced on every diagram, for example *nodesep=0.3*.
  Repeatable. A block's own options win.

**\--dot-rankdir** *DIR*
: Shortcut for **\--dot-attr rankdir=**\ *DIR*. *DIR* is **TB**, **LR**,
  **BT** or **RL**.

**\--dot-auto-layout**
: Lay out again a diagram that is too large for the page (flipped *rankdir*,
  unflatten) and keep the one shown largest.

## Trees and ASCII art

**\--tree** *MODE*
: How ASCII directory trees are rendered. **auto** (the default) draws a
  diagram, or keeps the text when the diagram would be too small to read.
  **graph** always draws a diagram, **text** keeps the text fitted to the
  page, **svg** draws a vector image and **none** keeps plain code. A block's
  own *tree=* wins.

**\--ascii-art** *MODE*
: How ASCII box art is drawn. **text** (the default) redraws it with
  box-drawing characters, **svg** makes a vector image that fills the page
  width and **none** keeps the plain code.

**\--ascii-art-font** *FONT.ttf*
: Draw **\--ascii-art svg** glyphs as vector outlines from this TrueType
  font, so that the PDF depends on no installed font.

**\--list-ascii-art-fonts**
: Print the installed fonts that **\--ascii-art-font** can draw with, and
  exit. Such a font has every box-drawing character, printable ASCII and one
  advance width.

## Mermaid and PlantUML

**\--no-mermaid**
: Keep Mermaid blocks as code: no mermaid-cli is installed or run.

**\--mermaid-theme** *THEME*
: Theme of every Mermaid diagram: **default**, **forest**, **dark** or
  **neutral**. A block's *theme=* wins.

**\--no-plantuml**
: Keep PlantUML blocks as code: no PlantUML jar is downloaded or run.

**\--plantuml-theme** *THEME*
: Theme of every PlantUML diagram, for example **cerulean** or
  **sketchy-outline**. A block's *theme=* wins.

**\--plantuml-jar** *PLANTUML.jar*
: Render with this jar instead of the pinned one. The diagrams may then
  differ.

**\--plantuml-server** *URL*
: Render with this PlantUML server instead of the local jar; no Java is
  needed. The source of every diagram is sent to that server, and to no
  other. A token can be given as *Name: value* in the environment variable
  **MD2PDF_PLANTUML_SERVER_HEADER**.

## Code and math

**\--highlight-style** *STYLE*
: Colour scheme of the code blocks: **pygments** (the default), **tango**,
  **espresso**, **zenburn**, **kate**, **monochrome**, **breezedark** or
  **haddock**. The dark styles also colour the block background.

**\--no-highlight**
: No syntax highlighting, and no guessing of the language of untagged
  blocks.

**\--syntax-definition** *FILE.xml*
: A KDE syntax definition of a language pandoc does not know, used to colour
  the blocks tagged with it. Repeatable. Ignored with **\--no-highlight**.

**\--no-syntax-dir**
: Do not load the syntax definitions of the syntax directory (see **FILES**).

**\--math** *ENGINE*
: Renderer of the *\$...\$* and *\$\$...\$\$* formulas. **mathjax** (the default)
  uses a pinned MathJax installed with npm on first use. **latex** uses
  **latex** and **dvisvgm**, and falls back to MathJax. **none** keeps the
  TeX source.

## Cache

**\--cache**
: Keep the diagrams and formulas rendered by this run in a cache on disk and
  reuse them next time. This is the default.

**\--no-cache**
: Render every diagram and formula again, without reading or writing the
  cache.

**\--cache-dir** *DIR*
: Directory of the cache.

**\--cache-max-age** *AGE*
: How long a cached entry stays useful, as *900*, *90s*, *45m*, *8h* or
  *7d*. 0 keeps entries for ever. The default is 8h.

# EXIT STATUS

**0**
: Every input was converted.

**1**
: A conversion failed, or an error stopped md2pdf before it converted
  anything (a missing input, an output that is not a directory with several
  inputs). With several inputs the others are still converted, and the
  failures are listed at the end.

**2**
: The command line cannot be read: an unknown option, a missing argument or a
  value outside the choices of an option.

# ENVIRONMENT

**MD2PDF_CACHE**
: Set to **0** to turn the cache off, as **\--no-cache** does.

**MD2PDF_CACHE_DIR**
: Directory of the cache.

**MD2PDF_CACHE_MAX_AGE**
: How long a cache entry lasts, in the same units as **\--cache-max-age**.

**MD2PDF_VENV**
: Where the pinned WeasyPrint virtual environment is built.

**MD2PDF_SYNTAX_DIR**
: Directory of the syntax definitions, instead of the default one.

**MD2PDF_PLANTUML_SERVER_HEADER**
: A header, *Name: value*, sent to the PlantUML server of
  **\--plantuml-server**, for a token.

**XDG_DATA_HOME**
: Base of the data directory. It defaults to *~/.local/share*.

The environment wins over the matching command-line option for the cache.
The usual proxy variables apply when md2pdf downloads something.

# FILES

*$XDG_DATA_HOME/md2pdf/weasyprint-VERSION/*
: The pinned WeasyPrint, installed on first use. It needs network access
  once. The WeasyPrint found on the **PATH** is never used by default.

*$XDG_DATA_HOME/md2pdf/mermaid-cli-VERSION/*
: The pinned mermaid-cli, installed with npm on first use.

*$XDG_DATA_HOME/md2pdf/mathjax-VERSION/*
: The pinned MathJax, installed with npm on first use.

*$XDG_DATA_HOME/md2pdf/plantuml-mit-VERSION.jar*
: The pinned PlantUML jar, downloaded on first use and checked against a
  pinned SHA-256.

*$XDG_DATA_HOME/md2pdf/cache/*
: The cache of rendered diagrams and formulas, one sub-directory per kind.
  An entry that has not been written for 8 hours is swept.

*$XDG_DATA_HOME/md2pdf/syntax/\*.xml*
: KDE syntax definitions, given to pandoc without an option.

# EXAMPLES

Convert a file; the PDF is written beside it:

    md2pdf notes.md

Convert two files into a directory, with the table of contents left out:

    md2pdf --no-toc a.md b.md out/

A report: numbered headings, a table of contents on its own pages with dotted
leaders, and a house style:

    md2pdf spec.md spec.pdf --no-title --number-sections \
        --toc-leaders --toc-page --css house-style.css

Draw the diagrams again, with a dark theme and dark code:

    md2pdf --no-cache --mermaid-theme dark \
        --highlight-style breezedark doc.md

Install shell completion for zsh:

    md2pdf --gen-completion zsh > _md2pdf

# DIAGNOSTICS

A block that cannot be rendered (a missing tool, a failure of the renderer)
stays as code, and md2pdf prints a warning on standard error. The conversion
itself does not fail because of a diagram or a formula. **\--verbose** says
what was tried.

# SEE ALSO

**md2pdf**(7), **pandoc**(1), **dot**(1)

The manual: <https://github.com/rcoscali/md2pdf/wiki>

# BUGS

Report bugs at <https://github.com/rcoscali/md2pdf/issues>.

# AUTHOR

Rémi Cohen-Scali.
