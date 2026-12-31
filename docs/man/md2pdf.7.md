---
title: MD2PDF
section: 7
header: md2pdf manual
---

# NAME

md2pdf - the Markdown that md2pdf understands, and how it becomes a PDF

# DESCRIPTION

This page describes what a document can hold for **md2pdf**(1) to render it
well: the fenced blocks that become images, the words that tune one block,
the front matter, and the way a report is laid out. The command-line options
are in **md2pdf**(1).

The Markdown is read by **pandoc**(1), with its usual extensions. md2pdf adds
a pass before pandoc: it finds the blocks below, renders them, and gives
pandoc a document in which each of them is already an image or a highlighted
block. The PDF is then made by WeasyPrint.

# FENCED BLOCKS

A block is recognised by the language tag on its opening fence:

**dot**
: A graph in the DOT language, rendered by graphviz. The block is given to
  **dot**(1) as written, so any graphviz attribute works.

**mermaid**
: A Mermaid diagram, rendered by a pinned mermaid-cli. It is installed with
  npm on first use, and needs Node.js.

**plantuml**, **puml**
: A PlantUML diagram, with or without *@startuml* and *@enduml*, rendered as
  a vector image by a pinned PlantUML jar. It needs Java. PlantUML runs in
  its sandbox profile: a diagram cannot read files or fetch URLs.

*no tag*
: A block with no language is looked at. A tree (a line with *├──* or
  *└──*) becomes a diagram of folders and files. A drawing made of *+*, *-*
  and *|* is redrawn with box-drawing characters, or as an SVG image. A block
  with strong clues of a language (diff, xml, html, cmake, makefile, bash,
  cpp, c, javascript) is given that language; any other stays plain.

**text**, **txt**, **plain**, **ascii**, **art**
: Plain text that md2pdf must not read as code. Lines too long for the page
  are set in a smaller type rather than folded.

Any other tag is a language for syntax highlighting, by **pandoc**(1).

A block that cannot be rendered stays as code, and md2pdf prints a warning.
A tree whose diagram would be too small to read stays as text, in a type
small enough for its widest line.

# BLOCK OPTIONS

Words after the language tag choose how one block is rendered. A block with
no tag needs one first, **text**:

    ```text tree=text
    project/
    ├── src/
    └── Makefile
    ```

The same words, in a comment on the line before the block, do the same and
stay invisible where the Markdown is shown as is. Only blank lines may
separate the comment from the block:

    <!-- md2pdf: tree=text page=landscape -->

The options are:

**tree=**\ *auto*\|*graph*\|*text*\|*svg*\|*none*
: How an ASCII tree is rendered. As **\--tree**.

**art=**\ *text*\|*svg*\|*none*
: How ASCII box art is drawn. As **\--ascii-art**; it works even with
  **\--ascii-art none**.

**scale=**\ *fit*\|*none*
: *fit* never folds a line. *none* keeps 9 pt type: long tree lines are
  folded under their comment, and a drawing is not enlarged to the width.

**page=landscape**
: The block gets landscape pages of its own. The document continues in
  portrait on a new page. It applies to diagrams, trees and drawings.

**theme=**\ *NAME*
: The theme of a Mermaid or PlantUML block, as **\--mermaid-theme** and
  **\--plantuml-theme**.

**rankdir=**\ *DIR*, **engine=**\ *ENGINE*, **auto=**\ *yes*\|*no*
: For a DOT block: the direction of the graph, the layout engine, and the
  re-layout of a diagram too large for the page. They are the block form of
  **\--dot-rankdir**, **\--dot-engine** and **\--dot-auto-layout**.

A block's option wins over the command line, which wins over the graph
source. An unknown value, or an option on a block it does not apply to, is a
warning and is ignored.

# NESTED BLOCKS

A block in a list item or after a *>* in a block quote is rendered like any
other, at any depth. The image takes the place of the block, indented with
its item or quote:

    1. Visualise the pipeline:

       ```dot
       digraph { rankdir=LR; md -> pandoc -> pdf; }
       ```

