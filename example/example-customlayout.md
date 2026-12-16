---
title: "Custom layout — the elements, one by one"
subtitle: "What a stylesheet alone can do to an md2pdf document"
author: "Rémi Cohen-Scali"
date: "2026-12-16"
lang: en
---

<div class="cover">
<img src="../images/cover-customlayout.svg" alt="Cover artwork">
<div class="plate">
<p class="kicker">md2pdf · report layout</p>
<h1>Custom layout</h1>
<p class="subtitle">A cover, a running head and a numbered body, drawn by a
stylesheet the project owns.</p>
</div>
<div class="meta">
<span><b>Example</b><br>example-customlayout.md</span>
<span><b>Stylesheet</b><br>example-customlayout.css</span>
<span><b>Option</b><br>--css</span>
</div>
</div>

# What this document is

`example/example.md` shows everything md2pdf *renders*: code, diagrams, ASCII
art, formulas. This document shows what md2pdf *lays out*, and it does so with
the single option `--css`. Nothing else is passed: no numbered sections, no
table of contents, no title block. What you see is a stylesheet's work.

The body is arranged so that each element of the layout appears next to the
source that produces it. Every rule quoted below is in
`example/example-customlayout.css`, and the result is on the page you are
reading.

| Element | Where it comes from | Where to look |
|:--------|:--------------------|:--------------|
| Full-bleed cover | `@page cover` + `.cover` | Page 1 of this file |
| Running head, left | `@top-left` | Top of every page |
| Running head, right | `@top-right` + `string-set` | Top of every page |
| Folio | `@bottom-right` | Bottom right |
| Headings, body text | `h1`–`h3`, `body` | This section |
| Callout box | `.note` | Two sections below |

The command that produced the PDF beside this file is one line:

```sh
md2pdf example/example-customlayout.md example/example-customlayout.pdf \
  --no-title --css example/example-customlayout.css
```

`--no-title` drops md2pdf's own title block, because the cover replaces it.
Without it the document would open with the title twice: once in the block, once
on the cover the stylesheet draws. The title stays in the PDF properties either
way.

# The cover

The cover is a **full-bleed page**: no margin, no running head, no folio. Three
declarations produce it, and none of them is an md2pdf option — the whole
mechanism is ordinary CSS, which is why `--css` is the option that makes it
possible.

## The named page

A named page is a page whose margin boxes are declared apart from the default
ones. The `@page cover` rule sets `margin: 0` and silences the two margin boxes
md2pdf fills; that is what removes the running head and the folio from this page
only.

```css
@page cover {
  margin: 0;
  @top-left     { content: none; }
  @top-right    { content: none; }
  @bottom-right { content: none; }
}
```

## Binding a block to it

`page: cover` binds a block to the named page; `break-after: page` sends the
body to the next page. Without the second declaration the first heading would
follow the cover on the same sheet.

```css
.cover {
  page: cover;
  width: 210mm;
  height: 297mm;
  break-after: page;
  position: relative;
  overflow: hidden;
}
```

## Writing the cover in the document

The cover is raw HTML in the Markdown, and **every line of it starts in column
one**. This is the one trap in the whole recipe: pandoc passes a raw HTML block
through verbatim, but a line indented by four spaces or more inside that block
is read as a Markdown code block, and the tag is printed as text on the page.
An indented `<div class="plate">` therefore prints `<div class="plate">`.

```html
<div class="cover">
<img src="../images/cover-customlayout.svg" alt="Cover artwork">
<div class="plate">
<p class="kicker">md2pdf · report layout</p>
<h1>Custom layout</h1>
</div>
</div>
```

The artwork is `images/cover-customlayout.svg`, a plain SVG with a `viewBox`.
It is stretched to the page by the box the stylesheet gives it rather than by
`object-fit`, which WeasyPrint does not implement — so it is authored at the A4
ratio, 1240 × 1754, and the stretch distorts nothing. A photograph would take
the same rules; an SVG is used here so the example needs no binary asset and no
particular fonts.

