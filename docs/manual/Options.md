# Options

Every option, its default and what it changes. Options are grouped the way
the README groups them; the names are the ones `--help` prints.

## Output and page setup

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--dpi N` | `150` | Resolution of the rendered diagrams |
| `--pdf-engine ENGINE` | `weasyprint` (pinned) | pandoc's PDF engine, or a path to another weasyprint |
| `--no-page-numbers` | off | Drop the "page N / total" footer and the running head |
| `--toc-depth N` | `3` | Depth of the table of contents; `0` leaves it out |
| `--no-toc` | off | No table of contents, same as `--toc-depth 0` |
| `--no-title` | off | Do not print the title block; the properties keep the title |

`--no-title` is the one to reach for when the document starts with its own
cover. The title does not disappear: it stays in `/Title` in the PDF
properties, taken from the YAML frontmatter's `title:`, then from the first
`# ` heading, then from the file name.

## Report layout

These four are off by default, so a document that does not ask for them
converts exactly as it did before they existed. [[Report-documents]] shows
them at work.

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--number-sections` | off | Number the headings, `1`, `1.1`, … |
| `--toc-leaders` | off | Dotted leaders and a right-aligned page number per entry |
| `--toc-page` | off | Give the table of contents pages of its own |
| `--css FILE` | | Stylesheet applied after the built-in one; repeatable |

`--css` is resolved from the directory you run md2pdf in, **not** from the
document's directory, because pandoc runs in the latter. A missing file
prints `Warning: stylesheet not found: …, ignored.` and the conversion
continues.

## Links

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--link-base [REPO=]URL` | | Rewrite relative links to files of REPO as URLs under URL; repeatable |

A repository that publishes its PDFs with the tree of its sources can have the
links between its documents point at the published files:

```sh
md2pdf --link-base https://docs.example.org/proj docs/guide.md
```

turns `[the spec](../design/spec.md#bus)` into a link to
`https://docs.example.org/proj/design/spec.pdf#nameddest=bus`, and
`[the bus](../design/bus.png)` into one to
`https://docs.example.org/proj/design/bus.png`. Without `REPO=`, the
repository is the git repository of the document.

In a git repository, only what git tracks (what is in the index) is taken as
published: `spec.md` links to `spec.pdf` when the PDF is tracked, to
`URL/…/spec.md#bus` when only the Markdown file is, and keeps its link when
neither is; any other file is rewritten only when tracked. A `REPO` outside git
is taken as it is on disk: every existing file counts, and a `.md` always
becomes its `.pdf`.

Only a link to a file that exists in the repository is rewritten; a URL, an absolute path, an anchor of
the same document, a missing file or a file of another repository stays as
written. The link's title is the original file name (WeasyPrint does not show
it as a tooltip yet). `#nameddest=` is the form Acrobat, Firefox and Chrome
read to open a PDF on a heading; md2pdf gives every heading a named
destination, under pandoc's id for it.

## Bookmarks

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--bookmarks-depth N` | `6` | Deepest heading level bookmarked in the PDF outline; `0` writes none |
| `--check-bookmarks` | off | Fail if the outline of the PDF is not the headings of the document |

The outline has one entry per heading, whatever `--toc-depth` is, the title
once, and an entry for the table of contents. [[Bookmarks-and-history]] says
what the check compares.

## History

Off by default. [[Bookmarks-and-history]] describes what an amendment is and
where each cell comes from.

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--history` | off | Append the amendments of the document, read from git |
| `--history-path PATH` | the input file | A file or directory that makes the document; repeatable |
| `--history-unit UNIT` | `merge` | `merge`: what reached the main line in one step; `commit`: every commit |
| `--history-tags PATTERN` | | Group the amendments by the tags matching this git pattern |
| `--history-trailer KEY` | `Doc-Change` | Commit trailer that words an amendment for a document |
| `--history-id ID` | path of the first source | The document id that trailers name |
| `--history-ignore-line REGEX` | | A changed line that does not make an amendment; repeatable |
| `--history-title TEXT` | `History` | Heading of the section |
| `--history-extra FILE.json` | | Lines computed by another tool, printed under a version |
| `--history-json FILE` | | Write the history as JSON (`-`: standard output) and stop |

`--history-path` and `--history-extra` are resolved from the directory you
run md2pdf in. A shallow clone is refused: its history is truncated.

## Diagrams and trees

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--no-dot` | off | Keep `dot` blocks as code and trees as text |
| `--dot-engine NAME` | `dot` | `dot`, `neato`, `fdp`, `sfdp`, `circo`, `twopi`, `osage` |
| `--dot-attr KEY=VALUE` | | Graph attribute forced on every diagram; repeatable |
| `--dot-rankdir DIR` | | `TB`, `LR`, `BT` or `RL`; shorthand for `--dot-attr rankdir=DIR` |
| `--dot-auto-layout` | off | Re-lay out diagrams too large for the page |
| `--tree MODE` | `auto` | `auto`, `graph`, `text`, `svg` or `none` |
| `--ascii-art MODE` | `text` | `text`, `svg` or `none`, for box art |

`tree=` and the other block options override these per block. [[Diagrams]]
has the details.

## Mermaid

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--no-mermaid` | off | Keep Mermaid blocks as code |
| `--mermaid-theme NAME` | | `default`, `forest`, `dark` or `neutral` |

`theme=` on a block's opening line wins over `--mermaid-theme`, and a
`%%{init: {...}}%%` directive in the diagram wins over both.

## PlantUML

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--no-plantuml` | off | Keep PlantUML blocks as code |
| `--plantuml-theme NAME` | | PlantUML theme for every diagram, e.g. `cerulean` |
| `--plantuml-jar FILE` | | Render with this jar instead of the pinned one |
| `--plantuml-server URL` | | Render through this server instead of the local jar |

`--plantuml-server` sends the diagrams to that server. Whether that is
acceptable depends on what the diagrams contain; the local jar is the
default for a reason.

## Code and formulas

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--highlight-style NAME` | `pygments` | `pygments`, `tango`, `espresso`, `zenburn`, `kate`, `monochrome`, `breezedark`, `haddock` |
| `--no-highlight` | off | No colours and no language guessing |
| `--syntax-definition FILE` | | KDE syntax definition for a language pandoc does not know; repeatable |
| `--no-syntax-dir` | | Do not load the syntax directory |
| `--math ENGINE` | `mathjax` | `mathjax`, `latex` (falls back to `mathjax`) or `none` |

The dark highlight styles — `espresso`, `zenburn`, `breezedark` — also darken
the background of the highlighted blocks. [[Code-and-math]] covers the
language guessing and the syntax directory.

## Cache

| Option | Default | Effect |
|:---------------------|:----------------|:---------------------------------------------------------|
| `--cache` | on | Use the render cache |
| `--no-cache` | | Draw everything again, write nothing |
| `--cache-dir DIR` | platform default | Where the cache lives |
| `--cache-max-age AGE` | `8h` | `900`, `90s`, `45m`, `8h`, `7d`; `0` keeps entries for ever |

The environment variables of the same names win over these options: a value
set by an installer or a shell profile is not overridden by an option that was
not given. [[Cache-and-engine]] explains why that rule exists.

## Other

| Option | Effect |
|:--------------------------|:---------------------------------------------------------------|
| `--gen-completion STYLE` | Print a completion script for `sh`, `csh` or `zsh` and exit |
| `-v`, `--verbose` | List on stderr what was tried for each block, and each step |
| `-h`, `--help` | Print the usage |
| `--version` | Print the version and exit |

`--gen-completion` is generated from the running parser, so it always matches
the md2pdf that produced it. Regenerate the script after an upgrade.
