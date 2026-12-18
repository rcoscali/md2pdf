# Bookmarks and history

Two things a reader of a long PDF asks for, and that md2pdf takes from the
document rather than from what its author remembers to maintain: a bookmark
panel that follows the headings, and a list of what changed in the document,
read from git.

## Bookmarks

The outline of the PDF, the panel a reader opens to move around, has one
entry per heading, at the heading's level, with the heading's text.

```
Table of contents
Guide
  1. Install
  2. Use
    2.1 Options
```

- The title is there **once**. The title block and the document's own first
  heading print the same text; only the heading is bookmarked, and the
  sections nest under it. A title that comes from the YAML frontmatter, with
  no heading saying the same, keeps the bookmark of its title block.
- The table of contents has an entry of its own, at the top.
- With `--number-sections` the entries carry the numbers, as the headings do.
- Every level is bookmarked, whatever `--toc-depth` is: a panel collapses, a
  printed table does not.

| Option | Default | Effect |
|:-------|:--------|:-------|
| `--bookmarks-depth N` | `6` | Deepest heading level that gets a bookmark; `0` writes no outline |
| `--check-bookmarks` | off | Fail if the outline of the PDF is not the headings of the document |

### Checking the outline

A project stylesheet can remove a bookmark (`bookmark-level: none`) or rename
one (`bookmark-label`), and nothing shows it until a reader opens the panel.
`--check-bookmarks` reads the outline back from the PDF it has just written
and compares it with the headings pandoc gave the PDF engine: order, level
and text, down to `--bookmarks-depth`.

```sh
md2pdf --check-bookmarks spec.md
```

On a mismatch md2pdf prints a diff and exits with a failure:

```
Error: the bookmarks of 'spec.pdf' do not match the headings of 'spec.md':
--- headings of the document
+++ bookmarks of the PDF
@@ -1,3 +1,2 @@
 1 Guide
-  2 1. Install
   2 2. Use
```

The PDF is written all the same, so it can be opened to see what is wrong.
The check costs one more pandoc run, without the PDF engine.

## History

`--history` appends a section that lists the amendments of the document: what
changed its source, when, in which sections and by whom.

```sh
md2pdf --history --history-tags 'v*' guide.md
```

| Date | Change | Ref. | Sections | Author |
|:-----|:-------|:-----|:---------|:-------|
| 2026-03-02 | Section 2 documents the `--fast` option | !12 | 2. Use; 3. Remove | Ada Author, Bob Builder |
| 2026-02-11 | Installer needs root | !9 | 1. Install | Ada Author |

Nothing is typed: every cell comes from the repository, at the time of the
conversion. The Markdown file is **not** modified, and must not carry the
section itself: a committed history would change with every commit, the one
that commits it included.

The last chapter of this manual, in its PDF, is made this way.
[[Publishing]] gives the command.

### What an amendment is

By default an amendment is whatever reached the main line in one step:

- a **merge commit** with the commits it brought, which is a merge request or
  a pull request. Its number and title are read from the message the forge
  wrote (`See merge request group/project!12` for GitLab,
  `Merge pull request #12 from …` for GitHub, and the `(#12)` suffix of a
  squashed pull request);
- a **commit made on the main line** itself, shown with its abbreviated hash
  and its subject.

The main line is the first-parent chain of the commit that is checked out.
`--history-unit commit` lists every commit that touched the document
instead, whether it came through a merge or not.

An amendment counts only if it changes a line of the document that is neither
blank nor white space. Add `--history-ignore-line REGEX` for the lines a tool
rewrites, such as a version stamp:

```sh
md2pdf --history --history-ignore-line '^\*\*Version ' guide.md
```

An amendment that changes nothing else is left out. A rename alone is not an
amendment either.

### What it says

The **Change** cell is the title of the merge request, or the subject of the
commit. When that title is about something else than this document, say it in
a commit of the request, with a trailer that names the document:

```
Add the fast mode

Doc-Change: docs/guide.md: Section 2 documents the --fast option
```

The id is the path of the document from the root of the repository; choose
another one with `--history-id`, and another key with `--history-trailer`. A
trailer that names another document is ignored, so one commit can word its
change for several documents.

The line is read wherever it stands in the message, as long as it starts
with the key. git itself takes the last paragraph alone for the trailers, and
a forge that squashes a request appends `Co-authored-by:` lines after a blank
line: a wording that depended on its place would be lost there, silently.

The **Sections** cell lists the headings above the changed lines, as they
were at that amendment. The amendment that creates the document says
`new document`, a file added to a document made of several is named by its
top-level headings alone (its title, as a rule), and a list longer than six
headings is shortened. A file removed from such a document is an amendment
too.

Every cell is printed as written: `--fast` stays two hyphens, `<id>` stays
text, and a `|` does not end the cell.

The **Author** cell lists the authors of the commits that changed the
document, through `.mailmap` when the repository has one.

### Versions

`--history-tags PATTERN` groups the amendments by the release that first
contained them: the tags matching the pattern, sorted as versions. Each
version gets a heading with the date of its tag (the day an annotated tag
was made, the date of the commit for a lightweight one), and the amendments that no
tag contains yet come first, under `Unreleased`. A version in which the
document did not change is not listed.

### More than one file

A document built from several sources names them:

```sh
md2pdf --history --history-path specs/ --history-path intro.md --history-id spec spec.md
```

Paths are relative to the directory md2pdf runs in. Without `--history-path`
the document is the input file, followed through its renames.

### For another tool

`--history-json FILE` writes the same data as JSON (`-` for standard output)
and stops: no PDF, and no input file when `--history-path` is given. A tool
that lays out its own revision table reads it from there.

```sh
md2pdf --history-json - --history-tags 'v*' --history-path specs/ --history-id spec
```

`--history-extra FILE.json` goes the other way: lines computed by another
tool, printed under a version. The file is an object of version to list of
lines, `unreleased` naming the amendments not released yet:

```json
{ "1.2.0": ["3 requirements added, 1 modified"] }
```

### Options

| Option | Default | Effect |
|:-------|:--------|:-------|
| `--history` | off | Append the history section |
| `--history-path PATH` | the input file | A file or directory that makes the document; repeatable |
| `--history-unit UNIT` | `merge` | `merge`: what reached the main line in one step; `commit`: every commit |
| `--history-tags PATTERN` | | Group by the tags matching this git pattern |
| `--history-trailer KEY` | `Doc-Change` | Trailer that words an amendment for a document |
| `--history-id ID` | path of the first source | The document id that trailers name |
| `--history-ignore-line REGEX` | | A changed line that does not make an amendment; repeatable |
| `--history-title TEXT` | `History` | Heading of the section |
| `--history-extra FILE.json` | | Lines to print under a version |
| `--history-json FILE` | | Write the data and stop |

### What it needs, and what it refuses

- `git`, and a document inside a repository. Outside one, `--history` warns
  and converts without the section; `--history-json` fails.
- The **whole** history. A shallow clone is refused, because a truncated
  history would be printed as if it were complete. In CI, fetch with full
  depth (`GIT_DEPTH: 0` on GitLab, `fetch-depth: 0` on GitHub).
- Only what is committed. A change still in the working tree is not an
  amendment yet.
