# md2pdf screenshots

What matters here is the rendering, not the document. Each screenshot shows how
**md2pdf** turns Markdown into a PDF page: the dark captures are the Markdown
*source* — ASCII art or code blocks, side by side in an editor — and the white
ones are the resulting *PDF pages*, where ASCII-art trees are re-drawn by
graphviz and code blocks are syntax-highlighted with pandoc's `tango` or
`pygments` theme. Each thumbnail links to the screenshot at full size.

| | |
|:--:|:--:|
| [![Markdown source containing an ASCII-art directory tree](2026-12-01_12-26.jpg)](2026-12-01_12-26.jpg) | [![Markdown source, second screen of the same ASCII-art tree](2026-12-01_12-27.jpg)](2026-12-01_12-27.jpg) |
| **Source Markdown — ASCII art**<br>An ASCII-art directory tree | **Source Markdown — ASCII art**<br>The same tree, continued |
| [![Markdown source containing a shell code block](2026-12-01_12-28.jpg)](2026-12-01_12-28.jpg) | [![Markdown source containing a line-numbered CMake code block](2026-12-01_12-28_1.jpg)](2026-12-01_12-28_1.jpg) |
| **Source Markdown — code**<br>A shell block | **Source Markdown — code**<br>A line-numbered CMake block |
| [![Markdown source containing a CMake code block](2026-12-01_12-29.jpg)](2026-12-01_12-29.jpg) | [![PDF page where the ASCII-art tree is re-drawn as a graphviz diagram](2026-12-01_12-30.jpg)](2026-12-01_12-30.jpg) |
| **Source Markdown — code**<br>A CMake block | **PDF page — graphviz auto-layout**<br>An ASCII-art tree re-drawn by graphviz |
| [![PDF page with syntax-highlighted code, tango theme](2026-12-01_12-31.jpg)](2026-12-01_12-31.jpg) | [![PDF page with a syntax-highlighted diff, tango theme](2026-12-01_12-32.jpg)](2026-12-01_12-32.jpg) |
| **PDF page — tango**<br>Highlighted code | **PDF page — tango**<br>A highlighted diff |
| [![PDF page with syntax-highlighted code, pygments theme](2026-12-01_12-35.jpg)](2026-12-01_12-35.jpg) | [![PDF page with syntax-highlighted shell and CMake, pygments theme](2026-12-01_12-36.jpg)](2026-12-01_12-36.jpg) |
| **PDF page — pygments**<br>Highlighted code | **PDF page — pygments**<br>Highlighted shell and CMake |
| [![PDF page with a syntax-highlighted CMake block, pygments theme](2026-12-01_13-01.jpg)](2026-12-01_13-01.jpg) | [![PDF page with syntax-highlighted diffs, pygments theme](2026-12-01_13-02.jpg)](2026-12-01_13-02.jpg) |
| **PDF page — pygments**<br>Highlighted CMake | **PDF page — pygments**<br>Highlighted diffs |
| [![PDF page with syntax-highlighted CMake and shell, pygments theme](2026-12-01_13-03.jpg)](2026-12-01_13-03.jpg) | |
| **PDF page — pygments**<br>Highlighted CMake and shell | |

## Diagrams, tables, math and task lists

Each kind of block md2pdf renders, as Markdown source (left) and as the PDF
page it produces (right).

| Source Markdown | PDF page |
|:--:|:--:|
| [![Markdown source of an ASCII-art box diagram](ascii-source.jpg)](ascii-source.jpg) | [![PDF page showing an ASCII-art box diagram](ascii-pdf.jpg)](ascii-pdf.jpg) |
| **Source Markdown — ASCII art**<br>an ASCII-art box diagram | **PDF page — ASCII art**<br>re-drawn with box-drawing characters |
| [![Markdown source of an ASCII-art directory tree](tree-source.jpg)](tree-source.jpg) | [![PDF page showing an ASCII-art directory tree](tree-pdf.jpg)](tree-pdf.jpg) |
| **Source Markdown — ASCII tree**<br>an ASCII-art directory tree | **PDF page — ASCII tree**<br>re-drawn by graphviz as a folder diagram |
| [![Markdown source of a dot block](dot-source.jpg)](dot-source.jpg) | [![PDF page showing a dot block](dot-pdf.jpg)](dot-pdf.jpg) |
| **Source Markdown — DOT diagram**<br>a dot block | **PDF page — DOT diagram**<br>rendered by graphviz |
| [![Markdown source of a mermaid flowchart](mermaid-source.jpg)](mermaid-source.jpg) | [![PDF page showing a mermaid flowchart](mermaid-pdf.jpg)](mermaid-pdf.jpg) |
| **Source Markdown — Mermaid diagram**<br>a mermaid flowchart | **PDF page — Mermaid diagram**<br>rendered by mermaid-cli |
| [![Markdown source of plantuml sequence and class diagrams](plantuml-source.jpg)](plantuml-source.jpg) | [![PDF page showing plantuml sequence and class diagrams](plantuml-pdf.jpg)](plantuml-pdf.jpg) |
| **Source Markdown — PlantUML diagrams**<br>plantuml sequence and class diagrams | **PDF page — PlantUML diagrams**<br>rendered as vector images |
| [![Markdown source of tables, one with a path too long for its column](table-source.jpg)](table-source.jpg) | [![PDF page showing tables, one with a path too long for its column](table-pdf.jpg)](table-pdf.jpg) |
| **Source Markdown — Table**<br>tables, one with a path too long for its column | **PDF page — Table**<br>kept inside the page |
| [![Markdown source of inline and display formulas](math-source.jpg)](math-source.jpg) | [![PDF page showing inline and display formulas](math-pdf.jpg)](math-pdf.jpg) |
| **Source Markdown — Math**<br>inline and display formulas | **PDF page — Math**<br>rendered with MathJax |
| [![Markdown source of a task list](tasks-source.jpg)](tasks-source.jpg) | [![PDF page showing a task list](tasks-pdf.jpg)](tasks-pdf.jpg) |
| **Source Markdown — Task list**<br>a task list | **PDF page — Task list**<br>with visible ticks |

The gallery with click-to-enlarge thumbnails is
[screenshots.html](screenshots.html), also published on
<https://packages.cohenscali.net/images/screenshots.html>.
