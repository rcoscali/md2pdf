# `--gen-format`: DOCX and XLSX output

Date: 2026-12-18. Status: the maintainer chose the approach: pandoc for every
format, and templates with tags. Two inputs from the maintainer are still to
come (see [Open questions](#open-questions)). No plan has been written yet.

## Intent

The maintainer writes specifications in Markdown and delivers them to an
organisation whose native document format is Word. Some of its documents are
spreadsheets by nature, compliance matrices first of all. md2pdf should
produce those formats from the same Markdown:

```
md2pdf --gen-format pdf|docx|xlsx spec.md
```

**Why the output must be a finished document.** The DOCX is filed in the
organisation's document management system (DMS). The DMS converts it to PDF
with Word, runs it through an electronic signature workflow and publishes the
PDF to suppliers. The workflow overlays the signers' names, signature images
and dates on the cover. The document is then archived and printed. Nobody
opens the DOCX in Word to change it, so it has to be complete and correct
as md2pdf writes it. The same goes for the XLSX.

The work comes in two phases, designed together so that they share code:

1. **DOCX**: the specification.
2. **XLSX**: its compliance matrix, taken from the requirement tables of the
   same Markdown. This replaces a macro the organisation used to run on the
   Word document.

## Goals

- `--gen-format pdf|docx|xlsx`. The default stays `pdf`.
- **DOCX, complete as written:**
  - the front matter of the organisation's template: cover, signatories,
    version history, references, and the table of contents, list of figures
    and list of tables;
  - a header and footer with the document's own number and version;
  - then the Markdown content: diagrams as pictures, formulas as Word
    equations, and numbered captions.
- **Page numbers are computed by Word in the DMS, not by md2pdf** (see the
  spike below).
- **History survives** in both formats. The `--history` amendments fill the
  template's version history table in the DOCX and the cover sheet's
  revision table in the XLSX.
- **XLSX (phase 2):** the compliance matrix. It has one row per requirement,
  taken from the requirement tables of the Markdown, in the layout of a
  workbook template.
- **The PDF output does not change.**

## Non-goals

- Making the DOCX pleasant to edit. Only how it looks, and how Word converts
  it, matter.
- Computing page numbers or laying pages out. md2pdf is not a Word layout
  engine.
- Reproducing the template's special requirement-table styles. They existed
  only for the old macro, and requirement tables stay ordinary tables in the
  DOCX.
- Phase 2 does not author rich workbooks from Markdown: formulas, bit-level
  frame layouts built with merged cells, conditional formatting. A general
  "one Markdown table becomes one sheet" output may come later; it is not
  part of this design.

## Anti-goals

The feature fails, even if it technically works, if any of these happens:

- the DMS shows an empty table of contents, wrong page numbers, or a
  "the file is corrupt" prompt;
- the cover is rebuilt approximately, so that the signature overlay lands in
  the wrong place;
- anything from the template leaks into a generated document (its pictures,
  names, numbers), or into this public repository (the template, the sample
  documents, organisation-specific code or names);
- it needs Word or LibreOffice installed. The maintainer would rather drop
  the feature than pay that price;
- a PDF-only option is silently ignored with another format.

## Constraints and findings

### Today's pipeline

The current pipeline runs in this order:

1. The preprocessing turns every DOT, Mermaid and PlantUML diagram, tree and
   piece of ASCII art into raw HTML in the Markdown: `<div><img
   src="data:…"></div>`, or a `<pre>` with a computed font size.
2. MathJax formulas become `<img>` elements in the pandoc AST.
3. pandoc writes HTML with md2pdf's template, CSS and Lua table filter.
4. WeasyPrint makes the PDF.

**pandoc's DOCX writer drops raw HTML.** Every diagram, tree, drawing and
MathJax formula would vanish from a DOCX without an error.

The same writer handles everything else well, as checked with pandoc 3.1.3
and 3.14:

- a Markdown image with a `data:` URI is embedded;
- TeX math becomes native Word equations (OMML);
- a pipe table becomes a Word table.

### pandoc with the organisation's template as `--reference-doc`

- **pandoc 3.1.3 writes a corrupt package.** That is the version of
  Ubuntu 24.04, and the deb and rpm packages use the distribution's pandoc.
  It gives two relationships the same id: a footer and an image both get
  `rId20`, and Word reports a corrupt file. pandoc 3.14, the version in the
  Windows bundle, does not.
- **Every version copies all the template's pictures.** They land in the
  output (5 MB for the sample template, the figures of another
  specification), with relationships the body never uses. That is a size
  problem, and it leaks the template's content.
- **Every version loses the template's header and footer.** pandoc does not
  keep the ones of the template's last section: the test output pointed at
  empty ones. The document number, the classification marking and the page
  number were lost.
- **pandoc ignores the template's body.** That includes the cover,
  signatories, version history and the table-of-contents fields. It also
  writes the table of contents as an empty field and does not set
  `w:updateFields`.
- **Headings use Word's built-in `Heading 1`–`Heading 9` styles**, as in
  the template, and the template numbers them through its styles.

### Spike: who fills the page numbers (2026-12-18)

A throwaway DOCX, kept outside the repository, was built with the
template's styles. Every page number in it was cached as `?`.

It contained:

- a table of contents field with its entries written, page numbers as
  `PAGEREF` fields;
- the same entries outside any table-of-contents field;
- an empty list-of-figures field;
- a list of tables with plain-text page numbers;
- `PAGEREF` and `REF` fields in the text;
- a `PAGE` field on each page;
- `w:updateFields` set.

**Through the DMS**, the published PDF said "Microsoft Word for Microsoft
365". Every number was right, including the list of figures generated from
an empty field. Word in the DMS refreshes all fields.

**Through LibreOffice**, used only for comparison and not as a dependency,
it refreshed `PAGEREF` and `PAGE` outside table-of-contents fields, and
nothing inside them.

**Conclusion:** md2pdf writes fields and sets `w:updateFields`, and does not
compute page numbers. Writing the entries in advance is optional; it only
helps a reader who previews the DOCX before it is converted.

### Other constraints

- **The repository is public.** The template, the sample specification and
  workbook, and the matrix example stay outside git. Tests use a neutral
  template generated by the tests themselves.
- **md2pdf has no Python runtime dependency** (`dependencies = []`). DOCX
  and XLSX are zip files of XML: the standard library's `zipfile` and
  `xml.etree` are enough. There is no YAML parser in the standard library,
  but pandoc parses the YAML frontmatter, and its JSON AST holds the
  metadata. md2pdf already converts through the AST for formulas.
- **The template has several sections:** the cover's header and footer
  differ from the body's. The signature overlay depends on where the cover's
  tables are.
- **The sample workbook** has about 2,000 formulas, 800 merged cells,
  conditional formatting, frozen panes and print areas. Its cover sheet
  carries a revision table (`No | Rev | Sheet | Issue | Reason | Date |
  Editor`).

## Approaches

### How to produce the formats

1. **pandoc for every format, with one preprocessing step (chosen).** The
   preprocessing renders each block once and lets an emitter per format
   write it. DOCX comes from pandoc's DOCX writer and is then assembled into
   the template. XLSX comes from pandoc's JSON AST and is written with
   `zipfile`. There is no new dependency, and pandoc already ships with
   every package. The cost is that every renderer of the preprocessing is
   touched.
2. **python-docx and openpyxl.** md2pdf would build both files itself from
   the AST. It would redo lists, notes and highlighting that pandoc already
   does, python-docx cannot write equations, and the two dependencies would
   have to be bundled in the Windows, deb and rpm packages. Rejected.
3. **Converting md2pdf's HTML with LibreOffice.** This needs LibreOffice,
   hundreds of MB that the Windows bundle does not carry. Its DOCX uses
   direct formatting rather than Word styles, so the template does not
   apply. Rejected.

### How to fill the template's front matter

- **A. Tags in a prepared copy of the template (chosen).** The maintainer
  prepares a copy once, with `{{tags}}` in it. md2pdf replaces them with the
  document's metadata and keeps everything else as it is. md2pdf holds
  nothing organisation-specific, and the template can change without a code
  change.
- **B. md2pdf recognises the organisation's tables by their headers.**
  Nothing has to be prepared, but this puts organisation-specific code in a
  public tool, and it breaks with the next version of the template.
  Rejected.

### Who computes page numbers

| Option | Verdict |
|:--|:--|
| Word in the DMS, through fields | **Chosen**: confirmed by the spike |
| A table of contents without page numbers | Fallback, if the DMS ever stops refreshing fields |
| Numbers estimated with WeasyPrint, using the template's page geometry | Rejected: Word and WeasyPrint break pages differently, and a wrong table of contents in a published specification is worse than none |

### What the XLSX phase delivers first

- **The compliance matrix from the requirement tables (chosen).** It
  replaces the macro, and the specification and its matrix come from one
  source.
- **Markdown tables as sheets.** Later, if ever. It cannot express what the
  sample workbook relies on.

## Design

### Command line

- **`--gen-format {pdf,docx,xlsx}`**, default `pdf`.
  - Without it, an `-o` that ends in `.docx` or `.xlsx` selects that format.
  - If `--gen-format` and the extension of `-o` disagree, md2pdf exits with
    an error.
  - `resolve_output` derives the output name with the format's extension.
- **`--template FILE`**: a DOCX or XLSX template with tags.
  - Without it, a DOCX uses pandoc's default reference document. md2pdf then
    writes the table of contents as a field at the top, following
    `--toc-depth`.
  - Without it, an XLSX is a plain workbook, described under
    [XLSX](#xlsx-phase-2-the-compliance-matrix).
  - (The option's name is my call.)
- **Each option names the formats it applies to.** Given with another
  format, it prints `Warning: --toc-leaders has no effect with --gen-format
  docx, ignored.` and the conversion goes on. The PDF-only options are
  `--pdf-engine`, `--no-page-numbers`, `--toc-leaders`, `--toc-page`,
  `--css`, `--bookmarks-depth` and `--check-bookmarks`. The builder checks
  the full list against `build_parser()`.

### Preprocessing: render once, emit per format

- **Each renderer returns what it drew**, as data:
  - DOT, Mermaid, PlantUML and tree graphs: a picture's bytes, its type, its
    display size and its alternative text;
  - fitted trees, ASCII art and wide text: preformatted text with a font
    size.
- **The PDF emitter writes exactly today's HTML**, so the existing tests
  hold the PDF unchanged.
- **The DOCX emitter writes a Markdown image**, `![alt](data:…){width=…}`,
  with the same width as in the PDF.
- **Preformatted blocks in the DOCX** can be pictures or code blocks in a
  monospace style. The constraint is that no block vanishes and no drawing
  is folded mid-line. The choice is left to the builder.
- **Formulas in the DOCX skip the MathJax pass**, so pandoc writes OMML
  equations.
- **Code highlighting in the DOCX** uses pandoc's own styles for DOCX.
- **`page=landscape` in the DOCX** can become a section break with landscape
  orientation, or a warning and a portrait page. The choice is left to the
  builder.

### DOCX assembly

pandoc writes a DOCX with `--reference-doc` set to the template, so that its
styles and numbering are the template's. md2pdf then builds the final
package around it.

**From the template, unchanged except for its tags:**

- every paragraph and table before `{{content}}`: cover, signatories,
  version history, references, and the table of contents, list of figures
  and list of tables;
- the section properties: the final `w:sectPr`, and those inside the front
  matter;
- the headers and footers, with their relationships;
- the custom document properties. Whether to keep them is an open question.

**From pandoc:**

- the body, which replaces the `{{content}}` paragraph;
- styles and numbering. pandoc's are a superset of the template's: it adds
  its own body, compact and highlighting styles;
- footnotes, images and hyperlinks, with their relationships.

**Fixes md2pdf makes to the package:**

- every relationship id is renumbered so that none appears twice, whatever
  pandoc's version;
- pictures that no relationship uses are removed, along with their content
  types;
- `w:updateFields` is set, at its place in the schema order;
- captions are numbered with `SEQ` fields, their numbers already written,
  in the template's caption style. The field's identifier is read from the
  template's list-of-figures and list-of-tables fields (`TOC \c "…"`), so
  the published lists are never empty because of a name mismatch.
  `Figure` and `Table` are the defaults when the template has no such
  field. (My call.)
- headings keep the built-in heading styles, so the template's numbering
  and its table-of-contents field apply. Annexes are ordinary numbered
  `Heading 1` in the sample specification, so they need nothing special;
- raw HTML in the Markdown, which the PDF uses and the DOCX writer drops,
  is reported: one warning per kind of element left out, with its count.
  `<br>` becomes a line break. (My call.)

**Styles.** pandoc names the styles it uses: `Body Text`, `First
Paragraph`, `Compact`, the `Table` table style, `Source Code`, `Image
Caption` and `Table Caption`. When the template defines a style of that
name, pandoc uses it; otherwise it adds its own. The proposal is that the
copy of the template defines these names, based on the organisation's
styles, and md2pdf maps nothing. This is open question 7.

**Without a template**, the DOCX is pandoc's output with the same fixes,
plus the table-of-contents field and the history section at the end, as in
the PDF.

### Tags

The same rules apply in DOCX and XLSX templates.

| Tag | Replaced by |
|:--|:--|
| `{{content}}` | **Required in a DOCX template.** Alone in a paragraph, it is where the Markdown goes. What follows it in the template is dropped |
| `{{name}}` | The metadata value `name` from the YAML frontmatter, as plain text |
| `{{a.b}}` | A nested value: `a:` then `b:` |
| `{{list.field}}` in a table row | The row is repeated once per item of the list `list`, in order. Every tag in the row is filled from that item |
| `{{history.number}}`, `{{history.date}}`, `{{history.version}}`, `{{history.changes}}`, `{{history.authors}}`, `{{history.refs}}`, `{{history.sections}}` | Reserved: the history, filled by `--history` |
| `{{requirements.…}}` | Reserved: the requirements (phase 2) |

- **Tag names are free.** The template and the YAML only have to agree.
  md2pdf knows nothing of the organisation's fields.
- **Where tags work:** body text, table cells, headers, footers and text
  boxes.
- **A tag Word split across runs** (spell-check marks, revision ids) is
  joined back together. A tag whose formatting changes partway through is
  an error that names the tag. The replacement text takes the formatting of
  the tag's first run.
- **Missing values are errors.** A tag with no value, or a DOCX template
  without `{{content}}`, stops the conversion with an error listing every
  missing name. A published document showing `{{version}}` is an anti-goal.
  (My call.)
- **Metadata comes from pandoc's JSON AST**, so there is no YAML parser.
  `MetaInlines` and `MetaString` are turned into plain text, `MetaList`
  feeds repeated rows, and `MetaMap` feeds dotted names.

### History in a template

- **Where it goes.** When the template has a `{{history.*}}` row, the
  history goes there and is not appended at the end. Without such a row,
  the section is appended as in the PDF.
- **One row per version**, as `--history-tags` groups them, oldest first,
  like the template:

  | Tag | Content |
  |:--|:--|
  | `history.number` | a running number, 1 for the oldest version |
  | `history.date` | the date of the tag |
  | `history.version` | the version name |
  | `history.changes` | the wordings of its amendments, one per line |
  | `history.authors` | their authors |
  | `history.refs` | the request references of its amendments |
  | `history.sections` | the sections they touched |

- **Amendments no tag contains yet** go on a row named by
  `--history-unreleased LABEL`, a new option. Its default is `Unreleased`,
  as in the PDF. A build sets it to the version being published. Its date
  is the day of the conversion. (My call.)
- **The date format** is `DD/MM/YYYY` by default. Whether it should be
  configurable is left to the builder.

### XLSX (phase 2): the compliance matrix

**Requirement tables are marked in the Markdown** with a pandoc div. The
div changes nothing in the PDF or the DOCX.

```markdown
::: requirements
| ID | Requirement | Flexibility |
|:--|:--|:--|
| REQ-001 | The sender shall … | None |
:::
```

**Each row of such a table is a requirement.** It is read from the JSON AST:

- its cells are named by the table's header cells, lower-cased, so that
  `{{requirements.id}}`, `{{requirements.requirement}}` and
  `{{requirements.flexibility}}` are available;
- `{{requirements.section}}` adds the number and title of the heading above
  the table. The number is counted the way the template's heading numbering
  counts.

**With a template:**

- the matrix sheet's tagged row is repeated once per requirement;
- the cover sheet's tags and `{{history.*}}` row are filled;
- the ranges of data validations (for example the supplier's status
  drop-down), conditional formatting, autofilter and print area that cover
  the tagged row are extended to the new rows;
- what lies below the tagged row moves down, merged cells and formula
  references included. The builder may limit this, for instance by
  requiring that the tagged row be the last used row of its sheet, as long
  as the limit is enforced with a clear error.

**Without a template**, the workbook has one sheet:

- one column per header cell, plus `section`;
- a bold header row, frozen, with an autofilter;
- column widths and text wrapping set;
- values, never formulas.

**Writing.** The workbook is written with `zipfile` and inline strings.
Reading a template means parsing its sheets' XML; shared strings may be
appended to.

### What the two phases share

- choosing the format and the output name;
- the table of options that apply to each format;
- reading the metadata from the AST;
- the tag engine: finding tags, joining split runs, plain values, repeated
  rows and reserved lists;
- history rows;
- the package helpers: relationships, content types, removing unused parts;
- the test helpers that read DOCX and XLSX back.

### Tests

The tests use a neutral DOCX and a neutral XLSX template, generated by the
test code. Nothing comes from the organisation.

**DOCX:**

- every diagram, tree and drawing of a document becomes a `w:drawing`;
- formulas become `m:oMath`;
- no tag remains;
- the front matter is byte-identical to the template's apart from its tags;
- no relationship id is duplicated, and no picture is unused;
- `w:updateFields` is set;
- captions carry `SEQ` fields;
- history rows have the template's columns, one per version.

**XLSX:**

- one row per requirement;
- validation ranges are extended;
- the cover is filled;
- values are typed (numbers stay numbers).

**PDF:** the existing tests pass unchanged.

**Schema:** a test checks the main parts against the OOXML schemas, if the
schemas can be vendored or downloaded at test time. The builder decides
whether that is worth it.

## Phases

1. **DOCX.** It covers the per-format emitters, DOCX assembly, the tag
   engine and history in a template. This is a project-sized change.
2. **XLSX compliance matrix.** It reuses the tag engine and history, and
   adds requirement extraction and the workbook writer and filler.

## Open questions

Waiting on the maintainer:

1. **The tagged copy of the DOCX template**, which the maintainer is
   preparing. md2pdf has to check that every tag reads back from the XML,
   then run an end-to-end test through the DMS. That test includes the
   signature workflow, to confirm the overlay lands where it should on the
   copied cover.
2. **A compliance matrix produced by the old macro**, blank or filled in by
   a supplier. It gives the columns, what the supplier fills in and with
   which values, and the cover sheet. From it comes the phase 2 template and
   the matrix's columns.
3. **The template's custom document properties**, sensitivity label
   included. Should the generated DOCX keep them, drop them, or take some
   from the metadata?
4. **Should `--gen-format xlsx` on a document with no requirement table be
   an error**, or produce an empty matrix? (Proposed: an error.)

Raised by the review of this design, most important first:

5. **How are headings written in the specifications?** Is the first `#`
   the document's title, as md2pdf allows today? Are section numbers typed
   in the heading text? The template numbers every `Heading N` through its
   styles, with no way out. A title heading would become "1 Title" and push
   every section down a level, so md2pdf would drop it when the cover
   carries `{{title}}`. Typed numbers would appear twice. The answer also
   fixes the numbers in `{{requirements.section}}`.
6. **Captions for diagrams.** Fenced diagrams have no caption today, so a
   specification whose figures are diagrams would publish an empty list of
   figures. Proposed: a block option `caption="…"` on DOT, Mermaid,
   PlantUML and tree blocks. It would show in the PDF too, which changes
   nothing for a document that does not use it.
7. **Styles of the body, tables and code** (see Styles above). Does the
   maintainer define pandoc's style names in the copy of the template, or
   should md2pdf map them to the organisation's styles through
   configuration? This affects the template being prepared now.
8. **Where the XLSX goes.** Does it go through the DMS and get converted to
   PDF and signed like the DOCX? Is it sent as a workbook for suppliers to
   fill in? Or both? The first makes page setup and print areas the
   acceptance criteria. The second makes them protected sheets, editable
   supplier columns and drop-down lists.
9. **Separate columns for edition, revision, issue and reason.** The
   workbook's revision table has `No`, `Rev`, `Issue` and `Reason`, but
   md2pdf has one `history.version` and one `history.changes`. This waits on
   the matrix example (question 2). `history.number` already covers `No`.

## Left to the builder

- whether preformatted blocks become pictures or code blocks in the DOCX;
- landscape blocks in the DOCX;
- writing the table-of-contents entries in advance;
- the date format option;
- schema validation in the tests;
- how far rows shift in an XLSX template;
- names of internal functions and modules. `cli.py` is already 6,000 lines,
  so a `docx.py` and an `xlsx.py` next to it are a sensible cut.
