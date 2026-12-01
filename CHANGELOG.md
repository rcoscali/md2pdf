# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.3.1] - 2026-12-02

### Added

- `--list-ascii-art-fonts` prints the installed fonts that `--ascii-art-font`
  can draw with, and exits. It reads every font file under the usual folders
  (`/usr/share/fonts`, `/usr/local/share/fonts`, `$XDG_DATA_HOME/fonts`,
  `~/.fonts`, `~/.local/share/fonts`, and the macOS ones) and keeps the
  families that have the box-drawing characters, the whole printable ASCII
  range, and a single advance width — the same two conditions the outline
  drawing itself needs. The listing gives each family's advance width and
  path, and counts the files it rejected and why, so "why is my font not
  accepted" has an answer. Nerd Font bundles are listed like any other font.

### Changed

- The vector-outline example, `example/pygments-svg-font.pdf`, is drawn with
  Hack instead of FreeMono: FreeMono's advance (0.600 em) and strokes are so
  close to DejaVu Sans Mono's (0.602 em) that the difference the example is
  meant to show was invisible.

## [1.3.0] - 2026-12-01

### Added

- `--ascii-art text|svg|none` chooses how box art is drawn. `svg`, which is
  off by default, emits a vector image filling the content width instead of
  shrinking the type, so a wide drawing stays readable; a drawing taller than
  the page is scaled to fit one page instead of flowing across pages.
  `--ascii-art-font FONT.ttf` draws the glyphs as vector outlines from that
  TrueType font, so the artwork depends on no installed font.
- ASCII box art (a drawing made of `+`, `-` and `|`) is redrawn in place with
  the box-drawing characters `┌ ─ │ └ ├ ┬ ▶ ▼` and set at a font size that
  keeps the widest line on one line, instead of being folded into a staircase
  by `pre-wrap`. A block qualifies when it is untagged or tagged `text`, `txt`,
  `plain`, `ascii` or `art` and has two or more `+---+` border rows, so a tree
  still goes to graphviz and real code is never touched.
- Two example PDFs of that: `pygments-svg.pdf` for the SVG form and
  `pygments-svg-font.pdf` for the vector-outline form with Hack.
- A [screenshots page](images/screenshots.html) of the rendered output,
  showing the source markdown and the PDF it produces, with the syntax
  highlighting of the `tango` and `pygments` themes, with the same gallery in
  [screenshots.md](images/screenshots.md). The gallery, `screenshots.md` and
  the images are published on GitHub Pages under `images/`.
- `--gen-completion sh|csh|zsh` prints a shell completion script to stdout,
  generated from the option parser: it completes the options, the values of
  the enumerated ones and the input/output paths.
- An [example document](example/example.md) exercising everything md2pdf
  renders (Latin filler text, code in nine languages, very wide and very tall
  ASCII art, diagrams and math), shipped with the PDFs it produces under four
  highlight themes and with `--dot-auto-layout`.

### Fixed

- The README and the `--help` text claimed that a `│` line was enough to
  trigger the graphviz ASCII-tree rendering; only `├──` and `└──` do.

## [1.1.0] - 2026-11-30

- Signed apt and dnf repositories on GitHub Pages
  (`https://rcoscali.github.io/md2pdf/`), rebuilt on every release.
- Diagram layout control: `--dot-engine`, `--dot-attr`, `--dot-rankdir`,
  per-block options on the ` ```dot ` line, and an opt-in
  `--dot-auto-layout` that re-lays out diagrams too large for the page.
- Mermaid diagrams: ` ```mermaid ` blocks are rendered with a pinned
  mermaid-cli (11.17.1) installed with npm on first use; `--no-mermaid`,
  `--mermaid-theme` and a per-block `theme=`.
- Syntax highlighting of code blocks, with the language of untagged blocks
  guessed (diff, xml, html, cmake, makefile, bash, C++, C, JavaScript);
  `--highlight-style` picks one of pandoc's styles, `--no-highlight` turns it
  off.
- Math formulas (`$…$`, `$$…$$`) rendered as vector images with a pinned
  MathJax (3.2.2, installed with npm on first use) or with `latex` +
  `dvisvgm` (`--math mathjax|latex|none`); LaTeX falls back to MathJax per
  formula, and a formula that cannot be rendered stays as TeX source, with a
  warning.
- Diagrams taller than the page are scaled down instead of being clipped.
- The first line of code blocks is no longer indented by the inline code
  padding.
- ` ```dot ` opening lines with extra words are now read as layout options;
  previously such blocks were left as code.

## [1.0.1] - 2026-11-30

- Debian (`.deb`) and RPM (`.rpm`) packages attached to each release, built
  with nfpm and covered by `SHA256SUMS`.

## [1.0.0] - 2026-11-30

First public release.

- Markdown to PDF through pandoc, with a linked table of contents
  (`--toc-depth`), "page N / total" footer and running head
  (`--no-page-numbers`).
- WeasyPrint pinned to 67.0 in a dedicated venv, built on first use
  (`MD2PDF_VENV` to relocate it); `--pdf-engine` selects another engine.
- ```` ```dot ```` blocks and ASCII trees rendered as images with graphviz
  (`--dpi`, `--no-dot`).
- Several inputs into one output directory; missing directories created.
- Lone `---` rules no longer read by pandoc as YAML metadata.
- `--version`; `install.sh` for the single-file release.

[1.1.0]: https://github.com/rcoscali/md2pdf/releases/tag/v1.1.0
[1.0.1]: https://github.com/rcoscali/md2pdf/releases/tag/v1.0.1
[1.0.0]: https://github.com/rcoscali/md2pdf/releases/tag/v1.0.0
