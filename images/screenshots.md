# md2pdf screenshots

**md2pdf** turns a Markdown file into a clean, linked PDF. This gallery shows it
at work, one kind of content at a time: what you write, and what you get.

Every kind of block comes as a pair of captures. The dark ones are the Markdown
*source*; the white ones are the resulting *PDF page*, where ASCII art is
redrawn, diagrams are rendered as vector images, code is syntax-highlighted,
formulas are typeset and tables stay inside the page. Each thumbnail links to
the screenshot at full size.

[ASCII art](#ascii-art) · [Diagrams](#diagrams) ·
[Nested blocks](#nested-blocks) · [Code](#syntax-highlighted-code) · [Tables](#tables) · [Math](#math) ·
[Task lists](#task-lists)

## ASCII art

ASCII-art drawings and trees: the source, and the page where md2pdf redraws them.

| | |
|:--:|:--:|
| [![Editor capture of the Markdown source of an ASCII-art box diagram](ascii-source.jpg)](ascii-source.jpg) | [![PDF page showing an ASCII-art box diagram](ascii-pdf.jpg)](ascii-pdf.jpg) |
| **Source Markdown — ASCII art**<br>Markdown source: an ASCII-art box diagram | **PDF page — ASCII art**<br>PDF: an ASCII-art box diagram, re-drawn with box-drawing characters |
| [![Editor capture of the Markdown source of an ASCII-art directory tree](tree-source.jpg)](tree-source.jpg) | [![PDF page showing an ASCII-art directory tree](tree-pdf.jpg)](tree-pdf.jpg) |
| **Source Markdown — ASCII tree**<br>Markdown source: an ASCII-art directory tree | **PDF page — ASCII tree**<br>PDF: an ASCII-art directory tree, re-drawn by graphviz as a folder diagram |
| [![Editor capture of a Markdown source file containing an ASCII-art directory tree](2026-12-01_12-26.jpg)](2026-12-01_12-26.jpg) | [![Editor capture of the Markdown source, second screen of the same ASCII-art tree](2026-12-01_12-27.jpg)](2026-12-01_12-27.jpg) |
| **Source Markdown — ASCII art**<br>Markdown source: an ASCII-art directory tree | **Source Markdown — ASCII art**<br>Markdown source: the ASCII-art tree, continued |
| [![PDF page where the ASCII-art tree has been re-drawn as a graphviz diagram](2026-12-01_12-30.jpg)](2026-12-01_12-30.jpg) |  |
| **PDF page — graphviz auto-layout**<br>PDF: an ASCII-art tree re-drawn by graphviz |  |

## Diagrams

DOT, Mermaid and PlantUML blocks, as source and as rendered.

| | |
|:--:|:--:|
| [![Editor capture of the Markdown source of a dot block](dot-source.jpg)](dot-source.jpg) | [![PDF page showing a dot block](dot-pdf.jpg)](dot-pdf.jpg) |
| **Source Markdown — DOT diagram**<br>Markdown source: a dot block | **PDF page — DOT diagram**<br>PDF: a dot block, rendered by graphviz |
| [![Editor capture of the Markdown source of a mermaid flowchart](mermaid-source.jpg)](mermaid-source.jpg) | [![PDF page showing a mermaid flowchart](mermaid-pdf.jpg)](mermaid-pdf.jpg) |
| **Source Markdown — Mermaid diagram**<br>Markdown source: a mermaid flowchart | **PDF page — Mermaid diagram**<br>PDF: a mermaid flowchart, rendered by mermaid-cli |
| [![Editor capture of the Markdown source of plantuml sequence and class diagrams](plantuml-source.jpg)](plantuml-source.jpg) | [![PDF page showing plantuml sequence and class diagrams](plantuml-pdf.jpg)](plantuml-pdf.jpg) |
| **Source Markdown — PlantUML diagrams**<br>Markdown source: plantuml sequence and class diagrams | **PDF page — PlantUML diagrams**<br>PDF: plantuml sequence and class diagrams, rendered as vector images |

## Nested blocks

Diagrams, trees, code and tables inside list items and block quotes are rendered in place, at any depth; a fence inside a longer fence stays literal.

| | |
|:--:|:--:|
| [![Markdown source of the same dot block at the top level, in a list item and in a quote, and a mermaid block in a quote](nested-diagrams-source.jpg)](nested-diagrams-source.jpg) | [![PDF page showing the same dot block at the top level, in a list item and in a quote, and a mermaid block in a quote](nested-diagrams-pdf.jpg)](nested-diagrams-pdf.jpg) |
| **Source Markdown — Diagrams in lists and quotes**<br>Markdown source: the same dot block at the top level, in a list item and in a quote, and a mermaid block in a quote | **PDF page — Diagrams in lists and quotes**<br>PDF: the same dot block at the top level, in a list item and in a quote, and a mermaid block in a quote, all rendered |
| [![Markdown source of a diagram written inside a longer fence](nested-fences-source.jpg)](nested-fences-source.jpg) | [![PDF page showing a diagram written inside a longer fence](nested-fences-pdf.jpg)](nested-fences-pdf.jpg) |
| **Source Markdown — Fence in a fence**<br>Markdown source: a diagram written inside a longer fence | **PDF page — Fence in a fence**<br>PDF: a diagram written inside a longer fence, kept as text, not rendered |
| [![Markdown source of a code block, a table and a sub-list inside a numbered list, and a code block in a quote](nested-lists-source.jpg)](nested-lists-source.jpg) | [![PDF page showing a code block, a table and a sub-list inside a numbered list, and a code block in a quote](nested-lists-pdf.jpg)](nested-lists-pdf.jpg) |
| **Source Markdown — Blocks in lists and quotes**<br>Markdown source: a code block, a table and a sub-list inside a numbered list, and a code block in a quote | **PDF page — Blocks in lists and quotes**<br>PDF: a code block, a table and a sub-list inside a numbered list, and a code block in a quote, rendered in place, indented with their list |

## Syntax-highlighted code

Code blocks highlighted with pandoc's tango or pygments theme.

| | |
|:--:|:--:|
| [![Editor capture of a Markdown source file containing a shell command block](2026-12-01_12-28.jpg)](2026-12-01_12-28.jpg) | [![Editor capture of a Markdown source file containing a line-numbered CMake code block](2026-12-01_12-28_1.jpg)](2026-12-01_12-28_1.jpg) |
| **Source Markdown — code**<br>Markdown source: a shell code block | **Source Markdown — code**<br>Markdown source: a line-numbered CMake block |
| [![Editor capture of a Markdown source file containing a CMake code block](2026-12-01_12-29.jpg)](2026-12-01_12-29.jpg) | [![PDF page with syntax-highlighted code blocks using the tango theme](2026-12-01_12-31.jpg)](2026-12-01_12-31.jpg) |
| **Source Markdown — code**<br>Markdown source: a CMake code block | **PDF page — tango**<br>PDF: highlighted code, tango theme |
| [![PDF page with a syntax-highlighted diff using the tango theme](2026-12-01_12-32.jpg)](2026-12-01_12-32.jpg) | [![PDF page with syntax-highlighted code blocks using the pygments theme](2026-12-01_12-35.jpg)](2026-12-01_12-35.jpg) |
| **PDF page — tango**<br>PDF: highlighted diff, tango theme | **PDF page — pygments**<br>PDF: highlighted code, pygments theme |
| [![PDF page with syntax-highlighted shell and CMake blocks using the pygments theme](2026-12-01_12-36.jpg)](2026-12-01_12-36.jpg) | [![PDF page with a syntax-highlighted CMake block using the pygments theme](2026-12-01_13-01.jpg)](2026-12-01_13-01.jpg) |
| **PDF page — pygments**<br>PDF: highlighted shell and CMake, pygments theme | **PDF page — pygments**<br>PDF: highlighted CMake, pygments theme |
| [![PDF page with syntax-highlighted diffs using the pygments theme](2026-12-01_13-02.jpg)](2026-12-01_13-02.jpg) | [![PDF page with a syntax-highlighted CMake block and shell steps using the pygments theme](2026-12-01_13-03.jpg)](2026-12-01_13-03.jpg) |
| **PDF page — pygments**<br>PDF: highlighted diffs, pygments theme | **PDF page — pygments**<br>PDF: highlighted CMake and shell, pygments theme |

## Tables

Tables stay inside the page: a long path is cut after its separators.

| | |
|:--:|:--:|
| [![Editor capture of the Markdown source of tables, one with a path too long for its column](table-source.jpg)](table-source.jpg) | [![PDF page showing tables, one with a path too long for its column](table-pdf.jpg)](table-pdf.jpg) |
| **Source Markdown — Table**<br>Markdown source: tables, one with a path too long for its column | **PDF page — Table**<br>PDF: tables, one with a path too long for its column, kept inside the page |

## Math

Inline and display formulas rendered with MathJax.

| | |
|:--:|:--:|
| [![Editor capture of the Markdown source of inline and display formulas](math-source.jpg)](math-source.jpg) | [![PDF page showing inline and display formulas](math-pdf.jpg)](math-pdf.jpg) |
| **Source Markdown — Math**<br>Markdown source: inline and display formulas | **PDF page — Math**<br>PDF: inline and display formulas, rendered with MathJax |

## Task lists

A checked box carries a visible tick.

| | |
|:--:|:--:|
| [![Editor capture of the Markdown source of a task list](tasks-source.jpg)](tasks-source.jpg) | [![PDF page showing a task list](tasks-pdf.jpg)](tasks-pdf.jpg) |
| **Source Markdown — Task list**<br>Markdown source: a task list | **PDF page — Task list**<br>PDF: a task list, with visible ticks |

The gallery with click-to-enlarge thumbnails is
[screenshots.html](screenshots.html), also published on
<https://packages.cohenscali.net/images/screenshots.html>.
