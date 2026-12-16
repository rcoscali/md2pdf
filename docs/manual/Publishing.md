# How this manual is published

`docs/manual/` holds the manual once, and it is published twice:

| Where | What | How |
|:------|:-----|:----|
| The GitHub wiki | One page per file, `[[Page]]` links resolved by GitHub | `.github/workflows/docs.yml`, job `wiki` |
| A PDF | Every page concatenated in reading order | The same workflow, job `manual` |

The wiki is the browsable form and the PDF is the printable one, so a
correction is made once, in `docs/manual/`, and both follow. That is why the
pages are written to stand alone: each one opens on its subject, without
"as we saw in the previous chapter".

## Writing a page

A page is one Markdown file, named after its title, starting with a `# ` heading
that is the page's title and its chapter title in the PDF:

```markdown
# Cache and engine

Why WeasyPrint is pinned, and where the rendered images are kept.
```

Links between pages are `[[Page-name]]`, GitHub's wiki syntax. That is not
pandoc's, so the build rewrites them to ordinary links to the chapter; write
them as the file name, without `.md`:

```markdown
See [[Installation]] for the commands, or [[Usage|how to run it]].
```

A page added to `docs/manual/` is not part of the PDF until it is named in
`ORDER`, at the top of `docs/manual/build-manual.py`, which is also where the
reading order lives.

### Showing a block without triggering it

A page that shows how a block is written puts it inside a longer fence, and the
inner fence stays text:

````markdown
```dot
digraph G { A -> B; }
```
````

This works because md2pdf follows CommonMark here: a closing fence is at least
as long as the one that opened it, so the inner ``` never opens a block of its
own. An outer fence one backtick longer than the inner one is enough; it does
not have to be much longer.

### Diagrams have to render twice

A block the PDF renders is not necessarily a block the wiki renders. GitHub
renders `mermaid` and nothing else: a `dot`, `plantuml` or `text tree=`
block stays code on the wiki, however well it renders in the PDF. A diagram
on these pages is therefore written as `mermaid`, the one language both
renderers understand. `Home.md` is the only page with one, and it is the
reference for the styling: the `%%{init}%%` directive withholds the grey
label background mermaid draws by default, which looks like a rendering
artifact in print.

## Building the PDF locally

```sh
python3 docs/manual/build-manual.py                 # build the PDF
python3 docs/manual/build-manual.py --print-source  # show the Markdown
```

The pages are rendered with `docs/manual/manual.css`, which turns the YAML
title block into the cover and keeps the table of contents.
[[Report-documents]] explains the recipe; the stylesheet is its application.

The PDF is not committed: its cover carries the build date, so a rebuild would
always differ. It is produced locally by the command above, and attached to
every run of the `docs` workflow as the `md2pdf-manual` artifact.

Review the result before pushing: `pdftoppm -png` renders every page, and a
table's last column is what usually goes wrong. `pdftotext -bbox` gives the
right edge of every word, to compare with the page width.

## What the workflow does not do

- **It does not delete a page.** A file removed from `docs/manual/` stays in the
  wiki: a missing page there is indistinguishable from one written directly in
  the wiki, and deleting a contributor's page on every sync is worse than
  leaving a stale one.
- **It does not publish the PDF.** It is uploaded as a build artifact of the
  run. Attaching it to a release would make it unavailable between releases,
  and the wiki is the version that stays current.
