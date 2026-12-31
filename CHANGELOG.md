# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
uses [Semantic Versioning](https://semver.org/).

## [1.13.0] - 2026-12-31

### Added

- Emoji render in colour, and the same way wherever md2pdf runs. md2pdf
  carries its own pinned copy of Noto Color Emoji and names it in the
  stylesheet: asking the machine gave a different document per platform,
  because WeasyPrint writes Debian's CBDT bitmaps into the PDF as images but
  composes none of the coloured layers of a COLR font, which is what Fedora
  (`Noto-COLRv1.ttf`) and Windows (Segoe UI Emoji) provide.
- pandoc's `emoji` extension: `:rocket:` comes out as the character, in
  documents with maths as well as without.
- On Windows the font is an optional part of the installation, worth about
  11 MB. The installer asks, and `EMOJIFONT=0` declines it in a silent
  installation; without the font md2pdf falls back to the system one and
  keeps converting, in black and white.

### Fixed

- An emoji is measured at its real width -- about twice a letter -- when
  md2pdf decides whether a table fits the page and when it lays out an ASCII
  drawing. Counted as one column, a row of emoji ran past the right margin
  with nothing in the document to show for it.

## [1.12.0] - 2026-12-26

### Added

- `--link-base [REPO=]URL`, repeatable, rewrites a relative link to an
  existing file of a repository (by default the git repository of the
  document) to the URL it is published at, the repository's tree kept: a
  `.md` file becomes its `.pdf`, its anchor `#nameddest=`, and any other file
  keeps its name. In a git repository only tracked files count: a `.md`
  whose `.pdf` is not tracked links to the `.md` itself, and an untracked
  file keeps its link. The original file name is the link's title.
- Each release publishes `md2pdf-X.Y.Z-sbom.cdx.json`, a CycloneDX 1.6
  inventory of what md2pdf ships, derived from the pinned components, with
  the project identified as `pkg:github/rcoscali/md2pdf@vX.Y.Z`.
- `SECURITY.md`, a security policy with GitHub's private vulnerability
  reporting as its channel, and `CONTRIBUTING.md`.

## [1.11.0] - 2026-12-18

### Added

- `--history` appends the amendments of the document, read from git: the
  merge requests, pull requests or main-line commits that changed its
  source, each with its date, its wording, the sections it touched and its
  authors. `--history-tags PATTERN` groups them by release, with the
  unreleased ones first. The wording is the title of the request, or a
  `Doc-Change: <document id>: <text>` commit trailer (`--history-trailer`,
  `--history-id`). `--history-ignore-line REGEX` leaves out an amendment that
  only moves a version stamp, `--history-path` names the sources of a
  document made of several files, and `--history-unit commit` lists every
  commit. `--history-json FILE` writes the data and converts nothing, and
  `--history-extra FILE.json` prints lines computed by another tool under a
  version. The Markdown file is never modified. A shallow clone is refused,
  because a truncated history would read as a complete one.
- `--bookmarks-depth N` sets the deepest heading level bookmarked in the PDF
  outline (default 6, every heading; 0 writes no outline).
- `--check-bookmarks` reads the outline of the PDF back and fails, with a
  diff, when it is not the headings of the document: order, level and text,
  section numbers included.
- The table of contents has a bookmark, `Table of contents`, at the top of
  the outline.
- `docs/manual/Bookmarks-and-history.md`, a manual page for both.
- The manual is built with both. Its PDF ends with *History of this manual*,
  the amendments of `docs/manual/` by release, and its build fails when the
  bookmark panel is not the headings of the pages. A release, which only
  moves the version in the install commands, is not listed as an amendment.
  `build-manual.py --no-history` builds from a shallow clone, which cannot
  give the chapter. The `docs` and `repo` workflows fetch the whole history
  for it, and the build reads the outline back: it fails when the manual
  does not end with its history or when the history names no release. A
  pull request that changes the CLI builds the manual too.

- Man pages: `md2pdf(1)`, for the command line (every option, the exit
  status, the environment and the files), and `md2pdf(7)`, for the Markdown
  that md2pdf understands (the fenced blocks, the words that tune one, nested
  blocks, math, tables, front matter and reports). They are written in
  Markdown in `docs/man/`, compiled by `packaging/build-man.sh` with pandoc,
  and installed by the deb and rpm packages in `/usr/share/man`. A test
  fails when an option of `--help` is missing from the page, or the page
  names one that does not exist.

### Changed

- The outline carries the title once. The title block and the document's
  first heading both print the title and both were bookmarked; the title
  block no longer is when a level-1 heading says the title. A PDF converted
  from the same Markdown therefore has one bookmark fewer and one more for
  the table of contents.
- `docs/manual/build-manual.py` renders with the md2pdf of the tree
  (`.venv/bin/md2pdf`, else the module of `src/`) and no longer falls back to
  the one found on `PATH`, which may be a release older than the manual it is
  asked to render.

- The packages install `README.md` and `CHANGELOG.md` compressed
  (`README.md.gz`, `CHANGELOG.md.gz` in `/usr/share/doc/md2pdf/`). The
  licences stay as plain files.

### Fixed

- Diagrams, trees and ASCII art inside a list item or a block quote are
  rendered. A fenced block was recognised only when its fence started a line,
  so a `dot`, Mermaid or PlantUML block, an ASCII tree or a box drawing under
  a list item or after a `> ` was left as plain code, without a warning. Each
  such block now goes through the same passes as any other, and the result is
  put back behind the prefix of its item or quote, however deeply they nest
  (#13).

## [1.10.2] - 2026-12-16

### Added

- The manual is published as a PDF on the package site, next to the
  packages: <https://packages.cohenscali.net/md2pdf-manual.pdf>. `repo.yml`
  builds it from `docs/manual/` and hands it to
  `packaging/repo/build-repo.sh`, whose third argument is optional so that a
  site built without a manual links none rather than a missing file. The
  README links it beside the wiki, which carries the same pages.
- WinGet manifests are generated from the MSI rather than submitted blind:
  `packaging/winget/make-manifests.py` writes the three files from the MSI's
  own Property table (msitools on Linux, `msi.dll` on Windows), taking the
  ProductCode, the UpgradeCode, the version, the publisher and the SHA-256
  from it, so a version needs no hand edit and the manifests can be read in a
  pull request. The `winget-validate` workflow regenerates them from the
  published release asset, checks the MSI against `SHA256SUMS`, then runs
  `winget validate --manifest` and `winget install --manifest` on a Windows
  runner, asserts the installed `md2pdf --version`, and uninstalls.

### Changed

- The manual and the README are under CC BY-SA 4.0, the code staying MIT.
  The MIT grant the code carries said nothing about the prose, which is what
  a tool like this is most often reused through: a project documenting its
  own tooling copies a page rather than a function. The scope and the
  canonical text are in `LICENSE-docs`, which now ships in the wheel, the
  sdist, `/usr/share/doc/md2pdf` of the deb and the rpm, and the Windows
  bundle; the cover of the manual states it. Reuse, commercially included, is
  unchanged — what the licence adds is attribution and the same terms on what
  is built from the text.

## [1.10.1] - 2026-12-16

### Fixed

- A fenced block written inside another one, as a manual does to show an
  example (````markdown ... ````), was treated as a block of its own. An inner
  ```dot, ```mermaid or ```plantuml was rendered for real: graphviz or mmdc ran,
  and an image data URI was pasted inside the example instead of the code the
  example was meant to show. Blocks are now recognised by the fence that really
  opened them, as CommonMark counts them (a closing fence is at least as long
  as the opening one), so the content of an example stays code. Pages of one
  manual went from 50 to 36 once the spurious images were gone.

## [1.10.0] - 2026-12-16

### Added

- `--css FILE`: a stylesheet applied after the built-in one, so its rules win at
  equal specificity (repeatable; the last one named wins). It lets a project
  state its own page size, margins, running head, footer and cover without
  forking md2pdf. The path is resolved from the caller's directory rather than
  from the document's, since pandoc runs in the latter; a missing file is
  reported and skipped instead of failing the conversion.
- `--number-sections`: number the headings (`1`, `1.1`, …) in the body and in
  the table of contents.
- `--toc-leaders`: draw the table of contents with a dotted leader and a
  right-aligned page number on each entry, as a printed report does. The
  numbers come from `target-counter`, so no second pass over the document is
  needed.
- `--toc-page`: give the table of contents pages of its own, so the body starts
  on a fresh page. The break is skipped when the table of contents is the first
  element, so a document converted with `--no-title` gets no blank page 1.

All four options are off by default: an existing document converts exactly as it
did before.

- `example/example-customlayout.md` is a worked example of the report layout,
  with its stylesheet and its rendered PDF: a full-bleed A4 cover drawn from a
  named page and an inline SVG, a running head that follows the current
  section, and each element shown next to the rule that produces it. It records
  the traps it had to work around, since they are not obvious from the CSS:
  pandoc prints any line of a raw HTML block indented by four spaces or more as
  a code block, and WeasyPrint implements neither `display: flex` nor
  `object-fit`.

### Fixed

- The PDF title came from the first `# ` heading even when the document declared
  a `title:` in its YAML frontmatter. A document titled `md2pdf — document
  d'exemple` but whose first section was "Introduction" got `/Title:
  Introduction` in the properties and "Introduction" in the printed title
  block, which contradicted `--no-title`: that option drops the block on the
  promise that "the PDF properties keep the title", and the title it kept was
  the wrong one. The frontmatter now wins, since it is the declaration pandoc
  itself reads; a document without one still falls back to its first `# `
  heading, then to the file name. Pagination is unaffected.
- `--css` was not offered file completion: the shell offered an empty slot where
  it should have listed the stylesheet the reader is reaching for. It is now
  listed with the other path-valued options, so `--gen-completion` completes a
  path for it in every style. The completion tests now check that a path-valued
  option carries a completer, not merely that its name appears in the script —
  the check that would have caught it.

## [1.9.1] - 2026-12-12

### Changed

- On Windows, the bundled WeasyPrint is now a PyInstaller *onedir* bundle that
  md2pdf builds itself, instead of the *onefile* executable upstream
  publishes. A onefile unpacks its whole runtime into `%TEMP%` on every
  launch, which cost 1.5 to 1.8 s per conversion before any rendering; the
  onedir bundle starts in about 0.4 s. The MSI gets smaller (79.4 MiB to
  67.9 MiB), because the Windows Installer compresses the tree as one solid
  block; the zip gets slightly bigger (99.9 MiB to 102.4 MiB), because it
  stores the 223 files of the bundle individually. The installer is the form
  WinGet and most workstations use, so the faster bundle is also the smaller
  download.
- The WeasyPrint build is reproduced from pinned sources: 20 wheels and 26
  MSYS2 packages, by version and SHA-256, plus Python 3.12.10 and PyInstaller
  6.22.3. Building it rather than taking the build machine's libraries is what
  makes the bundle the same on every runner. An MSYS2 bump is therefore a
  deliberate change (MSYS2 keeps no archive of a superseded package), as
  `packaging/windows/README.md` documents.


### Added

- A render cache: the image drawn for a diagram or a formula is kept on disk
  and read back by the next conversion of a document holding the same block,
  which roughly halves the time a rebuild takes (`example/example.md` goes
  from 7.8 s to 3.8 s). Entries are keyed by the source of the block, the
  options it is rendered with and the version of the renderer, so an upgrade
  of Graphviz, Mermaid, PlantUML or MathJax never reads an image it did not
  draw. The cache is in `${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache/`
  (`%LOCALAPPDATA%\md2pdf\cache\` on Windows), one sub-directory per kind.
- An entry is swept once it has not been written for 8 hours, by a sweep that
  runs in the background at the start of a conversion: it costs no time and
  never deletes what the conversion still needs. `MD2PDF_CACHE_MAX_AGE`
  (or `--cache-max-age`) sets that age — `900`, `90s`, `45m`, `8h`, `7d`, or
  `0` to keep entries for ever.
- `MD2PDF_CACHE=0` (or `--no-cache`) turns the cache off, `MD2PDF_CACHE_DIR`
  (or `--cache-dir`) moves it. The environment wins over the options, so a
  value set by an installer or a shell profile is never overridden by an
  option that was not given. `--verbose` prints the settings and what the
  cache reused.
- The Windows installer asks about the cache in a dialog of its own (a tick
  box, the folder and the age) and writes `MD2PDF_CACHE`, `MD2PDF_CACHE_DIR`
  and `MD2PDF_CACHE_MAX_AGE` in the user's environment, or the machine's in an
  all-users installation. A silent installation takes the same three as
  public properties (`CACHEMENU`, `CACHEDIR`, `CACHEAGE`); an upgrade keeps
  what the previous installation chose. `install.sh` gained `--no-cache`,
  `--cache-dir` and `--cache-age`, and prints the `export` lines to add to a
  shell profile.

### Changed

- WeasyPrint's version is no longer asked by running the program when the
  answer is already known: the Windows package declares it in `VERSIONS.txt`
  (written by `build.ps1`, which checks it), and every installation remembers
  it beside the executable. Its `weasyprint.exe` is a PyInstaller one-file
  program, so the old probe unpacked 28 MiB on every run; a trivial document
  converts in 1.2 s instead of 2.5 s.
- Mermaid diagrams are rendered in parallel, up to three at a time, as
  PlantUML diagrams already were: four diagrams take 7.2 s instead of 11.2 s.

### Fixed

- The Windows installer writes `MD2PDF_CACHE`, `MD2PDF_CACHE_DIR` and
  `MD2PDF_CACHE_MAX_AGE` only when the installation answered something about
  the cache, in its dialog or on the `msiexec` command line. A silent
  installation given no cache property wrote `MD2PDF_CACHE=1` all the same,
  which turned the cache on without the user asking for it. An upgrade that
  is given nothing now also keeps the settings of the installation it
  replaces instead of dropping them with its components.

## [1.8.2] - 2026-12-12

### Fixed

- Task lists (`- [ ]` / `- [x]`) now show a tick in a checked box. pandoc
  emits a real `<input type="checkbox">` and relies on its own stylesheet to
  draw it; md2pdf drops that stylesheet with the rest of pandoc's default CSS
  (see HTML_TEMPLATE), so WeasyPrint's UA style painted a checked box as a
  plain black square, indistinguishable from an unchecked one at small sizes.
  The box, its tick and the marker-gutter alignment are now md2pdf's own CSS.

## [1.8.1] - 2026-12-10

### Added

- A syntax directory: every `*.xml` file of
  `${XDG_DATA_HOME:-~/.local/share}/md2pdf/syntax/`
  (`%LOCALAPPDATA%\md2pdf\syntax\` on Windows) is given to pandoc as a KDE
  syntax definition on each conversion, without `--syntax-definition`. The
  directory is optional and md2pdf does not create it. `MD2PDF_SYNTAX_DIR`
  names another directory, `--no-syntax-dir` ignores it, and a file named
  with `--syntax-definition` wins over one of the same language in the
  directory.

## [1.8.0] - 2026-12-10

### Added

- The Windows MSI adds "Convert to PDF with md2pdf" to the menu Explorer
  shows on a right click on a `.md` or `.markdown` file: the PDF is written
  next to the file, and the console window stays open when the conversion
  fails. On Windows 11 the entry is under "Show more options". The installer
  has a page for it, with a box to decline the menu and a field for the
  options md2pdf is run with; `EXPLORERMENU=0` and `EXPLOREROPTIONS="..."`
  do the same on the `msiexec` command line. The options are kept in the
  environment variable `MD2PDF_EXPLORER_OPTIONS`, which can be changed
  afterwards. An upgrade keeps both choices, and uninstalling removes the
  entry and the variable. The portable zip adds no menu.

## [1.7.2] - 2026-12-10

### Added

- `--syntax-definition FILE`, repeatable: a KDE syntax definition (XML) given
  to pandoc, so that the blocks tagged with a language pandoc does not know
  are coloured with the chosen `--highlight-style`. md2pdf ships no
  definition; a relative path is read from the directory md2pdf is called in,
  a missing file stops md2pdf before the conversion, and `--no-highlight`
  ignores the option. The completion scripts complete a file name for it.

## [1.7.1] - 2026-12-05

### Added

- Windows packages, built and published by the release workflow on every
  release: `md2pdf-X.Y.Z-windows-x64.zip` and an MSI,
  `md2pdf-X.Y.Z-windows-x64.msi`, listed in `SHA256SUMS`. They hold their own
  Python, WeasyPrint 67.0, pandoc, Graphviz and the DejaVu fonts, so that a
  Windows x64 workstation needs nothing else, and no network access, to
  convert a document with diagrams; Node.js, Java and LaTeX stay optional, as
  elsewhere. The MSI installs for the current user in
  `%LOCALAPPDATA%\Programs\md2pdf`, or for all users (`ALLUSERS=1`) in
  `%ProgramFiles%\md2pdf`, adds only that directory to the `PATH`, upgrades
  in place and installs silently with `msiexec /i ... /qn`. It does not use
  the Restart Manager: installing or removing it closes no program, and a
  file still in use is removed at the next restart. The release
  signs the MSI when a signing secret is configured (SignPath Foundation, or
  a self-signed certificate of the maintainer, whose public part is then
  published as `md2pdf-codesign.cer`); until then it is unsigned. A job of
  `ci.yml` builds the packages and installs, uses and uninstalls them on
  every push to `main` and every pull request that changes more than the
  README, the changelog and `RELEASE.md`, and after a release the `winget`
  job submits the new version to `microsoft/winget-pkgs` as `rcoscali.md2pdf`
  when the secret `WINGET_TOKEN` is set and the package exists there. The README describes installation and verification;
  `packaging/windows/README.md` the build; `RELEASE.md` the setup of WinGet
  and of signing.
- With the environment variable `MD2PDF_BUNDLE` set to a package directory,
  md2pdf runs the pandoc and Graphviz of that directory by their full paths,
  so that a `pandoc.exe` or `dot.exe` in the folder being converted does not
  replace them, converts with its WeasyPrint, stops and asks for a
  reinstallation when its pandoc or WeasyPrint is missing, and uses the
  DejaVu fonts of that
  directory instead of those of the workstation. The Windows launcher
  `md2pdf.cmd` sets it.

### Fixed

- The outline of a PlantUML note no longer folds over its text. PlantUML
  draws the sides and the fold of a note with arcs of radius 0, which the
  SVG specification defines as straight lines, and weasyprint bent them into
  a curve: the note came out as a distorted envelope, with a diagonal across
  its text. md2pdf now writes those arcs as the lines they are, which is
  what the other renderers already drew.

## [1.7.0] - 2026-12-04

### Added

- `--no-title` leaves out the title block printed at the top of the
  document, which repeats the first heading. The title stays in the PDF
  properties and in the running head.
- md2pdf runs on Windows: portable file locks, the WeasyPrint venv and
  mermaid-cli under their Windows paths, data under `%LOCALAPPDATA%\md2pdf`,
  Chrome or Edge found outside the `PATH`, the stylesheet passed as a file
  URI. CI runs the test suite on `windows-latest`.

## [1.6.0] - 2026-12-04

### Added

- `--no-toc`, and `--toc-depth 0`, leave the table of contents out.
  `--toc-depth` now refuses a value outside 0 to 6.

### Fixed

- A table whose cells hold long unbreakable words (paths, URLs, identifiers,
  inline code) no longer runs past the right margin: the words too long for
  the page are cut after their separators, without adding any character to
  the text. Header cells are cut last, only when cutting the other cells is
  not enough. Tables that fit are unchanged.

### Changed

- The column widths pandoc derives from the dashes of a table's separator
  line are ignored when all columns have the same number of dashes: such a
  table is now sized from its content instead of in equal columns. Different
  numbers of dashes are still honoured.

## [1.5.1] - 2026-12-03

### Added

- `--plantuml-server URL` renders PlantUML blocks with a PlantUML server
  (a public one such as `https://www.plantuml.com/plantuml`, or one of your
  own) instead of the local jar: no Java needed. The source of the diagrams
  is sent to that server only, and only with the option; redirects are not
  followed. SVG is asked for, PNG when the server has none. A token can be
  given as `Name: value` in `MD2PDF_PLANTUML_SERVER_HEADER`.

### Changed

- PlantUML diagrams that fail for the same reason are reported in one
  warning.

## [1.5.0] - 2026-12-03

### Added

- PlantUML diagrams: ` ```plantuml ` and ` ```puml ` blocks are rendered as
  vector images (SVG), with or without `@startuml`/`@enduml`. md2pdf
  downloads a pinned PlantUML jar (1.2026.10, MIT build) on first use and
  uses it only if its SHA-256 matches the pinned one; `java` is required.
  PlantUML runs with its `SANDBOX` profile: a diagram cannot read files or
  fetch URLs.
- `--no-plantuml`, `--plantuml-theme NAME` and `--plantuml-jar FILE`; per
  block, `theme=`, `scale=fit|none` and `page=landscape`.
- A diagram that cannot be rendered stays as code with a warning giving the
  line of the error in the block; a diagram shrunk under 6 pt gets a note.
  `--verbose` names the jar and gives the time and size of each diagram.

## [1.4.0] - 2026-12-03

### Added

- Block options: words after the language tag of a fenced block, or a
  `<!-- md2pdf: ... -->` comment on the line before it, choose how that one
  block is rendered. `tree=auto|graph|text|svg|none` for an ASCII tree,
  `art=text|svg|none` for ASCII box art, `scale=fit|none` and
  `page=landscape`. A block's option wins over the command line.
- `--tree auto|graph|text|svg|none` sets the rendering of every ASCII tree.
  `text` keeps the tree as text in a type small enough for its widest line
  to fit the page, so that no line is folded and the tree has as many lines
  as in the source; under 6 pt a note gives the size a landscape page would
  allow. With `scale=none` the type stays at 9 pt and long lines are folded,
  resuming under their comment with the vertical rails of the drawing kept.
  `svg` draws the tree as one vector image.
- `page=landscape` puts a `dot` diagram, a tree or a drawing on landscape
  pages of its own; sizes are computed for the turned page.
- `--verbose` (`-v`) lists on stderr what was tried for each block, best
  first with the one applied marked, and each step of the conversion:
  settings, block options taken from comments, diagram sizes, auto-layout
  candidates, tree renderings, drawing type sizes, guessed code languages,
  formulas, the pandoc command and its duration.

- Text blocks with lines too long for the page (untagged, or tagged `text`,
  `txt`, `plain`, `ascii`, `art`) are set in a type small enough for their
  widest line, so that a drawing made of characters is not folded. It is done
  when the type stays at 6 pt or more, or when the block is a drawing; long
  prose lines are left to fold, and code is never touched.

### Changed

- ASCII trees default to `auto`: a tree whose diagram would have labels under
  6 pt once shrunk to the page is now kept as text instead of being drawn
  unreadably small. A note says so and ranks every rendering by the size of
  its text on the page. `--tree graph` restores the previous behaviour.
- Without graphviz, or with `--no-dot`, a tree is set as fitted text instead
  of being left as a code block, whose long lines were folded.
- ASCII box art set as text has its own padding and a size rounded down: the
  widest line of a drawing that just filled the width could lose its last
  character. A drawing set under 6 pt is reported, with the size a landscape
  page would allow.
- In a tree, a comment after the name (two spaces or a `#`) is drawn under
  the name in smaller type instead of being part of the label, so a directory
  with a comment is drawn as a folder; lines holding only `│` are no longer
  drawn as nodes.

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

[1.10.1]: https://github.com/rcoscali/md2pdf/releases/tag/v1.10.1
[1.1.0]: https://github.com/rcoscali/md2pdf/releases/tag/v1.1.0
[1.0.1]: https://github.com/rcoscali/md2pdf/releases/tag/v1.0.1
[1.0.0]: https://github.com/rcoscali/md2pdf/releases/tag/v1.0.0