A fence inside a longer fence is text, not a block: it stays as it is
written, whatever the container. This is how a block is shown in an example:

    ````markdown
    ```mermaid
    flowchart LR
        A --> B
    ```
    ````

# MATH

Formulas use the TeX syntax of pandoc: *\$...\$* inline, and *\$\$...\$\$* on their
own for a centred display formula. They become vector images that follow the
size of the surrounding text. *\\tag{...}* on a display formula is shown as a
right-aligned label.

A formula that cannot be rendered stays as TeX source, with a warning: the
conversion itself never fails because of math. A literal dollar next to a
digit or a word can be read as a delimiter: write it *\\\$*.

# TABLES

A table stays inside the page. A word too long for its column, such as a
path, a URL or an identifier, is cut after a separator (*/*, *\_*, *.*, *-*,
*:*), and anywhere when a piece is still too long. Nothing is added to the
text: a path copied out of the PDF is the path.

pandoc sets the column widths from the dashes of the separator line as soon
as a line of the table is longer than 72 characters. When all the columns
have the same number of dashes, md2pdf sizes them from their content; give
them different numbers of dashes to choose the proportions.

# EMOJI

Emoji render in colour, from a font md2pdf ships, so that a document looks
the same wherever it is converted. pandoc's shortcodes work as well as the
characters themselves: *:rocket:* comes out as the rocket.

An emoji is measured as the width it draws: about twice a letter in a table,
and two cells of the fixed advance of an ASCII drawing. The pieces of one
emoji count once, so a flag, a skin tone and a family measure as the single
glyph each draws. A drawing holding an emoji is set as text, not as a vector
image, which cannot carry the font.

On Windows the font is optional and may be declined at installation; emoji
are then drawn in black and white, and nothing else changes.

# TASK LISTS

*- [ ]* and *- [x]* are task lists. A checked box carries a visible tick, and
the label stays on the line of the box.

# FRONT MATTER

A YAML block at the top of the file gives the title block:

    ---
    title: "Specification"
    subtitle: "Version 2"
    author: "A. Writer"
    date: "2026-12-01"
    lang: en
    ---

Without a *title*, the first level-1 heading names the document. **\--no-title**
leaves the title out of the page and keeps it in the PDF properties. A lone
*---* line elsewhere is a horizontal rule: md2pdf rewrites it so that pandoc
does not read it as the start of a metadata block.

# BOOKMARKS

The PDF has an outline that mirrors the headings of the document, with a
bookmark for the table of contents at the top. A document whose first
heading says its title carries that title once. **\--bookmarks-depth** limits
the levels, and **\--check-bookmarks** reads the outline back and fails if it
differs from the headings.

# HISTORY

**\--history** adds a section that lists the amendments of the document, read
from git. Each amendment has its date, its wording, the sections it touched
and its authors. The wording is the title of the merge or pull request, or a
commit trailer of the form *Doc-Change: <document id>: <text>*. With
**\--history-tags** the amendments are grouped by the release that first
contained them, the unreleased ones first. The Markdown file is never
modified.

# REPORTS

A specification or a test report wants a cover, numbered headings and a table
of contents whose entries lead to a page number. **\--number-sections**,
**\--toc-leaders**, **\--toc-page** and **\--css** give that, and are all off by
default.

**\--css** is where a project states its page setup. Every margin box of the
built-in sheet can be overridden, including the running head and the folio.
*content: none* on *@top-left* or *@bottom-right* removes them. A cover is a
named page, written as HTML in the document with every line starting in
column one: pandoc prints a line indented by four spaces or more as text.

# IMAGES

An image wider than the page is scaled down, and md2pdf warns about it when
the Pillow module is installed. A diagram taller than the page is scaled down
rather than clipped.

# SEE ALSO

**md2pdf**(1), **pandoc**(1), **dot**(1)

The manual: <https://github.com/rcoscali/md2pdf/wiki>

# AUTHOR

Rémi Cohen-Scali.
