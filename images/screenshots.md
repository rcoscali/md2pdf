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

The gallery with click-to-enlarge thumbnails is
[screenshots.html](screenshots.html), also published on
<https://packages.cohenscali.net/images/screenshots.html>.
