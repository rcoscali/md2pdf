# Report documents

A specification, a design note or a test report has a shape of its own: a
cover, a header and footer of its own, numbered headings, and a table of
contents whose entries lead the eye to a page number. Four options cover that
without giving up md2pdf's diagram and syntax-highlighting pipeline.

```sh
md2pdf spec.md spec.pdf --no-title --number-sections \
  --toc-leaders --toc-page --css house-style.css
```

## The four options

| Option | What it does |
|:-------|:-------------|
| `--css FILE` | A stylesheet applied after the built-in one, so its rules win at equal specificity |
| `--number-sections` | pandoc numbers the headings, in the body and in the contents |
| `--toc-leaders` | Dotted leaders with a right-aligned page number per entry |
| `--toc-page` | Pages of its own for the table of contents |

All four are off by default: an existing document converts exactly as it did
before they existed.

Do not combine `--number-sections` with a document whose headings already
carry a number in their text, or the number appears twice.

`--toc-leaders` draws the page numbers from `target-counter`, so a second
pass over the document is not needed and the numbers are right on the first
run.

`--toc-page` skips the break when the table of contents is the first element,
so a document converted with `--no-title` gets no blank page 1.

## A house style

`--css` is where a project states its page setup. Every margin box of the
built-in sheet can be overridden, including the running head and the folio:

```css
@page {
  size: A4;
  margin: 25mm 20mm 20mm;
  @top-left {
    content: "ACME — Technical Specification";
    font-size: 8pt;
    color: #555;
  }
  @bottom-right {
    content: "Page " counter(page) "/" counter(pages);
    font-size: 8pt;
  }
}
```

Setting `content: none` on `@top-left` or `@bottom-right` removes the
built-in running head and folio.

The path is resolved from **where you run md2pdf**, not from the document's
directory, because pandoc runs in the latter. A relative `--css` is therefore
relative to the caller.

Repeat `--css` to stack several sheets; the last one named wins.

## A full-bleed cover

A cover is a named page, bound to a block that fills it:

```css
@page cover {
  margin: 0;
  @top-left     { content: none; }
  @bottom-right { content: none; }
}
.cover {
  page: cover;
  width: 210mm;
  height: 297mm;
  break-after: page;
}
```

The cover is then written as HTML in the document. Two rules matter, and both
are easy to get wrong:

- **Every line of the raw HTML starts in column one.** pandoc parses any line
  of a raw HTML block indented by four spaces or more as a Markdown code block,
  and prints it as escaped text. Indenting the HTML "for readability" is what
  turns a cover into visible source code.
- **State the colour on the heading itself.** The template's own `h1 { color }`
  beats a colour inherited from a container, so a white title on a dark plate
  needs `color` set on `.cover h1`, not on `.cover`.

WeasyPrint implements neither `display: flex` nor `object-fit`. Three credit
columns need float and `width`, and an image stretched to the page needs to be
authored at the page's aspect ratio — 1240 × 1754 for A4 — because the box
stretches it and there is no `object-fit` to crop it.

`example/example-customlayout.md` in the repository is a complete worked
example, with its stylesheet and its rendered PDF. It is the recipe above
written out, and it says beside each element which rule produces it.

## The built-in sheet

The stylesheet md2pdf starts from is small, and a house style will want to
override several of its rules:

| Rule | What it sets |
|:-----|:-------------|
| `body` | DejaVu Sans 11pt, line-height 1.5, `color: #222` |
| `h1` | 20pt with a bottom border |
| `h2` | 16pt with a bottom border |
| `h3` | 13pt |
| `pre, code` | DejaVu Sans Mono 9pt, light background, padding, radius |
| `blockquote` | a left rule and grey text |
| `table` | `border-collapse`, full width |
| `th, td` | 1px border, padding, `word-wrap` |
| `@page` | `margin: 2cm` |

`--css` is applied after that sheet, so a rule of equal specificity wins.
Note the selector: `body` carries the font, so overriding `html` changes
nothing. The `@page :first` rule drops the running head and the folio on page
one; a cover written as a named page overrides that too, since it names its
own page.

The running head and the folio are added by a separate sheet, which
`--no-page-numbers` leaves out entirely. Dropping only one of the two is a
`--css` rule setting `content: none` on its margin box.

## An automated example

`example/example-customlayout.md` is rendered by:

```sh
md2pdf example/example-customlayout.md example/example-customlayout.pdf \
  --no-title --toc-depth 0 --css example/example-customlayout.css
```

`--toc-depth 0` is `--no-toc`: that example documents the layout rather than
being a report, so it deliberately has no table of contents. Run the command
from the repository root, since `--css` is resolved from there.
