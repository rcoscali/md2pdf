# md2pdf

[![ci](https://github.com/rcoscali/md2pdf/actions/workflows/ci.yml/badge.svg)](https://github.com/rcoscali/md2pdf/actions/workflows/ci.yml)

`md2pdf` converts Markdown to PDF through [pandoc](https://pandoc.org/) and a
pinned [WeasyPrint](https://weasyprint.org/). It produces a linked table of
contents, working internal links and "page N / total" footers, and renders
DOT, Mermaid, PlantUML and ASCII-tree diagrams, highlighted code and math formulas. The
whole tool is a single Python file with no runtime dependency beyond the
standard library.

## Features

[Screenshots](https://packages.cohenscali.net/images/screenshots.html) of the
rendered output, including the auto-layout of ASCII art and the syntax
highlighting.

- Markdown to PDF through pandoc, with a linked table of contents
  (`--toc-depth`, `--no-toc`), a title block (`--no-title`), working internal links, a "page N / total"
  footer and a running head (`--no-page-numbers`).
- Tables stay inside the page: a path, URL or identifier too long for its
  column is cut after its separators.
- WeasyPrint pinned to 67.0 in a dedicated venv, built on first use
  (`MD2PDF_VENV` to relocate it); `--pdf-engine` selects another engine.
- ` ```dot ` blocks and ASCII trees rendered as images with graphviz
  (`--dpi`, `--no-dot`, layout options); diagrams taller than the page are
  scaled down instead of clipped.
- ASCII box art (a drawing made of `+`, `-` and `|`) redrawn in place with
  box-drawing characters, or as an SVG filling the page width
  (`--ascii-art text|svg|none`).
- Mermaid diagrams (` ```mermaid ` blocks) rendered with a pinned mermaid-cli
  (`--no-mermaid`, `--mermaid-theme`).
- PlantUML diagrams (` ```plantuml ` blocks) rendered as vector images with
  a pinned PlantUML jar (`--no-plantuml`, `--plantuml-theme`,
  `--plantuml-jar`), or with a PlantUML server (`--plantuml-server`).
- Syntax-highlighted code blocks, with the language of untagged blocks
  guessed (`--highlight-style`, `--no-highlight`).
- Math formulas (`$…$`, `$$…$$`) rendered as vector images with MathJax or
  LaTeX (`--math`).
- Several inputs into one output directory; missing directories are created.
- Lone `---` rules are no longer read by pandoc as YAML metadata.
- A warning for images wider than the page (with Pillow installed).
- Debian/RPM packages and signed apt/dnf repositories (see Install).

## Requirements

- Linux, macOS or Windows (see [Windows](#windows) below).
- Python ≥ 3.10.
- pandoc (required).
- graphviz `dot` (optional: without it, diagrams and trees stay as code blocks).
- Node.js ≥ 18.19 and npm (optional: without them, Mermaid blocks stay as
  code). mermaid-cli is installed once, on first use, with network access.
- A Java runtime, `java` (optional: without it, PlantUML blocks stay as
  code); on Debian/Ubuntu: `sudo apt install default-jre-headless`. The
  PlantUML jar is downloaded once, on first use, with network access.
  Class, component, state and other diagrams laid out as graphs also need
  graphviz `dot`; sequence diagrams do not.
- For `--math latex` (optional): `latex` and `dvisvgm`; on Debian/Ubuntu:
  `sudo apt install texlive-latex-base texlive-base dvisvgm`. Math
  rendered with MathJax (the default) needs Node.js ≥ 18.19 and npm, like
  Mermaid; MathJax is installed once, on first use, with network access.
- Network access once, the first time WeasyPrint is installed in its venv.
- WeasyPrint's system libraries; on Debian/Ubuntu:
  `sudo apt install libpango-1.0-0 libpangoft2-1.0-0`.
- Pillow (optional, extra `images`) to warn about oversized images.

### Windows

md2pdf runs on Windows with Python, pandoc and, for diagrams, graphviz on
the `PATH` (for instance `choco install pandoc graphviz`). WeasyPrint needs
the Pango libraries, which MSYS2 provides:

```powershell
C:\msys64\usr\bin\pacman.exe -S mingw-w64-x86_64-pango
$env:WEASYPRINT_DLL_DIRECTORIES = "C:\msys64\mingw64\bin"
```

What md2pdf installs on first use goes under `%LOCALAPPDATA%\md2pdf`.
Mermaid uses the installed Chrome or Edge. The DejaVu fonts of the
stylesheet are usually absent, so the PDF is set in Arial and a system
monospace font unless you install them. There is no Windows package: run
the single-file `md2pdf` asset with `python md2pdf`, or install the wheel.
The deb/rpm packages, `install.sh` and the shell completions are for
POSIX systems.

## Install

### From the apt repository (Debian, Ubuntu)

The signed repository at <https://packages.cohenscali.net/> tracks every
release, and also hosts [screenshots](https://packages.cohenscali.net/images/screenshots.html)
of the rendered output. Its key fingerprint is
`4A6E 4096 F9BE 0B04 0883 D408 F8BE DAAC 9AB6 67D2`; the public key is also
published on [keys.openpgp.org](https://keys.openpgp.org/vks/v1/by-fingerprint/4A6E4096F9BE0B040883D408F8BEDAAC9AB667D2).

1. Download the repository key and check its fingerprint:

   ```sh
   sudo install -d -m 0755 /etc/apt/keyrings
   sudo curl -fsSL https://packages.cohenscali.net/md2pdf.asc -o /etc/apt/keyrings/md2pdf.asc
   gpg --show-keys /etc/apt/keyrings/md2pdf.asc
   ```

2. Add the repository and install:

   ```sh
   echo "deb [signed-by=/etc/apt/keyrings/md2pdf.asc] https://packages.cohenscali.net/apt ./" \
     | sudo tee /etc/apt/sources.list.d/md2pdf.list
   sudo apt update
   sudo apt install md2pdf
   ```

3. Upgrade with the rest of the system (`sudo apt update && sudo apt upgrade`),
   or md2pdf alone:

   ```sh
   sudo apt update && sudo apt install --only-upgrade md2pdf
   ```

4. Uninstall:

   ```sh
   sudo apt remove md2pdf
   sudo rm /etc/apt/sources.list.d/md2pdf.list /etc/apt/keyrings/md2pdf.asc
   ```

### From the dnf/yum repository (Fedora, RHEL/Rocky/Alma 10)

On RHEL-compatible systems, enable EPEL first: pandoc comes from there.
EL9 is not supported, because its python3 is 3.9.

1. Add the repository:

   ```sh
   sudo curl -fsSL https://packages.cohenscali.net/rpm/md2pdf.repo -o /etc/yum.repos.d/md2pdf.repo
   ```

2. Install. On first use, dnf shows the repository key; accept it only if the
   fingerprint is `4A6E4096F9BE0B040883D408F8BEDAAC9AB667D2`:

   ```sh
   sudo dnf install md2pdf
   ```

3. Upgrade with the rest of the system (`sudo dnf upgrade`), or md2pdf alone:

   ```sh
   sudo dnf upgrade md2pdf
   ```

4. Uninstall, and remove the repository and its key:

   ```sh
   sudo dnf remove md2pdf
   sudo rm /etc/yum.repos.d/md2pdf.repo
   sudo rpm -e $(rpm -q gpg-pubkey --qf '%{nvr} %{summary}\n' | awk '/md2pdf repository/ {print $1}')
   ```

### Other methods

With [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```sh
uv tool install git+https://github.com/rcoscali/md2pdf@v1.0.1
# or
pipx install git+https://github.com/rcoscali/md2pdf@v1.0.1
```

As a Debian/Ubuntu or Fedora/RHEL 10 package, from the
[release page](https://github.com/rcoscali/md2pdf/releases):

```sh
# Debian, Ubuntu
curl -fsSLO https://github.com/rcoscali/md2pdf/releases/download/v1.0.1/md2pdf_1.0.1-1_all.deb
sudo apt install ./md2pdf_1.0.1-1_all.deb
# Fedora, RHEL/Rocky/Alma 10 (enable EPEL first for pandoc);
# EL9 is not supported: its python3 is 3.9
sudo dnf install https://github.com/rcoscali/md2pdf/releases/download/v1.0.1/md2pdf-1.0.1-1.noarch.rpm
```

As a single file in `~/.local/bin` (checksum verified):

```sh
curl -fsSL https://raw.githubusercontent.com/rcoscali/md2pdf/main/install.sh | bash
# options: --version vX.Y.Z  --prefix DIR
curl -fsSL https://raw.githubusercontent.com/rcoscali/md2pdf/main/install.sh | bash -s -- --version v1.0.1
```

By hand: download `md2pdf` and `SHA256SUMS` from the
[release page](https://github.com/rcoscali/md2pdf/releases), then:

```sh
sha256sum -c --ignore-missing SHA256SUMS        # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS    # macOS
install -m 0755 md2pdf ~/.local/bin/md2pdf
```

## Usage

```text
md2pdf [OPTIONS] input.md [output.pdf|output_dir]
md2pdf [OPTIONS] input1.md input2.md ... output_dir
```

```sh
md2pdf doc.md                 # writes doc.pdf beside doc.md
md2pdf doc.md out/            # writes out/doc.pdf (out/ created if missing)
md2pdf a.md b.md pdf/         # writes pdf/a.pdf and pdf/b.pdf
```

An output path is a directory when it exists as one, ends with `/`, or has no
extension. Any extension other than `.pdf` is refused. With several inputs,
the last argument must be a directory; two inputs with the same basename are
refused before anything is converted. A failed conversion does not stop the
others, and the exit status is 1 if any failed.

| Option | Default | Effect |
|---|---|---|
| `--dpi N` | 150 | Resolution of the rendered diagrams |
| `--no-dot` | off | Keep DOT blocks as code and trees as text |
| `--dot-engine NAME` | `dot` | Layout engine: `dot`, `neato`, `fdp`, `sfdp`, `circo`, `twopi`, `osage` |
| `--dot-attr KEY=VALUE` | | Graph attribute forced on every diagram (repeatable) |
| `--dot-rankdir DIR` | | `TB`, `LR`, `BT` or `RL`; shortcut for `--dot-attr rankdir=DIR` |
| `--dot-auto-layout` | off | Re-lay out diagrams too large for the page |
| `--tree MODE` | `auto` | ASCII trees: `auto`, `graph`, `text`, `svg` or `none` (see [Trees](#trees)) |
| `--no-mermaid` | off | Keep Mermaid blocks as code |
| `--mermaid-theme NAME` | | `default`, `forest`, `dark` or `neutral` for every Mermaid diagram |
| `--no-plantuml` | off | Keep PlantUML blocks as code |
| `--plantuml-theme NAME` | | PlantUML theme for every diagram, e.g. `cerulean` (see [PlantUML diagrams](#plantuml-diagrams)) |
| `--plantuml-jar FILE` | | Render with this `plantuml.jar` instead of the pinned one |
| `--plantuml-server URL` | | Render with this PlantUML server instead of the local jar; the diagrams are sent to it (see [PlantUML through a server](#plantuml-through-a-server)) |
| `--highlight-style NAME` | `pygments` | Code colours: `pygments`, `tango`, `espresso`, `zenburn`, `kate`, `monochrome`, `breezedark`, `haddock` |
| `--no-highlight` | off | No code colours and no language guessing |
| `--math ENGINE` | `mathjax` | Formula renderer: `mathjax`, `latex` (falls back to `mathjax`) or `none` (TeX source) |
| `--pdf-engine ENGINE` | `weasyprint` (pinned) | pandoc PDF engine, or a path to another weasyprint |
| `--no-page-numbers` | off | Drop the "page N / total" footer and the running head |
| `--toc-depth N` | 3 | Depth of the table of contents; 0 leaves it out |
| `--no-toc` | off | No table of contents (same as `--toc-depth 0`) |
| `--no-title` | off | Do not print the title block at the top of the document; the PDF properties keep the title |
| `-v`, `--verbose` | off | List on stderr what was tried for each block, and each step |
| `--version` | | Print the version and exit |

## Diagrams and trees

Fenced blocks tagged `dot` are rendered with graphviz:

    ```dot
    digraph G { A -> B; }
    ```

Untagged fenced blocks that contain an ASCII tree (a line with `├──` or `└──`;
`│` alone does not count) become a tree diagram:

    ```
    project/
    ├── src/
    │   ├── main.c
    │   └── utils.c
    └── Makefile
    ```

Each diagram is rendered to PNG and embedded in the document before pandoc
runs. Diagrams wider or taller than the page are scaled down to fit it.
Without graphviz, or with `--no-dot`, `dot` blocks stay as code and trees are
kept as text (see [Trees](#trees)).

### Trees

On a tree line, what follows the name after two spaces or a `#` is a comment:
it is drawn under the name in smaller type. Lines holding only `│` are spacing.

A large tree makes a diagram too wide for the page. `--tree` says what to do
with trees, and `tree=` does so for one block (see [Block options](#block-options)):

| Mode | Result |
|---|---|
| `auto` (default) | The diagram, unless its labels would be under 6 pt once shrunk to the page; then the text |
| `graph` | Always the diagram |
| `text` | The text, in a type small enough for the widest line to fit the page: no line is folded, so the tree has as many lines as in the source. Under 6 pt a note gives the size `page=landscape` would allow |
| `svg` | The text as one vector image filling the width; it cannot split across pages |
| `none` | The plain code block |

When `auto` keeps the text, a note ranks every rendering by the size its text
would have on the page, the one applied marked with `*`:

```console
Note: a directory tree of 51 entries is kept as text: as a diagram its labels would be 4.0 pt, under 6 pt. Its renderings, best first (size of the text on the page):
    tree=text page=landscape       9.0 pt   text
  * tree=text                      8.3 pt   text   (applied)
    tree=svg                       8.3 pt   one image, never split across pages
    tree=svg page=landscape        7.4 pt   one image, never split across pages
    tree=graph                     4.0 pt   diagram
    tree=graph page=landscape      3.5 pt   diagram
```

Sizes above 9 pt count as 9 pt, a folded text loses half a point, and at equal
size the diagram comes before the text, the text before the image, and the
portrait page before the landscape one. `auto` never turns the page itself.

### Block options

Words after the language tag choose how that one block is rendered. A block
without a tag needs one first (`text`):

    ```text tree=text
    project/
    ├── src/
    └── Makefile
    ```

The same words in a comment on the line before the block do the same, and
stay invisible where the Markdown is displayed as is. Only blank lines may
separate the comment from the block:

    <!-- md2pdf: tree=text page=landscape -->

    ```
    project/
    ├── src/
    └── Makefile
    ```

| Option | Applies to | Effect |
|---|---|---|
| `tree=auto\|graph\|text\|svg\|none` | ASCII trees | Rendering of the tree, see [Trees](#trees) |
| `art=text\|svg\|none` | ASCII box art | As `--ascii-art`, for this block; works even with `--ascii-art none` |
| `scale=fit\|none` | Trees as text or image, box art | `fit` (default) never folds a line. `none` keeps 9 pt type: long tree lines are folded and resume under their comment, a drawing is not enlarged to the width (as text, one wider than the page is cut, with a warning) |
| `page=landscape` | `dot` diagrams, trees, box art | The block gets landscape pages of its own; the document continues in portrait on a new page |

A block's option wins over the command line. An unknown value, or an option
on a block it does not apply to, prints a warning and is ignored. `page=`
relies on CSS named pages, which weasyprint supports.

### Text blocks with long lines

A drawing that is neither a tree nor made of `+`, `-` and `|` boxes — a
banner, a waveform, a memory map — is plain text, and a code block folds every
line longer than the page (84 columns), which breaks the drawing. An untagged
block, or one tagged `text`, `txt`, `plain`, `ascii` or `art`, that has longer
lines is therefore set in a type small enough for its widest line, so that it
has as many lines on the page as in the source.

This is done when the type stays at 6 pt or more, or when the block is a
drawing (a quarter of its characters or more are strokes: punctuation,
box-drawing characters, arrows). Long prose or log lines that would need a
smaller type are left to fold. An untagged block recognised as code, and any
block tagged with a language, is never touched. `scale=none` on the block
keeps it as it is, and `page=landscape` gives it more room.

Trees and box art kept as text follow the same rule: no line is folded or cut.
Under 6 pt a note says so and gives the size a landscape page would allow.

### Seeing what was tried

`--verbose` prints, on stderr, the settings in force, each block option taken
from a comment, the size of every diagram and the fraction it is shown at, the
layouts tried by the auto layout and the renderings of each tree (both ranked,
the one applied marked), the type size of each drawing, the language guessed
for untagged code, the formulas rendered, and the pandoc command with its
duration.

### Layout control

Words after `dot` on the opening line set the layout of that block:

    ```dot rankdir=TB nodesep=0.3 engine=neato auto=yes
    digraph G { ... }
    ```

`engine` picks the graphviz layout engine, `auto` (`yes`/`no`, also `true`/`false`, `1`/`0`) switches the
auto layout on or off, and any other `KEY=VALUE` is a graph attribute. Quote
values that contain spaces (`label="My graph"`). An invalid option prints a
warning and is ignored. The command-line options
`--dot-engine`, `--dot-attr`, `--dot-rankdir` and `--dot-auto-layout` apply
the same settings to every diagram, ASCII trees included. A block's options
win over the command line, which wins over attributes written in the graph.

The auto layout is off by default. When a diagram is too large for the page
and would be shrunk, md2pdf also renders it with the opposite direction
(`LR` ↔ `TB`, unless `rankdir` was set by an option), through graphviz
`unflatten`, and with both. These variants are tried with the `dot` engine
only; other engines keep their layout. It keeps the version shown largest on
the page, if it is at least 10% larger than the original.

### ASCII box art

Trees are *re-laid out*: graphviz decides where the nodes go, so the drawing
you wrote is not the drawing you get. A drawing that is already the shape you
want — a box, a pipeline, a stack of layers — must instead keep its exact
columns, so md2pdf does not hand it to graphviz. It redraws it in place with
box-drawing characters and shrinks the font until the widest line fits on one
line:

    +----------+     ┌──────────┐
    | ingest   |     │ ingest   │
    +----------+  →  └──────────┘

A block is treated as box art when it is untagged (or tagged `text`, `txt`,
`plain`, `ascii`, `art`) and has at least three lines and at least two border
rows, a border row being `+` and three or more `-` and `+`. A single border
row is a `+----+` comment banner or a table rule, and a tagged `c` or `python`
block is real code; both stay as they are. Only runs of two or more `-` become
`─`, so a lone `-` in a label survives, `-->` becomes `─▶`, and `v` under a
stem becomes `▼`. `--ascii-art none` gives the plain code back.

### ASCII art as an SVG

The text form has to shrink the type to keep every line on one line, so a wide
drawing ends up at 4 pt or less. `--ascii-art svg` instead emits a vector image
sized to the content width, which a viewer can zoom into without pixelation:

    md2pdf doc.md doc.pdf --ascii-art svg

The image is a data-URI SVG holding one `<text>` line per row, so the PDF keeps
selectable text and depends on the DejaVu Sans Mono the rest of the document
already uses. It is a single unbreakable image, so a drawing taller than the
content box is scaled down to fit one page rather than flowing across pages,
and it is only emitted for the weasyprint engine, which honours the size; other
engines fall back to the text form.

To make the artwork independent of any installed font, pass a TrueType font and
each glyph becomes a filled vector path:

    md2pdf doc.md doc.pdf --ascii-art svg \
        --ascii-art-font /usr/share/fonts/truetype/hack/Hack-Regular.ttf

The font must contain the box-drawing characters; a missing one is reported and
the text form for that block is used instead. Reading the font needs
`fontTools`, which ships in the pinned weasyprint venv, so this form needs the
default engine.

Not every font can draw the art: the glyphs of `┌ ─ │ └ ├ ┬ ▶ ▼` and the whole
printable ASCII range must exist, and all of them must share one advance width,
or the grid tears apart. `--list-ascii-art-fonts` reads every font file under
the usual folders (`/usr/share/fonts`, `/usr/local/share/fonts`,
`$XDG_DATA_HOME/fonts`, `~/.fonts`, `~/.local/share/fonts`, and the macOS ones)
and prints the families that qualify, with their advance width and path:

```console
$ md2pdf --list-ascii-art-fonts
Fonts --ascii-art-font can draw with: every box-drawing character,
printable ASCII, and a single advance width.

  0.500  Agave Nerd Font         /usr/share/fonts/truetype/nerd/Agave/...
  0.602  DejaVu Sans Mono        /usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf
  0.602  Hack                    /usr/share/fonts/truetype/hack/Hack-Regular.ttf
  ...
```

Read the advance column when comparing fonts: a drawing is as wide in columns as
its source, so the same block set in a 0.500 font and in a 0.615 one differs in
aspect, not only in style. The listing counts the files it rejected and why
(missing box glyphs, uneven advance), which is the usual answer to "why is my
favourite font not accepted". A family listed here can still lack a character a
particular drawing uses (an accented label, say); that block falls back to the
text form with a warning rather than failing. `--ascii-art text`, the default,
needs no font file at all, since it goes through the document's own font.

Nerd Font bundles are ordinary fonts as far as this goes, and are listed like
any other: install the bundle (`fonts-nerd-fonts` on some distributions, or a
release archive from [ryanoasis/nerd-fonts](https://github.com/ryanoasis/nerd-fonts))
and pick whichever path the listing prints. A bundle ships the same face under
several names — `… Nerd Font`, `… Nerd Font Mono`, `… Nerd Font Propo` — which
differ in how the icon glyphs are sized for a terminal, not in the ASCII
characters a drawing uses, so any of them draws the same art.

## Mermaid diagrams

Fenced blocks tagged `mermaid` are rendered to PNG:

    ```mermaid
    graph TD
      Start --> Done
    ```

The first document with a Mermaid block installs mermaid-cli 11.17.1 with
npm in `${XDG_DATA_HOME:-~/.local/share}/md2pdf/mermaid-cli-11.17.1/`
(about 480 MB, once). md2pdf uses the first of `google-chrome`,
`google-chrome-stable`, `chromium` and `chromium-browser` found on the
`PATH`; without one, puppeteer downloads its own Chromium (about 170 MB, in
`~/.cache/puppeteer`), which needs the usual Chrome system libraries.

`theme=` on the opening line sets a block's theme, and `--mermaid-theme`
sets it for every block; the block wins. Themes are `default`, `forest`,
`dark` and `neutral`. A `%%{init: {...}}%%` directive written in the diagram
wins over both, as in Mermaid itself.

Without npm, with `--no-mermaid`, or when a diagram cannot be rendered (no
network for the install, syntax error, timeout), the block stays as code and
md2pdf prints one warning with the reason. The conversion itself never fails
because of Mermaid.

## PlantUML diagrams

Fenced blocks tagged `plantuml` or `puml` are rendered as vector images:
the text of a diagram stays sharp at any zoom and can be searched and
copied in the PDF.

    ```plantuml
    Alice -> Bob: request
    Bob --> Alice: answer
    ```

`@startuml` and `@enduml` are added when the block holds the body alone. A
block that starts with its own `@start…` line (`@startmindmap`,
`@startgantt`, `@startjson`, …) is passed as it is.

The first document with a PlantUML block downloads PlantUML 1.2026.10 (the
MIT build, 18 MB, once) from the PlantUML releases on GitHub to
`${XDG_DATA_HOME:-~/.local/share}/md2pdf/plantuml-mit-1.2026.10.jar`. The
file is used only if its SHA-256 is the one written in md2pdf, at the
download and at every later run. `java` must be on the `PATH`. Behind a
proxy, set the usual `https_proxy` variable; with no network at all, pass a
jar you already have with `--plantuml-jar FILE` (it is used as it is, and
another version may draw the diagrams differently).

Words on the opening line, or in a `<!-- md2pdf: ... -->` comment before
the block, set its options (see [Block options](#block-options)):

| Option | Effect |
|:-------|:-------|
| `theme=NAME` | A PlantUML theme, e.g. `cerulean`, `sketchy-outline`, `plain`; `--plantuml-theme` sets it for every block and the block wins. A `!theme` line written in the diagram wins over both. |
| `page=landscape` | The diagram gets landscape pages of its own. |
| `scale=none` | The diagram keeps its size even when larger than the page (it is then cut, with a warning). The default, `fit`, shrinks a diagram larger than the page and never enlarges one. |

A diagram shrunk so much that its text falls under 6 pt gets a note
suggesting `page=landscape`.

Besides themes, a diagram is styled from its own source, which md2pdf hands
to PlantUML as it is: `skinparam` lines and `<style>` blocks work.

````markdown
```plantuml theme=cerulean
skinparam backgroundColor #EEEBDC
<style>
sequenceDiagram { participant { BackgroundColor #ffcc00 } }
</style>
Alice -> Bob : hello
```
````

PlantUML runs with its `SANDBOX` security profile: a diagram cannot read a
file or fetch a URL. `!include <C4/C4_Container>` and the rest of the
standard library, which is inside the jar, still work, but
`!include styles.iuml` does not: the block stays as code, with the warning
"cannot include styles.iuml". Styles shared between diagrams therefore have
to be a theme or be repeated in each block; there is no option for a common
`skinparam` file.
Colour gradients of a theme are drawn as one plain colour (WeasyPrint loses
some shapes painted with a shared gradient).

Each diagram starts a Java virtual machine, which takes a second or two; up
to four are rendered at once.

Without `java`, with `--no-plantuml`, or when a diagram cannot be rendered
(no network for the download, syntax error, timeout), the block stays as
code and md2pdf prints a warning with the reason; for a syntax error it
gives the line of the block. The conversion itself never fails because of
PlantUML.

### PlantUML through a server

`--plantuml-server URL` renders the diagrams with a PlantUML server instead
of the local jar. Neither Java nor the jar is needed, and a diagram takes a
fraction of a second:

```sh
md2pdf --plantuml-server https://www.plantuml.com/plantuml doc.md
md2pdf --plantuml-server http://localhost:8080 doc.md
```

**The source of every PlantUML block of the document is sent to that
server**, inside the URL of the request, where the server and any proxy on
the way can log it. `https://www.plantuml.com/plantuml` is a public service
on the Internet: use it only for diagrams that may leave your organisation,
and a server of your own for the others. Without the option nothing is
sent anywhere; with it, the diagrams go to the server you named and to no
other: a redirect to another address is reported, not followed.

A server for yourself is one command with the jar md2pdf already
downloaded (it listens on `127.0.0.1` only):

```sh
java -jar ~/.local/share/md2pdf/plantuml-mit-1.2026.10.jar -picoweb:8080:127.0.0.1
```

Details:

- The URL is the one the server answers at, before `/svg/…` or `/png/…`:
  for the public server it ends with `/plantuml`.
- md2pdf asks for SVG, and for PNG when the server has no SVG.
- `theme=`, `page=` and `scale=` work as with the jar (the theme is sent as
  a `!theme` line). Files and URLs a diagram may include are the server's
  business: md2pdf's sandbox applies to the local jar only.
- A server that wants a token gets it from the environment, as one header:
  `MD2PDF_PLANTUML_SERVER_HEADER='Authorization: Bearer …'`. md2pdf never
  prints it. A server behind an interactive single sign-on cannot be used.
- The usual proxy variables (`https_proxy`, `no_proxy`) are honoured.
- A very large diagram can exceed the URL length a server accepts; it then
  stays as code, like any diagram the server refuses or a server that
  cannot be reached. `--plantuml-jar` is ignored with a server.

## Syntax highlighting

Code blocks are coloured by pandoc's highlighter. A block tagged with a
language (```` ```c ````) uses it. An untagged fenced block gets a language
only when md2pdf finds a strong clue, tried in this order:

| Language | Clue |
|---|---|
| `diff` | `diff --git`, a `From <sha>` patch header, `--- a/` + `+++ b/`, or an `@@ -n,m +n,m @@` hunk |
| `xml` | starts with `<?xml` |
| `html` | starts with `<!DOCTYPE html` or `<html`, or a common HTML element with its closing tag |
| `cmake` | `cmake_minimum_required(`, `add_executable(`, `add_library(`, `target_*(`, `find_package(`, `add_subdirectory(` |
| `makefile` | `.PHONY:`, or a `target:` line followed by a tab-indented recipe |
| `bash` | an sh/bash/dash/zsh shebang, `$ ` or `# ` prompts on half the lines, or `fi`/`done`/`esac` |
| `cpp` | `std::`, `#include <header>` without `.h`, `template <`, `namespace`, `nullptr`, `public:` |
| `c` | `#include <x.h>` or `#include "x"`, `#define`, `int main(` |
| `javascript` | `console.`, `require(`, `import … from '…'`, `export default/const/function`, `document.`, `=>` with `const`/`let` |

Without a clue the block stays plain. Tag a block to force its language, or
tag it `text` to keep it plain. Indented code blocks are never guessed.

`--highlight-style` selects one of pandoc's styles; the dark ones
(`espresso`, `zenburn`, `breezedark`) also darken the background of the
highlighted blocks. `--no-highlight` turns colours and guessing off.

## Math formulas

Formulas use pandoc's TeX syntax: `$…$` inline, `$$…$$` on their own line
for a centred display formula. They become vector images that follow the
size of the surrounding text:

```markdown
Euler: $e^{i\pi} + 1 = 0$.

$$\sum_{n=1}^{\infty} \frac{1}{n^2} = \frac{\pi^2}{6}$$
```

- `--math mathjax` (default): a pinned MathJax (3.2.2) installed with npm in
  `${XDG_DATA_HOME:-~/.local/share}/md2pdf/mathjax-3.2.2/` on first use,
  which needs network access (like Mermaid).
- `--math latex`: `latex` and `dvisvgm`, for TeX's own typesetting (amsmath
  and amssymb are loaded). `latex` runs with shell escape disabled and file
  access limited to its working directory, and `dvisvgm` with all specials
  disabled. If the tools are missing, md2pdf warns and uses MathJax; a
  formula LaTeX rejects is rendered with MathJax.
- `--math none`: formulas are kept as TeX source in a code font.

`\tag{…}` on a display formula is shown as a right-aligned label.

A formula that cannot be rendered (TeX error, missing Node.js) stays as TeX
source and md2pdf prints a warning; the conversion itself never fails
because of math. A literal dollar next to a digit or a word can be read as a
formula delimiter by pandoc: write it `\$`.

## Why a pinned WeasyPrint

Two WeasyPrint versions can lay out the same table differently: 61.1 pushed a
wide table off the page where 67.0 fits it. md2pdf therefore never uses the
WeasyPrint found on the `PATH` by default. On first use it creates a venv of
its own at `${XDG_DATA_HOME:-~/.local/share}/md2pdf/weasyprint-67.0/` (with
`uv` when available, `python3 -m venv` + pip otherwise). `MD2PDF_VENV`
overrides that location, and `--pdf-engine=/path/to/weasyprint` uses another
installation.

WeasyPrint is the default engine because it turns `[text](#anchor)` links and
the table of contents into real PDF destinations and supports the CSS
`@page` margin boxes used for page numbers. wkhtmltopdf turns internal links
into `file://` URIs to a deleted temporary file and has no page numbers;
`--pdf-engine=wkhtmltopdf` still works, with a warning.

## Tables

A table cannot be narrower than the longest word of each of its columns, so
a cell holding a path, a URL, a long identifier or inline code used to push
the table past the right margin, where its last column was cut off. md2pdf
now estimates the width of every table. One that fits is left alone.
Otherwise the words too long for the page are cut into pieces: after a
separator (`/`, `_`, `.`, `-`, `:`...) first, anywhere when a piece is still
too long. Columns holding only short words keep them whole. Nothing is added
to the text: a path copied out of the PDF is the path.

Header cells are preserved: the words of the ordinary cells are cut first, as
small as needed, and a header word is cut only when that is not enough.

pandoc sets column widths from the dashes of the separator line as soon as
one line of the table is longer than 72 characters. When all the columns have
the same number of dashes, md2pdf ignores those widths and sizes the columns
from their content; give the columns different numbers of dashes
(`|----|------------|`) to choose the proportions yourself.

The estimate assumes a portrait page. With more columns than a page can hold
(pieces would be under about three characters wide), the table may still overflow:
put it in a landscape section or split it.

## Horizontal rules

pandoc reads a lone `---` line as the start of a YAML metadata block, which
can swallow part of the document or fail the conversion. md2pdf rewrites such
rules as `***` before conversion. A real frontmatter at the top of the file,
setext heading underlines and the content of code blocks are left untouched.

## Shell completion

`--gen-completion STYLE` prints a completion script for `sh` (bash), `csh`
(tcsh) or `zsh` to stdout and exits, so you redirect it where your shell expects
it:

```sh
md2pdf --gen-completion sh   > ~/.local/share/bash-completion/completions/md2pdf
md2pdf --gen-completion zsh  > ~/.zfunc/_md2pdf          # with fpath=(~/.zfunc $fpath)
md2pdf --gen-completion csh  > ~/.tcsh_completion        # then: source it from ~/.tcshrc
```

The script completes the options, the values of the enumerated ones
(`--dot-engine`, `--dot-rankdir`, `--mermaid-theme`, `--highlight-style`,
`--math`), complete the Markdown and PDF paths, and the `--ascii-art-font`
files. It is generated from the live option
parser, so it always matches the md2pdf that produced it: regenerate it after an
upgrade (the script carries the md2pdf version in a comment).

## Example document

[`example/example.md`](example/example.md) is a single document exercising
everything md2pdf renders: Latin filler text, tables, lists, code in nine
languages, very wide and very tall ASCII art, a directory tree, `dot` and
`mermaid` and `plantuml` diagrams, and math formulas. The PDFs it produces sit next to it:

| File | `--highlight-style` | `--dot-auto-layout` | ASCII art |
|:-----|:--------------------|:--------------------|:----------|
| `pygments.pdf` | `pygments` | off | text |
| `tango.pdf` | `tango` | off | text |
| `zenburn.pdf` | `zenburn` | off | text |
| `breezedark.pdf` | `breezedark` | off | text |
| `pygments-auto.pdf` | `pygments` | on | text |
| `pygments-svg.pdf` | `pygments` | off | svg |
| `pygments-svg-font.pdf` | `pygments` | off | svg, Hack outlines |

`pygments.pdf` and `pygments-auto.pdf` are the same document, so comparing them
shows what the auto layout does: the very wide directory tree collapses to a
12 mm strip without the option, and fills the page (73 × 257 mm) with it.
`pygments.pdf` and `pygments-svg.pdf` likewise show the two ASCII-art forms: as
text the 129-row drawing flows across three pages, as an SVG it is scaled to fit
one. `pygments-svg-font.pdf` repeats the SVG form with
`--ascii-art-font .../Hack-Regular.ttf`, whose glyphs are vector outlines: its
ASCII art is no longer selectable text, it depends on no installed font, and it
draws the strokes of a different typeface.

Regenerate them all with:

```sh
for theme in pygments tango zenburn breezedark; do
  md2pdf --highlight-style "$theme" example/example.md "example/$theme.pdf"
done
md2pdf --highlight-style pygments --dot-auto-layout \
  example/example.md example/pygments-auto.pdf
md2pdf --highlight-style pygments --ascii-art svg \
  example/example.md example/pygments-svg.pdf
md2pdf --highlight-style pygments --ascii-art svg \
  --ascii-art-font /usr/share/fonts/truetype/hack/Hack-Regular.ttf \
  example/example.md example/pygments-svg-font.pdf
```

## Development

```sh
uv run --extra test pytest                       # all tests
uv run --extra test pytest -m "not integration"  # skip the real conversion
```

The integration test needs pandoc and installs WeasyPrint on its first run.
CI runs the suite on Ubuntu (Python 3.10 to 3.13) and on Windows; the tests
of the POSIX shell scripts and packages are skipped there.
`packaging/build-packages.sh [OUTDIR]` builds the deb and rpm packages with
[nfpm](https://nfpm.goreleaser.com); `packaging/smoke-test.sh` installs one in
a Debian or Fedora container and converts a sample.
`packaging/repo/build-repo.sh PKG_DIR OUT_DIR` builds the signed apt and dnf
repositories from packages (key in `MD2PDF_REPO_KEY`, base URL in
`MD2PDF_REPO_URL`); `packaging/repo/check-repo.sh` installs from them in
containers.
The tool lives in `src/md2pdf/cli.py`; that file is also published as-is as
the single-file `md2pdf` release asset.

The release procedure is described in [RELEASE.md](RELEASE.md).

## License

[MIT](LICENSE) © Rémi Cohen-Scali
