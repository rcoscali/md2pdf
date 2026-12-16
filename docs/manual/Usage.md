# Usage

## The command line

```text
md2pdf [OPTIONS] input.md [output.pdf|output_dir]
md2pdf [OPTIONS] input1.md input2.md ... output_dir
```

The simplest form writes the PDF beside its source:

```sh
md2pdf doc.md                 # writes doc.pdf beside doc.md
md2pdf doc.md out/            # writes out/doc.pdf (out/ created if missing)
md2pdf a.md b.md pdf/         # writes pdf/a.pdf and pdf/b.pdf
```

## How the output path is read

An argument after the input is a **directory** when one of these holds:

- it already exists as a directory;
- it ends with `/`;
- it has no extension.

Anything else is a PDF path. An extension other than `.pdf` is refused before
conversion starts.

With several inputs, the last argument must be a directory: there is no way to
say which PDF goes where otherwise. Two inputs with the same basename are
refused before anything is converted, so `a/doc.md b/doc.md out/` fails
instead of silently overwriting one with the other.

## Several files at once

A failed conversion does not stop the others: the remaining files are still
converted, each failure is reported on stderr, and the exit status is 1 if any
of them failed. This makes `md2pdf *.md out/` safe to run in a loop or in CI.

## What the exit status means

| Status | Meaning |
|:-------|:--------|
| `0` | Every input converted |
| `1` | At least one input failed, or the arguments were refused |
| `2` | The command line itself was wrong (an unknown option, a missing input) |

A block that could not be rendered is **not** a failure: a Mermaid diagram
without npm, a `dot` block without graphviz, a PlantUML block without Java —
each stays as a code block, prints one warning, and the conversion succeeds.

## Following what happens

`--verbose` prints what was tried for each block and each step:

```sh
md2pdf --verbose report.md
```

That includes where the render cache is, how long it keeps an entry, and what
it reused:

```
md2pdf: render cache /home/me/.local/share/md2pdf/cache (8h)
md2pdf: render cache reused: dot 4 reused/0 rendered, mermaid 1 reused/0 rendered
```

Without `--verbose`, warnings still reach stderr, so a conversion that quietly
left a diagram as code is still visible in a build log.

## A first document

Create `demo.md`:

`````markdown
---
title: "A first document"
author: "Your name"
date: "2026-12-16"
---

# Introduction

Some prose, a list and a table.

| Column | Meaning |
|:-------|:--------|
| `a` | the first |

# A diagram

````dot
digraph G { A -> B; }
````
`````

Then:

```sh
md2pdf demo.md
```

`demo.pdf` appears beside it, with a title block, a linked table of contents,
a footer reading "page 1 / 2" and the diagram drawn by graphviz.

The YAML block at the top is optional, but it is what gives the PDF its
title: `/Title` in the properties comes from `title:` in the frontmatter,
falling back to the first `# ` heading, then to the file name. That matters
with `--no-title`, which drops the printed block and keeps the property.

## Converting a whole directory

```sh
md2pdf docs/*.md build/
```

The directory is created when missing. If you would rather have the PDFs
mirror a tree, run md2pdf once per directory — it converts files, not trees:

```sh
find docs -name '*.md' -print0 | xargs -0 -n1 -P4 md2pdf -o /dev/null 2>/dev/null || true
```

[[Options]] lists everything the command line accepts.
