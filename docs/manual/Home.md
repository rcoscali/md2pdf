# md2pdf manual

`md2pdf` converts Markdown to PDF through [pandoc](https://pandoc.org/) and a
pinned [WeasyPrint](https://weasyprint.org/). It produces a linked table of
contents, working internal links and "page N / total" footers, and renders
DOT, Mermaid, PlantUML and ASCII-tree diagrams, highlighted code and math
formulas.

The whole tool is a single Python file with no runtime dependency beyond the
standard library.

## What this manual covers

| Page | What it answers |
|:-----|:----------------|
| [[Installation]] | How to get md2pdf on Debian, Fedora, Windows, or as a single file |
| [[Usage]] | The command line, the output rules, the exit status |
| [[Options]] | Every option, its default and what it changes |
| [[Diagrams]] | `dot`, Mermaid, PlantUML, ASCII trees and box art |
| [[Code-and-math]] | Syntax highlighting, language guessing, formula engines |
| [[Report-documents]] | A cover, numbered headings, a printed table of contents, a house style |
| [[Tables]] | Why a wide table used to overflow, and what md2pdf does about it |
| [[Cache-and-engine]] | The pinned WeasyPrint and the render cache |
| [[Packages]] | The signed apt and dnf repositories, and how to verify them |
| [[Troubleshooting]] | What to check when a block stays as code |

## Where the rest is documented

The [README](https://github.com/rcoscali/md2pdf) is the front page: features,
a short install, and the screenshots. This manual is the reference. The
[CHANGELOG](https://github.com/rcoscali/md2pdf/blob/main/CHANGELOG.md) says
what changed in each release, and
[RELEASE.md](https://github.com/rcoscali/md2pdf/blob/main/RELEASE.md) is the
maintainer's procedure.

## The shape of the tool

```dot rankdir=TB nodesep=0.15 ranksep=0.22
digraph pipeline {
  node [shape=box, style="rounded,filled", fillcolor="#eef3f8",
        color="#10263f", fontname="DejaVu Sans", fontsize=9];
  edge [color="#10263f", fontname="DejaVu Sans", fontsize=8];

  source    [label="Markdown", fillcolor="#10263f", fontcolor="#ffffff"];
  md2pdf    [label="md2pdf"];
  pandoc    [label="pandoc"];
  html      [label="HTML"];
  weasy     [label="WeasyPrint 67.0"];
  pdf       [label="PDF", fillcolor="#10263f", fontcolor="#ffffff"];
  renderers [label="graphviz · mermaid-cli · PlantUML · MathJax",
             style="rounded,dashed"];

  source -> md2pdf -> pandoc -> html -> weasy -> pdf;
  md2pdf -> renderers [style=dashed, label=" for the blocks\n that need an image"];
  renderers -> html [style=dashed, label=" images"];
}
```

pandoc owns the Markdown, the syntax highlighting, the table of contents and
the math. WeasyPrint owns the page. Everything md2pdf adds sits between them:
it rewrites the document before pandoc reads it, renders the images the
blocks ask for, and gives pandoc a stylesheet that states the page setup.

That division is why the pinned WeasyPrint matters. Two versions lay the same
table out differently, and a deliverable cannot change shape because a
workstation upgraded a library. [[Cache-and-engine]] explains what md2pdf
pins and where it keeps it.
