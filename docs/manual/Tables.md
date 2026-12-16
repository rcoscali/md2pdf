# Tables

## The problem

A table cannot be narrower than the longest word of each of its columns. A cell
holding a path, a URL, a long identifier or inline code used to push the table
past the right margin, where its last column was cut off — silently, since a
PDF has no scrollbar.

## What md2pdf does

md2pdf estimates the width of every table before pandoc sees it. A table that
fits is left alone. One that does not has the words too long for the page cut
into pieces:

1. after a separator first — `/`, `_`, `.`, `-`, `:` and the like — because a
   path or an identifier reads better cut at a separator;
2. anywhere, when a piece is still too long.

Nothing is added to the text: a path copied out of the PDF is the path, with
no inserted hyphen or ellipsis. Columns holding only short words keep them
whole, and because a line may break between two inline-blocks, the cut adds no
character either.

Header cells are preserved: the words of ordinary cells are cut first, as
small as needed, and a header word is cut only when that is not enough. A
header is what a reader scans to find the column, so it is the last thing to
sacrifice.

## Choosing the column widths

pandoc sets column widths from the dashes of the separator line as soon as one
line of the table is longer than 72 characters. When every column has the same
number of dashes, md2pdf ignores those widths and sizes the columns from their
content.

To choose the proportions yourself, give the columns different numbers of
dashes:

```markdown
| Name | Description |
|:-----|:---------------------------------------|
| `a`  | a short word, then a long prose column   |
```

## When it can still overflow

The estimate assumes a portrait page. With more columns than a page can hold —
pieces would be under about three characters wide — the table may still
overflow. The answers are to split the table, or to put it on a landscape
page:

```css
@page landscape { size: A4 landscape; }
.landscape { page: landscape; }
```

A table that is genuinely too wide for the page is a table with too many
columns, and no amount of shrinking makes it readable.

## Checking a PDF you produced

Overflow is hard to see by eye when a table's last column is merely narrow.
Extract the text with its positions and find the largest right edge:

```sh
pdftotext -bbox report.pdf - | grep -o 'xMax="[0-9.]*"' \
  | cut -d'"' -f2 | sort -g | tail -1
```

Compare it with the page width `pdfinfo report.pdf` prints under `Page size`.
An edge that stays below it is a document that fits.
