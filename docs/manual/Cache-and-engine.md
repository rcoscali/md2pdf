# The pinned engine and the cache

Two things md2pdf manages for you: which WeasyPrint renders the PDF, and where
the rendered diagrams are kept between runs.

## Why WeasyPrint is pinned

Two WeasyPrint versions can lay the same table out differently: 61.1 pushed a
wide table off the page where 67.0 fits it. A deliverable cannot change shape
because a workstation upgraded a library, so md2pdf never uses the WeasyPrint
found on the `PATH` by default.

On first use it creates a venv of its own at:

```
${XDG_DATA_HOME:-~/.local/share}/md2pdf/weasyprint-67.0/
```

It uses `uv` when available, `python3 -m venv` plus pip otherwise, and needs
network access once.

| To | Do |
|:---|:---|
| Move the venv | Set `MD2PDF_VENV` |
| Use another weasyprint | `--pdf-engine=/path/to/weasyprint` |
| Use another engine | `--pdf-engine=wkhtmltopdf`, with a warning |

WeasyPrint is the default because it turns `[text](#anchor)` links and the
table of contents into real PDF destinations, and supports the CSS `@page`
margin boxes the page numbers are drawn in. wkhtmltopdf turns internal links
into `file://` URIs to a deleted temporary file and has no page numbers, which
is why it is allowed but warned about.

## The render cache

Diagrams and formulas are the slow part of a conversion: Graphviz, Mermaid,
PlantUML and MathJax each start a program, and Mermaid starts a browser. The
same ones come back, too — a document rebuilt after a prose edit has the same
diagrams in it. md2pdf keeps every image it renders on disk and reads it back
the next time, which roughly halves the time a rebuild takes.

| Platform | Where |
|:---------|:------|
| Linux, macOS | `${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache/` |
| Windows | `%LOCALAPPDATA%\md2pdf\cache\` |

The directory holds one sub-directory per kind of image (`dot`, `mermaid`,
`plantuml`, `mathjax`). Its files are named after everything that can change
what is drawn: the source of the block, the options it is rendered with, and
the version of the renderer. A newer Graphviz or a different DPI therefore
never reads an image drawn by the old one, and nothing needs clearing by hand
after an upgrade.

An entry is swept once it has not been written for 8 hours: rebuilding the
same document the next working day draws its diagrams again, once, and the
cache of a machine that no longer converts anything does not grow for ever.
The sweep runs in the background at the start of a conversion, so it costs no
time, it never delays the conversion, and it only ever deletes what that
conversion will not read again.

## Configuring it

Three environment variables configure the cache. The options of the same
names do the same thing for one run.

| Variable | What it does |
|:---------|:-------------|
| `MD2PDF_CACHE` | `0`, `off`, `no`, `false`, `none` or `disabled` turns it off |
| `MD2PDF_CACHE_DIR` | The directory, instead of the default above |
| `MD2PDF_CACHE_MAX_AGE` | `900`, `90s`, `45m`, `8h`, `7d`; `0` keeps entries for ever |

**The environment wins over the options.** A value the installer or a shell
profile set is not overridden by an option that was not given. That rule
exists so an administrator can turn the cache off for a whole fleet and have
it stay off.

```sh
md2pdf --no-cache report.md          # draw everything again, write nothing
md2pdf --cache-dir /tmp/c report.md  # a cache of its own, e.g. on a tmpfs
MD2PDF_CACHE_MAX_AGE=7d md2pdf report.md
```

The cache is only ever a copy of something md2pdf can draw again: deleting the
directory by hand, or emptying it, costs one slower conversion and nothing
else. `--verbose` prints where it is, how long it keeps an entry, and what was
reused.
