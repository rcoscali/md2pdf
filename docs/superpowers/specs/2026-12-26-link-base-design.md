# Rewriting links to files of a local repository — design

## Intent

A document often links to other files of its repository: `[spec](../design/spec.md)`,
`[schéma](img/bus.png)`. In the PDF those relative links are broken: they point
at paths that mean nothing once the PDF is read elsewhere. The repositories
concerned publish their PDFs with the same tree as their sources, so such a
link can be turned into the URL of the published file: the PDF for a Markdown
file, the file itself for anything else.

This first version is meant to study the need. A rule engine in the spirit of
Apache's `mod_rewrite`, for PDFs published under another tree, is a later
feature; this one is shaped so that it slots in at the step that builds the URL.

## Goals

- `--link-base [REPO=]URL`, repeatable: links to an existing file inside `REPO`
  are rewritten to `URL/<path relative to REPO>`.
- Without `REPO=`, the repository is the git root of the input document
  (`git rev-parse --show-toplevel`, as `--history` does).
- A target ending in `.md` (or `.markdown`) becomes `.pdf`; any other extension
  is kept. A fragment is kept; on a `.md` turned `.pdf` it is written as a PDF
  open parameter: `spec.md#bus` → `URL/design/spec.pdf#nameddest=bus`
  (Adobe's form, read by Acrobat, pdf.js and Chrome; WeasyPrint makes a named
  destination of every id, so the published PDF has one per heading). Caveat:
  pandoc's heading ids and GitHub's slugs differ in a few cases (a heading
  starting with a digit); the fragment is passed on as written.
- The rewritten link gets `title="<original file name>"` (e.g. `spec.md`).

- In a git repository (`REPO` inside a git work tree), only tracked files
  count — what `git ls-files` lists, staged files included:
  - `spec.md` with `spec.pdf` tracked → `URL/…/spec.pdf#nameddest=frag`;
  - `spec.md` tracked, `spec.pdf` not → `URL/…/spec.md#frag` (title `spec.md`);
  - neither tracked → the link is left as written;
  - any other file → rewritten only if tracked; a directory, if it holds a
    tracked file.
  A `REPO` outside git keeps the plain rule: present on disk, `.md` → `.pdf`.
  (Added after the first version: the user's repositories commit their PDFs.)

## Non-goals

- Rewrite rules (patterns, captures, per-file targets): a later feature.
- A tooltip that viewers show: WeasyPrint 67.0 does not carry `title` into the
  PDF annotation (`pdf/anchors.py`), and post-processing the PDF is not done.
  The `title` is put in the HTML only, ready for an engine that uses it.
- Images (`![](...)`): they are embedded, not linked; untouched.

## Anti-goals

- Touching a link whose target does not exist, or lies outside every declared
  repository: it stays exactly as written.
- Touching anything in code blocks or code spans.
- Touching links that already have a scheme (`https:`, `mailto:`…), absolute
  paths, or same-document anchors (`#section`).

## Approaches

- **A. A `Link` function in the pandoc Lua filter (chosen).** Works on pandoc's
  AST, so code blocks are never seen, and reference links and inline HTML links
  that pandoc parses are covered alike. Python passes the rules and the
  document's directory to the filter.
- B. Rewriting the Markdown in Python before pandoc: link detection by regex,
  which would hit examples in code blocks and miss reference links. Rejected.
- C. Editing the HTML before the PDF engine: pandoc drives WeasyPrint directly,
  so the pipeline would have to be split in two. Rejected.

## Design

- **CLI.** `--link-base [REPO=]URL`, `action="append"`. Parsing: a value with
  `=` whose left side is not a URL scheme is `REPO=URL`. `REPO` is made
  absolute against the caller's cwd and must be an existing directory; `URL`
  must have a scheme (`http`, `https`, `file`…) — otherwise an argparse error.
  A trailing `/` on `URL` is optional.
- **Implicit repository.** Resolved per input (several inputs may live in
  several repositories). An input outside any git repository with an implicit
  rule: warning, that rule is skipped for this input, the conversion goes on.
- **Filter.** The rules are given to the Lua filter as JSON in a metadata field
  (or substituted into the filter text as the table filter does with
  `%(width)s`): a list of `{root, url}`, plus the document's directory. For
  each `Link`:
  1. skip if the target has a scheme, starts with `/` or `#`, or is empty;
  2. split off the fragment and query; percent-decode the path;
  3. join with the document's directory, normalize (`..`, `.`);
  4. skip unless the path exists (file or directory);
  5. pick the rule whose `root` contains it, the longest root winning when
     repositories are nested; skip if none;
  6. build `url .. "/" .. relative path` with `/` separators, each segment
     percent-encoded, `.md`/`.markdown` → `.pdf` with the fragment as `#nameddest=…`,
     any other file with its fragment as written;
  7. set the target, and `title` to the original file name unless the link
     already has a title.
- **Windows.** Paths compared after normalizing separators and case-folding the
  drive letter; the relative part always uses `/`.
- **Docs.** `docs/manual/Options.md`, the man page, `--help`, CHANGELOG. Shell
  completion follows from argparse if it is generated, otherwise updated.
- **Tests.** `tests/test_links.py`: the filter run through pandoc to HTML on a
  temporary repository — `.md` → `.pdf`, other extension kept, fragment kept,
  missing file untouched, file outside the repository untouched, scheme and
  `#anchor` untouched, nested repositories, implicit repo from `git init`,
  title set; CLI parsing errors.

## Left to the builder

- Metadata vs. substitution for passing the rules to the filter.
- Exact wording of warnings and help text.