<div class="note">
<p><b>The cover is not a section.</b> It publishes no <code>string-set</code>,
so the running head does not name it. That is the intended reading: the head
appears from the first body page, where the document proper begins.</p>
</div>

# The page setup

Every margin box of the built-in sheet can be overridden. This document
overrides three of them: the running head on the left, the current section on
the right, and the folio.

```css
@page {
  size: A4;
  margin: 22mm 20mm 24mm;
  @top-left     { content: "md2pdf — custom layout"; }
  @top-right    { content: string(section); }
  @bottom-right { content: "page " counter(page) " / " counter(pages); }
}
```

`counter(page)` and `counter(pages)` are resolved by the engine, so the folio is
right without a second pass over the document. Setting `content: none` on a
margin box removes it, which is how the cover loses its head and its folio
while the rest of the document keeps them.

## The running head that follows the section

`string(section)` in the right margin box repeats a value the headings publish.
The `string-set` declaration is what publishes it:

```css
h1 { string-set: section content(); }
```

The effect is visible at the top right of this page: the head names *this*
section, not the document. Change section and the head changes with it.

# Headings and body text

The stylesheet sets the body in a serif face and the headings in a sans-serif
one, which is the oldest rule in technical typesetting and the reason a report
reads as one even when the text is dense. md2pdf's own headings carry a rule
underneath; the reset removes it, because a second rule under a heading that
already has a running head above it reads as an accident.

```css
h1, h2, h3 {
  font-family: "Liberation Sans", Arial, sans-serif;
  border: none;
  padding: 0;
  color: #0e2338;
}
body {
  font-family: "Liberation Serif", Georgia, serif;
  font-size: 10.5pt;
  line-height: 1.45;
}
```

`h1` also takes `page-break-before: always`, so each part of the document starts
a page of its own, with `h1:first-of-type` exempt so the first one does not add
a blank page after the cover.

<div class="note">
<p><b>This is the callout.</b> A bordered block, defined once as <code>.note</code>
in the stylesheet, and used three times in this document. It is here to show
that arbitrary HTML written in the Markdown takes the project's styles — which
is the second half of what <code>--css</code> buys.</p>
</div>

# The caveat worth knowing

A stylesheet wins at **equal specificity** with the built-in one, not before it.
A rule the built-in sheet states more precisely still wins, and the result is a
document whose text is larger than the sheet asked for: `body { font-size: 11pt;
line-height: 1.5 }` is part of md2pdf's own sheet, and a bare
`html { font: 10.5pt Arial }` does not touch it, because `body` is a descendant
of `html` and its own declaration wins on the elements inside it.

State the property on `body` as well when the size matters:

```css
html { font: 10.5pt Arial, sans-serif; }
body { font: 10.5pt Arial, sans-serif; }   /* the one that takes effect */
```

The same applies to `th, td { border: 1px solid #ccc; padding: 4px 8px }` from
the built-in sheet: a table the stylesheet leaves undecorated still gets that
grey box, so an undecorated table has to say so.

| The document keeps | Because |
|:-------------------|:--------|
| Its diagrams | `dot`, `mermaid` and `plantuml` run before the layout |
| Its syntax colours | `--highlight-style` is orthogonal to `--css` |
| Its formulas | with `--math` left at its default |
| Its tables | the table filter runs whether or not a sheet is given |

# Regenerating this pair

The document, the stylesheet and the artwork are all committed next to the PDF
they produce:

```sh
md2pdf example/example-customlayout.md example/example-customlayout.pdf \
  --no-title --css example/example-customlayout.css
```

The image path in the document is relative to the document's directory
(`../images/cover-customlayout.svg`), because pandoc runs from there. A relative
`--css` path, on the other hand, is resolved from where you call `md2pdf`; the
command above is written to be run from the repository root.
