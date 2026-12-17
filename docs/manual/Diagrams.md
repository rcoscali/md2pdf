# Diagrams

Four kinds of block become an image: `dot`, Mermaid, PlantUML, and the ones
md2pdf recognises on its own — ASCII trees and box art. Each is rendered
before pandoc runs, and the document pandoc sees already holds the image.

## DOT

Fenced blocks tagged `dot` are rendered with graphviz:

````markdown
```dot
digraph G { A -> B; }
```
````

The block is passed to `dot` as written, so any graphviz attribute works.
`--dot-engine` picks another layout engine (`neato`, `fdp`, `sfdp`, `circo`,
`twopi`, `osage`) when the graph calls for it, and `--dot-attr rankdir=LR`
forces an attribute on every diagram. `--dot-rankdir LR` is the same thing
for that one attribute.

A diagram wider or taller than the page is scaled down to fit it, rather than
clipped. When the scaling would make the labels unreadable,
`--dot-auto-layout` asks graphviz to lay the graph out again at the page's
shape instead, which is usually worth doing for a wide tree.

Without graphviz, or with `--no-dot`, `dot` blocks stay as code.

## Trees

An untagged fenced block holding an ASCII tree becomes a diagram. A line with
`├──` or `└──` marks it as a tree; a `│` alone does not count, so a code
block that happens to contain box-drawing characters is left alone.

````markdown
```
project/
├── src/
│   ├── main.c
│   └── utils.c
└── Makefile
```
````

On a tree line, what follows the name after two spaces or a `#` is a comment:
it is drawn under the name in smaller type. Lines holding only `│` are
spacing.

A large tree makes a diagram too wide for the page. `--tree` says what to do
with every tree, and `tree=` does so for one block:

| Mode | Result |
|:-----|:-------|
| `auto` (default) | The diagram, unless its labels would be under 6 pt once shrunk; then the text |
| `graph` | Always the diagram |
| `text` | The text, in a type small enough for the widest line to fit: no line is folded, so the tree keeps as many lines as the source |
| `svg` | The text as one vector image filling the width; it cannot split across pages |
| `none` | The plain code block |

`text` is the mode that keeps a tree readable when it is deep: the diagram
shrinks the labels, the text shrinks the type, and the type can be read
further down. Under 6 pt a note gives the size that `page=landscape` would
allow.

When `auto` keeps the text, it ranks every rendering by the size its text
would have on the page:

```console
Note: a directory tree of 51 entries is kept as text: as a diagram its labels
would be 4.0 pt, under 6 pt. Its renderings, best first (size of the text on
the page):
    tree=text page=landscape       9.0 pt   text
  * tree=text                      8.3 pt   text   (applied)
    tree=svg                       8.3 pt   one image, never split across pages
    tree=svg page=landscape        7.4 pt   one image, never split across pages
    tree=graph                     4.0 pt   diagram
    tree=graph page=landscape      3.5 pt   diagram
```

Sizes above 9 pt count as 9 pt, a folded text loses half a point, and at equal
size the order is diagram, then text, then image, then portrait before
landscape. `auto` never turns the page itself: a landscape page is something
you ask for.

## Box art

A drawing made of `+`, `-` and `|` — the ASCII equivalent of a frame — is
recognised as box art rather than as a tree. `--ascii-art` decides what
happens to it:

| Mode | Result |
|:-----|:-------|
| `text` (default) | Redrawn in place with box-drawing characters |
| `svg` | Drawn as one vector image filling the page width |
| `none` | Left exactly as written |

The `svg` form is what makes a wide drawing legible: as text it flows across
pages and its alignment is lost, as an image it is scaled to the width and
stays whole. `--ascii-art-font FILE` draws the glyphs of that TrueType font as
vector outlines instead of using an installed font, which is what makes the
result independent of the machine that opens the PDF.
`--list-ascii-art-fonts` lists the installed fonts that can draw it — every
box-drawing character, printable ASCII, and one advance width.

## Block options

Words after the language tag choose how that one block is rendered. A block
without a tag needs one first (`text`):

````markdown
```text tree=text
project/
├── src/
└── Makefile
```
````

The recognised words are `tree=`, `ascii-art=`, `theme=`, `page=` and the
`dot-` ones. `page=landscape` puts that block on a landscape page, which is
the usual answer for a diagram that cannot shrink further.

## Long lines

A text block with lines wider than the page is set in a smaller type so that
no line is folded: folding a directory tree or a table of fixed-width columns
destroys the alignment that made it worth drawing. Under 6 pt md2pdf prints a
note giving the size `page=landscape` would allow, and leaves the choice to
you.

## In lists and block quotes

A block under a list item or after a `> ` is rendered like any other, at any
depth. The image takes the place of the block, indented with its item or
quote:

````markdown
1. Visualise the pipeline:

   ```dot
   digraph { rankdir=LR; md -> pandoc -> pdf; }
   ```

> ```mermaid
> flowchart LR
>     A --> B --> C
> ```
````

This holds for every kind of block above — `dot`, Mermaid, PlantUML, trees
and box art — and for the block options. A fence inside a longer fence stays
as it is written, whatever the container.

## Seeing what was tried

`--verbose` prints, for every block, which rendering was attempted and why one
was chosen over another. That is the first thing to read when a diagram came
out as code and the reason is not obvious.

## Mermaid

Fenced blocks tagged `mermaid` are rendered to PNG:

````markdown
```mermaid
graph TD
  Start --> Done
```
````

The first document with a Mermaid block installs mermaid-cli 11.17.1 with npm
in `${XDG_DATA_HOME:-~/.local/share}/md2pdf/mermaid-cli-11.17.1/` — about
480 MB, once. md2pdf uses the first of `google-chrome`, `google-chrome-stable`,
`chromium` and `chromium-browser` found on the `PATH`; without one, puppeteer
downloads its own Chromium (about 170 MB, in `~/.cache/puppeteer`), which
needs the usual Chrome system libraries.

`theme=` on the opening line sets a block's theme and `--mermaid-theme` sets
it for every block; the block wins. A `%%{init: {...}}%%` directive written in
the diagram wins over both, as in Mermaid itself.

Without npm, with `--no-mermaid`, or when a diagram cannot be rendered (no
network for the install, syntax error, timeout), the block stays as code and
md2pdf prints one warning with the reason. The conversion never fails because
of Mermaid.

## PlantUML

Fenced blocks tagged `plantuml` or `puml` are rendered as vector images, so
the text of a diagram stays sharp at any zoom and can be searched and copied
in the PDF.

````markdown
```plantuml
Alice -> Bob: request
Bob --> Alice: answer
```
````

`@startuml` and `@enduml` are added when the block holds the body alone. A
block that starts with its own `@start…` line (`@startmindmap`,
`@startgantt`, `@startjson`, …) is passed as it is.

The jar is downloaded once, on first use, and cached. `--plantuml-jar` selects
another one. `--plantuml-server URL` renders through a server instead, which
sends the diagram's source to it; that is a decision about confidentiality,
not about convenience, so it is never the default.
