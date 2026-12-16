# Troubleshooting

A conversion of md2pdf almost never fails outright. What goes wrong instead is
a block that stayed as code, a table that lost its last column, or a document
that came out with a shape you did not want. This page lists the usual causes
in the order they are worth checking.

## Start with --verbose

`--verbose` prints, on stderr, what was tried for each block:

- the settings in force and each block option read from a comment;
- the size of every diagram and the fraction it is shown at;
- the layouts tried by the auto layout, ranked, with the one applied marked;
- the type size chosen for each drawing;
- the language guessed for untagged code;
- the formulas rendered;
- the pandoc command, with its duration;
- where the render cache is, how long it keeps an entry, and what it reused.

```sh
md2pdf --verbose report.md report.pdf 2>md2pdf.log
```

A block that was silently left alone usually says why in that log, before any
guess about the cause is worth making.

## A block stayed as code

The conversion is designed to survive a renderer that is missing or a diagram
that does not compile: the block is printed as code and one warning gives the
reason. **This is not an exit status of 1** — the PDF exists and is complete,
minus that image.

| Symptom | Cause |
|:--------|:------|
| `dot` block stays as code | Graphviz is missing, or the graph has a syntax error |
| Mermaid block stays as code | npm is missing, the first install had no network, or mermaid-cli timed out |
| PlantUML block stays as code | `java` is missing, the JAR could not be downloaded, or the source has a syntax error — the warning then names its line |
| Formula stays as TeX | Node.js is missing, MathJax could not be installed, or pandoc rejected the formula |

`!include styles.iuml` inside a PlantUML block does not resolve: an include
would read a file relative to a temporary directory, so it is refused and the
block stays as code. Inline the content instead.

Nothing here needs a retry loop: fix the missing program, run the same command
again, and the cache means the blocks that did render are not drawn twice.

## A table lost its last column

md2pdf cuts the words of a table's cells to fit the page. Two cases escape it:

- **The table assumes a portrait page.** A table asked for on a landscape page
  is measured against the portrait width, so it may still overflow.
- **Too many columns.** When the pieces would be under about three characters
  wide, the table is wider than the page can usefully hold.

Split the table, or give it landscape pages through a `page=landscape` block
option on a nearby block or a `--css` named page. [[Tables]] has the details.

## A diagram is too small to read

A diagram larger than the page is shrunk to fit, never enlarged. When the
shrink is severe, the answer is to change the layout rather than the page:

```sh
md2pdf report.md --dot-auto-layout      # try the other direction
```

or, per block, `page=landscape`, or `scale=none` when you would rather have it
cut than shrunk. [[Diagrams]] lists every block option.

## The page shape is wrong

`--css` is resolved from **where you run md2pdf**, while images and includes
resolve from the document's directory. A stylesheet that is found from the
repository root and not from `/tmp` is the usual explanation for a build that
works locally and not in CI.

A missing stylesheet does not fail the conversion; it prints
`Warning: stylesheet not found: …, ignored.` and the document is rendered with
the built-in sheet. Look for that line before concluding that a CSS rule is
being ignored.

## Internal links point at file:// URIs

That is wkhtmltopdf, not WeasyPrint. wkhtmltopdf turns `[text](#anchor)` links
into `file://` URIs to a temporary file it has already deleted, and has no
support for the CSS `@page` margin boxes the page numbers are drawn in.

```sh
md2pdf report.md                            # WeasyPrint 67.0, pinned
md2pdf report.md --pdf-engine=wkhtmltopdf   # links do not survive
```

The default, `weasyprint`, never means "the one on the `PATH`": that name
selects the pinned venv. To use another installation, name its path —
`--pdf-engine=/usr/bin/weasyprint` — which is also how a distribution package
is chosen deliberately. Do that only with a reason: the pin exists so that two
machines produce the same page.

## The first conversion is slow

The first run installs WeasyPrint into a venv of its own, and the first
conversion of a document installs MathJax with npm and mermaid-cli, which
brings Chromium with it. All of that needs network access once, and none of it
is repeated afterwards. On a machine that has no network at all, the venv is
what stops the conversion; diagrams fall back to code and the document is
still produced.

## A syntax directory breaks every conversion

A file dropped into the pandoc syntax directory — by default
`~/.local/share/md2pdf/syntax/` — is given to pandoc before any conversion
runs. A malformed XML definition makes pandoc reject the whole command, which
looks like md2pdf failing rather than the definition.

```sh
md2pdf --no-syntax-dir report.md     # ignore the directory for one run
```

## Reporting a defect

Include the output of `--verbose` — the pandoc command, every warning, the
versions md2pdf chose — and the output of `md2pdf --version`. Read the
[CHANGELOG](https://github.com/rcoscali/md2pdf/blob/main/CHANGELOG.md) first: a
shape that changed between two releases is usually a deliberate change with a
note.
