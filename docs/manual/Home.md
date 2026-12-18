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
| [[Bookmarks-and-history]] | A bookmark panel that follows the headings, and the amendments of a document read from git |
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

```mermaid
%%{init: {"theme":"base","themeVariables":{"edgeLabelBackground":"#ffffff","fontSize":"18px","lineColor":"#10263f"},"flowchart":{"nodeSpacing":22,"rankSpacing":34,"curve":"basis"}}}%%
graph TB
  source["Markdown"] --> md2pdf["md2pdf"]
  md2pdf --> pandoc["pandoc"]
  pandoc --> html["HTML"]
  html --> weasy["WeasyPrint 67.0"]
  weasy --> pdf["PDF"]
  md2pdf -.->|"blocks needing<br/>an image"| renderers["graphviz · mermaid-cli<br/>PlantUML · MathJax"]
  renderers -.->|"images"| html
  classDef plain fill:#eef3f8,stroke:#10263f,stroke-width:1px,color:#10263f
  classDef dark fill:#10263f,stroke:#10263f,color:#ffffff
  classDef dashed fill:#eef3f8,stroke:#10263f,stroke-width:1px,stroke-dasharray:4 3,color:#10263f
  class source,pdf dark
  class renderers dashed
  class md2pdf,pandoc,html,weasy plain
```

pandoc owns the Markdown, the syntax highlighting, the table of contents and
the math. WeasyPrint owns the page. Everything md2pdf adds sits between them:
it rewrites the document before pandoc reads it, renders the images the
blocks ask for, and gives pandoc a stylesheet that states the page setup.

That division is why the pinned WeasyPrint matters. Two versions lay the same
table out differently, and a deliverable cannot change shape because a
workstation upgraded a library. [[Cache-and-engine]] explains what md2pdf
pins and where it keeps it.

## Licence

The manual's text and diagrams are © Rémi Cohen-Scali, licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/): reuse them,
including commercially, as long as you credit the source and license what you
build from them under the same terms. The full text is in
[LICENSE-docs](https://github.com/rcoscali/md2pdf/blob/main/LICENSE-docs).

The software is separate: `md2pdf` itself is [MIT
licensed](https://github.com/rcoscali/md2pdf/blob/main/LICENSE), as are the
packages built from it.
