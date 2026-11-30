# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
