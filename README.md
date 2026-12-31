# md2pdf

[![ci](https://github.com/rcoscali/md2pdf/actions/workflows/ci.yml/badge.svg)](https://github.com/rcoscali/md2pdf/actions/workflows/ci.yml)

`md2pdf` converts Markdown to PDF through [pandoc](https://pandoc.org/) and a
pinned [WeasyPrint](https://weasyprint.org/). It produces a linked table of
contents, working internal links and "page N / total" footers, and renders
DOT, Mermaid, PlantUML and ASCII-tree diagrams, highlighted code and math formulas. The
whole tool is a single Python file with no runtime dependency beyond the
standard library.

- [Screenshots](https://packages.cohenscali.net/images/screenshots.html) of what md2pdf renders,
  including the auto-layout of ASCII art and the syntax highlighting.
- [Manual](https://github.com/rcoscali/md2pdf/wiki) — as a wiki, and as a
  [PDF](https://packages.cohenscali.net/md2pdf-manual.pdf).

## Features

- Markdown to PDF through pandoc, with a linked table of contents
  (`--toc-depth`, `--no-toc`), a title block (`--no-title`), working internal links, a "page N / total"
  footer and a running head (`--no-page-numbers`).
- Report layout, for deliverables: numbered headings (`--number-sections`), a
  table of contents with dotted leaders and page numbers (`--toc-leaders`) on
  pages of its own (`--toc-page`), and a project stylesheet overriding the page
  setup, header and footer (`--css`, repeatable). All off by default.
- A bookmark panel that follows the headings: one entry per heading, the
  title once, the table of contents too (`--bookmarks-depth`), and a check
  that the PDF says what the document says (`--check-bookmarks`).
- The history of a document, read from git (`--history`): the merge requests
  or commits that changed its source, by release (`--history-tags`), with the
  sections they touched; as JSON for another tool (`--history-json`).
- Tables stay inside the page: a path, URL or identifier too long for its
  column is cut after its separators.
- WeasyPrint pinned to 67.0 in a dedicated venv, built on first use
  (`MD2PDF_VENV` to relocate it); `--pdf-engine` selects another engine.
- ` ```dot ` blocks and ASCII trees rendered as images with graphviz,
  also inside list items and block quotes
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
- Task lists (`- [ ]` / `- [x]`): a checked box carries a visible tick, and
  the label stays on the box's line, aligned with a plain bullet's text.
- Several inputs into one output directory; missing directories are created.
- Lone `---` rules are no longer read by pandoc as YAML metadata.
- A warning for images wider than the page (with Pillow installed).
- Debian/RPM packages and signed apt/dnf repositories (see Install), with
  the man pages `md2pdf(1)` and `md2pdf(7)`.

## Requirements

- Linux, macOS or Windows. The Windows package ([Windows](#windows)) holds
  everything below except what is marked optional; the requirements that
  follow are those of a Linux or macOS installation, or of Windows without
  the package.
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
# and the render cache: --no-cache  --cache-dir DIR  --cache-age AGE
```

`install.sh` writes no configuration file: md2pdf's settings are environment
variables. Given a cache option, it prints the `export` lines to add to a
shell profile, and installs nothing else:

```sh
curl -fsSL https://raw.githubusercontent.com/rcoscali/md2pdf/main/install.sh \
  | bash -s -- --no-cache
```

By hand: download `md2pdf` and `SHA256SUMS` from the
[release page](https://github.com/rcoscali/md2pdf/releases), then:

```sh
sha256sum -c --ignore-missing SHA256SUMS        # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS    # macOS
install -m 0755 md2pdf ~/.local/bin/md2pdf
```

## Windows

For Windows on x64, md2pdf is published as a self-contained
package: it holds its own Python, pandoc, Graphviz, WeasyPrint and fonts, so
a workstation needs nothing installed beforehand and no network access to
convert a document with diagrams and trees. It never uses, modifies or
registers a Python already installed on the workstation. Other architectures
(ARM64, 32-bit) are not packaged.

The package comes in two forms, published with each release next to the
other assets: `md2pdf-X.Y.Z-windows-x64.msi` (an installer) and
`md2pdf-X.Y.Z-windows-x64.zip` (the same files, to unpack anywhere). X.Y.Z is
the version of the release. Both contain the same tree, described in
[packaging/windows/README.md](packaging/windows/README.md).

### Install with WinGet

The package is meant to be published in the Windows Package Manager
community repository as `rcoscali.md2pdf`, but it is not there yet: the first
submission to [microsoft/winget-pkgs](https://github.com/microsoft/winget-pkgs)
is made by hand after a release, and Microsoft must accept it. Once it has
been accepted, this installs the MSI for the current user, without
administrator rights:

```powershell
winget install rcoscali.md2pdf
```

Until that submission is accepted the command does not find the package: use
the MSI or the zip below.

### Install with the MSI

Download `md2pdf-X.Y.Z-windows-x64.msi` from the
[release page](https://github.com/rcoscali/md2pdf/releases), check it as
described in [Verify the download](#verify-the-download), and double-click it.
The installer shows the licence, asks whether to install for the current
user (preselected) or for all users, asks about the
[Explorer menu](#the-explorer-menu) and about the
[render cache](#the-render-cache), then installs. Choosing "all users"
requires administrator rights; Windows asks for them.

For a silent installation, as a deployment tool runs it, use `msiexec`. For
the current user only, with no administrator rights:

```powershell
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn
```

For all users, from a command prompt or PowerShell started as administrator
(or by a tool running as SYSTEM):

```powershell
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn ALLUSERS=1
```

`msiexec` returns 0 when the installation succeeded and 3010 when it
succeeded and asks for a restart (md2pdf does not need one).

Where it installs, and what changes on the `PATH`:

| Scope | Directory | `PATH` entry added to |
|---|---|---|
| Current user (default) | `%LOCALAPPDATA%\Programs\md2pdf` | the user's `PATH` |
| All users (`ALLUSERS=1`) | `%ProgramFiles%\md2pdf` | the system `PATH` |

The entry is that directory and nothing else. It holds only the launcher
`md2pdf.cmd`: `python`, `pandoc`, `dot` and `weasyprint` are inside it, in
subdirectories, and are not put on the `PATH`, so the pandoc or Python of
your workstation keep working as they do today. A terminal that was already
open does not see the new `PATH`: open a new one, then check the
installation:

```powershell
md2pdf --version
```

It prints `md2pdf` followed by the version.

#### The Explorer menu

The MSI adds an entry, "Convert to PDF with md2pdf", to the menu Explorer
shows on a right click on a `.md` or `.markdown` file. It converts that file
and writes the PDF next to it, with the same name. A console window shows
md2pdf at work and closes when the PDF is written; if the conversion fails,
it stays open until a key is pressed, so that the messages can be read.
Several selected files are converted one after the other, each in its window.

On Windows 11 the entry is under "Show more options" (or Shift + right
click); on Windows 10 it is in the menu itself. It is added for the current
user or for all users, like the rest of the installation, whatever program
opens Markdown files, and without changing which one does. The portable zip
adds no menu.

The page "Explorer menu" of the installer has a box to tick, ticked at first,
and a field for the options md2pdf is run with from the menu, empty at first:
md2pdf's defaults. In a silent installation the same two choices are
properties on the command line:

```powershell
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn EXPLORERMENU=0
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn EXPLOREROPTIONS="--highlight-style breezedark --dot-auto-layout"
```

| Property | Value | Effect |
|---|---|---|
| `EXPLORERMENU` | `1` (default) or `0` | Add the menu entry, or not |
| `EXPLOREROPTIONS` | md2pdf options | Options of every conversion started from the menu |
| `EMOJIFONT` | `1` (default) or `0` | Install the colour emoji font (about 11 MB), or not |

The options are kept in the environment variable `MD2PDF_EXPLORER_OPTIONS`,
of the user or of the system according to the scope. To change them later,
change that variable in Windows' settings ("Edit environment variables"); to
have none, delete it. The variable is read when the menu is used, so no
reinstallation is needed, but Explorer may have to be restarted, or the
session reopened, before it sees the new value.

An upgrade keeps both choices: a menu that was declined stays out, and the
options stay what they were, changed by hand or not, unless the property is
given again. Uninstalling removes the menu entry and the variable.

A file whose name contains `%` may not be found: cmd.exe, which runs the
menu's command, reads `%name%` as a variable. Convert such a file from a
terminal.

Limits of the installer:

- The per-user and the all-users installations are two different products for
  Windows Installer. An upgrade replaces only an installation of the same
  scope. To change scope, uninstall first; otherwise both stay installed,
  with two entries on the `PATH`.
- Installing again an MSI of the same version, for instance one you rebuilt,
  does not replace the installed version, and may leave a second product
  registered. Uninstall first.
- An MSI of an older version than the installed one is refused with the
  message "A newer version of md2pdf is already installed."

#### The render cache

The last dialog of the installer is the [render cache](#the-render-cache): a
tick box, and, when it is ticked, the folder of the cache and how long an
entry lasts. Both fields may be left empty, which keeps md2pdf's defaults
(`%LOCALAPPDATA%\md2pdf\cache`, and 8 hours).

What the installer writes are the three environment variables md2pdf reads —
`MD2PDF_CACHE` (`1`, or `0` when the box is unticked), `MD2PDF_CACHE_DIR` and
`MD2PDF_CACHE_MAX_AGE` — in the environment of the user, or of the machine in
an all-users installation. They can be changed afterwards in Windows'
settings, or overridden per run with `--no-cache`, `--cache-dir` and
`--cache-max-age`. A silent installation takes the same three as public
properties:

```powershell
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn CACHEMENU=1 CACHEDIR="D:\cache" CACHEAGE=7d
msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn CACHEMENU=0
```

`CACHEMENU=0` writes `MD2PDF_CACHE=0`: the cache then stays off however
md2pdf is run, until it is switched back on in Windows' settings or in
another installation. An upgrade keeps whatever the previous installation
chose; leaving the three properties out of a silent installation writes
nothing at all, and md2pdf's defaults hold.

### Portable zip

Download `md2pdf-X.Y.Z-windows-x64.zip`, check it, and unpack it where you
like. Every entry of the zip is in a folder `md2pdf`, so this creates
`C:\Tools\md2pdf`:

```powershell
Expand-Archive md2pdf-X.Y.Z-windows-x64.zip -DestinationPath C:\Tools
C:\Tools\md2pdf\md2pdf.cmd --version
```

Run `md2pdf.cmd` by its path, or add `C:\Tools\md2pdf` to your `PATH` to type
`md2pdf`. Unpacking and running the zip writes no registry key and changes
no `PATH`; what md2pdf downloads on first use goes under
`%LOCALAPPDATA%\md2pdf` (see below). The folder can be anywhere, including a path with spaces or
accents.

In `cmd.exe`, an argument that contains `&` and is not quoted is split by
`cmd.exe` before md2pdf sees it. Quote such arguments: `md2pdf "a & b.md"`.
PowerShell is not concerned.

### Verify the download

Each release publishes `SHA256SUMS`, which lists the SHA-256 checksum of the
single-file `md2pdf`, the wheel, the source archive, the deb and rpm packages,
the zip, the MSI and the SBOM (not of `md2pdf-codesign.cer`, see below). In PowerShell, in the folder of the
download, print the checksum of your file and the line of `SHA256SUMS` for it:

```powershell
Get-FileHash .\md2pdf-X.Y.Z-windows-x64.msi -Algorithm SHA256
Select-String md2pdf-X.Y.Z-windows-x64.msi .\SHA256SUMS
```

The `Hash` of the first command and the hexadecimal string of the second
must be the same; `Get-FileHash` prints capitals, `SHA256SUMS` lowercase
letters, which makes no difference.

### The SBOM

Each release also publishes `md2pdf-X.Y.Z-sbom.cdx.json`, a
[CycloneDX](https://cyclonedx.org/) 1.6 inventory of what the Windows package
contains: Python, WeasyPrint, pandoc, graphviz, the DejaVu fonts, and every
wheel and MSYS2 package behind them, each with its version, its SHA-256 and
its licence. The project itself is identified as
`pkg:github/rcoscali/md2pdf@vX.Y.Z` — not `pkg:pypi/md2pdf`, which is a
different project.

It is generated from `packaging/windows/components.json`, the same pins the
package is built from, so the inventory cannot drift from the contents. The
single file, the deb and the rpm embed nothing: their dependencies are the
system's, and the package manager declares them.

The checksum shows that the file is the one published. The signature of the
MSI shows who published it:

```powershell
Get-AuthenticodeSignature .\md2pdf-X.Y.Z-windows-x64.msi | Format-List Status, StatusMessage, SignerCertificate
```

`Status` is one of:

- `NotSigned`: the MSI is not signed. This is the case while no signing
  service or certificate is configured for the release. Windows then shows
  "Unknown publisher" when you run it, and SmartScreen may warn that
  "Windows protected your PC" (choose "More info", then "Run anyway", after
  checking the checksum). The zip is not signed in any case; SmartScreen can
  also warn about a freshly released signed file that has no reputation yet.
- `Valid`: the signature is intact and its certificate is trusted on this
  workstation.
- `UnknownError`, with a message that the certificate chain ends in a root
  that is not trusted: the MSI is signed with the maintainer's own
  certificate, which Windows does not trust by default.

The maintainer's own certificate is self-signed. A signature made with it
proves that the MSI was not altered and was signed by the holder of that
certificate's key, but only on workstations where the certificate has been
installed in the `Root` and `TrustedPublisher` stores. Everywhere else
Windows still reports an unknown publisher and SmartScreen still warns.

The SHA-256 fingerprint of the maintainer's certificate, the value to compare
a downloaded `md2pdf-codesign.cer` with (the SHA-256 of that file, as 64
hexadecimal digits; letter case does not matter):

```text
8278d3ec5e799507350a87fa17a8bb5c49d76b4a9128bf1ad6b72b58fdec4337
```

It is a self-signed code-signing certificate (`CN=Rémi COHEN SCALI,
O=md2pdf`, RSA 4096), valid from 2026-12-05 to 2029-12-04.

When the release carries `md2pdf-codesign.cer`, the maintainer's public
certificate, you can trust it on a workstation:

1. Download `md2pdf-codesign.cer` from the release page and check that it is
   the genuine one: print its SHA-256 and compare it, digit for digit, with
   the fingerprint above.

   ```powershell
   Get-FileHash .\md2pdf-codesign.cer -Algorithm SHA256
   ```

   This README and the release are both served by GitHub, so this check
   shows that the file matches the README, not that both are the
   maintainer's. If you need an independent confirmation, obtain the
   fingerprint from the maintainer directly. `openssl x509 -fingerprint
   -sha256` prints the same value in capitals with a colon between bytes
   (`65:97:...`); remove the colons to compare it with `Get-FileHash`.

2. In PowerShell started as administrator, import it into the machine's
   `Root` and `TrustedPublisher` stores (use `Cert:\CurrentUser` instead of
   `Cert:\LocalMachine`, without administrator rights, to trust it for
   your account only):

   ```powershell
   Import-Certificate -FilePath .\md2pdf-codesign.cer -CertStoreLocation Cert:\LocalMachine\Root
   Import-Certificate -FilePath .\md2pdf-codesign.cer -CertStoreLocation Cert:\LocalMachine\TrustedPublisher
   ```

   Windows asks for a confirmation before it adds a certificate to the
   `Root` store of the current user.

3. Check that the MSI is signed by it: `Status` is now `Valid` and the
   thumbprint of the signer is the certificate's.

   ```powershell
   $sig = Get-AuthenticodeSignature .\md2pdf-X.Y.Z-windows-x64.msi
   $sig.Status
   $sig.SignerCertificate.Thumbprint -eq (Get-PfxCertificate .\md2pdf-codesign.cer).Thumbprint
   ```

   The first command prints `Valid` and the second `True`.

On a managed fleet, deploy the same certificate to the "Trusted Root
Certification Authorities" and "Trusted Publishers" stores with a Group
Policy (Public Key Policies) or an Intune trusted-certificate profile,
rather than workstation by workstation. Trust it only if you trust its
holder: a certificate in the `Root` store is trusted as a certification
authority.

### What the package contains

The versions are those pinned in `packaging/windows/components.json`; the
file `VERSIONS.txt` of the package lists them with the address of the
archive they come from.

| Component | Version | Used for | Licence |
|---|---|---|---|
| md2pdf | the release | the program itself (`md2pdf.py`, the same file as the single-file asset) | MIT |
| Python (embeddable distribution) | 3.12.10 | runs md2pdf | PSF-2.0 |
| WeasyPrint | 67.0 | HTML to PDF (a `weasyprint.exe` the build makes from the pinned sources, so that it does not unpack itself on every run) | BSD-3-Clause |
| pandoc | 3.14 | Markdown to HTML | GPL-2.0-or-later |
| Graphviz | 16.1.2 | `dot` blocks, trees, diagrams | EPL-2.0 |
| DejaVu fonts | 2.37 | the typeface of the PDF (Sans and Sans Mono, regular, bold, oblique, bold oblique) | Bitstream Vera and Arev Fonts licences |
| Noto Color Emoji | 2.051 | colour emoji, so that a document renders the same here as on Linux (optional at installation) | OFL-1.1 |
| fontTools | 4.69.1 | `--ascii-art-font` | MIT |
| Pillow | 13.0.0 | warning about images wider than the page | MIT-CMU |

Graphviz and WeasyPrint carry libraries of other projects (Cairo, Pango,
GLib, FreeType and others); their licences, and where the source code of the
GPL and LGPL programs is published, are in the `licenses` folder of the
package, starting with `licenses\README.txt`.

The package's own copies of pandoc, Graphviz and WeasyPrint take precedence
over any installed on the workstation, and over a `pandoc.exe` or `dot.exe`
in the folder being converted: md2pdf runs `pandoc\pandoc.exe`,
`graphviz\bin\dot.exe` and `graphviz\bin\unflatten.exe` by their full
paths, and gives pandoc `weasyprint\weasyprint.exe` by its full path as the
PDF engine. For the programs pandoc
starts itself, it also puts `pandoc` and `graphviz\bin` first on the `PATH`
of its own process, and only of that process. If the package's `pandoc.exe`
or `weasyprint.exe` is missing, md2pdf stops and says the installation is
damaged; reinstall md2pdf.

Emoji come from a font md2pdf carries, Noto Color Emoji, and the installer
lets you decline it (see *Emoji* below). The DejaVu fonts set the body text
and the code blocks. The text inside
Graphviz diagrams and trees is drawn by Graphviz, with whatever font it finds
on the workstation for the name the diagram asks for (`DejaVu Sans` for
trees, which Windows does not have); which font that turns out to be has not
been verified yet.

### What it does not contain

These features need software that is not in the package. Without it, the
Mermaid and PlantUML blocks stay as code and the formulas stay as TeX, and
the rest of the document is converted. What md2pdf downloads when it first uses them goes under
`%LOCALAPPDATA%\md2pdf`, for the user who runs md2pdf, so it needs network
access once.

- Mermaid diagrams: Node.js 18.19 or later with npm, for instance
  `winget install OpenJS.NodeJS.LTS`. mermaid-cli is installed on first use.
  It draws with the Chrome or Edge installed on the workstation; without
  one, it downloads its own Chromium (about 170 MB).
- Math formulas with MathJax (the default of `--math`): Node.js 18.19 or
  later with npm, as above. MathJax is installed on first use.
- PlantUML diagrams: a Java runtime, `java` on the `PATH`, for instance
  `winget install EclipseAdoptium.Temurin.21.JRE`. The PlantUML jar is
  downloaded on first use.
- `--math latex`: `latex` and `dvisvgm` on the `PATH`, for instance from
  MiKTeX (`winget install MiKTeX.MiKTeX`). Without them, a formula that
  `--math latex` cannot typeset is rendered with MathJax instead.

### Upgrade and uninstall

- WinGet, once the package is available (see above): `winget upgrade
  rcoscali.md2pdf`, and `winget uninstall rcoscali.md2pdf`.
- MSI: run the MSI of the newer version, interactively or with
  `msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn` (add `ALLUSERS=1` for an
  all-users installation). It replaces the installed version, provided it is
  of the same scope and of a different version, and keeps the `PATH` entry
  single. To uninstall, use "Installed apps" in Windows Settings, or, with
  the MSI of the installed version, `msiexec /x md2pdf-X.Y.Z-windows-x64.msi /qn`
  (from an administrator prompt for an all-users installation). The
  installation directory, its `PATH` entry, the Explorer menu entry and its
  options variable are removed.
- Zip: delete the folder, and unpack the newer zip in its place.

Uninstalling does not remove `%LOCALAPPDATA%\md2pdf`, where md2pdf stored
mermaid-cli, MathJax and the PlantUML jar when it first used them. Delete it
by hand if you no longer need it. If Mermaid found no Chrome or Edge,
puppeteer also downloaded its own Chromium, into puppeteer's default cache
directory, which md2pdf does not set and which is not under that folder. After an all-users installation, each user
who ran md2pdf has such a folder in their own profile.

### Without the package

md2pdf also runs on Windows with the single-file `md2pdf` asset (run it with
`python md2pdf`) or the wheel, with Python, pandoc and, for diagrams,
graphviz on the `PATH` (for instance `choco install pandoc graphviz`).
WeasyPrint needs the Pango libraries, which MSYS2 provides:

```powershell
C:\msys64\usr\bin\pacman.exe -S mingw-w64-x86_64-pango
$env:WEASYPRINT_DLL_DIRECTORIES = "C:\msys64\mingw64\bin"
```

What md2pdf installs on first use goes under `%LOCALAPPDATA%\md2pdf`; here
that includes the WeasyPrint virtual environment. Mermaid uses the installed
Chrome or Edge. The DejaVu fonts of the stylesheet are usually absent, so the
PDF is set in Arial and a system monospace font unless you install them. The
deb/rpm packages, `install.sh` and the shell completions are for POSIX
systems.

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

The packages install two man pages: `man md2pdf` for the command line and
`man 7 md2pdf` for the Markdown md2pdf understands. They are written in
[`docs/man/`](docs/man/); `packaging/build-man.sh` compiles them, and
`man -l packaging/build/man/md2pdf.1.gz` reads the result without installing
anything.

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
| `--syntax-definition FILE` | | KDE syntax definition (XML) of a language pandoc does not know; repeatable (see [Syntax highlighting](#syntax-highlighting)) |
| `--no-syntax-dir` | | Do not load the definitions of the syntax directory (see [Syntax highlighting](#syntax-highlighting)) |
| `--math ENGINE` | `mathjax` | Formula renderer: `mathjax`, `latex` (falls back to `mathjax`) or `none` (TeX source) |
| `--pdf-engine ENGINE` | `weasyprint` (pinned) | pandoc PDF engine, or a path to another weasyprint |
| `--no-page-numbers` | off | Drop the "page N / total" footer and the running head |
| `--toc-depth N` | 3 | Depth of the table of contents; 0 leaves it out |
| `--no-toc` | off | No table of contents (same as `--toc-depth 0`) |
| `--toc-leaders` | off | Dotted leaders and a right-aligned page number on each table-of-contents entry (see [Report documents](#report-documents)) |
| `--toc-page` | off | Give the table of contents pages of its own (see [Report documents](#report-documents)) |
| `--number-sections` | off | Number the headings, `1`, `1.1`, … (see [Report documents](#report-documents)) |
| `--css FILE` | | Stylesheet applied after the built-in one; repeatable (see [Report documents](#report-documents)) |
| `--bookmarks-depth N` | 6 | Deepest heading level bookmarked in the PDF outline; 0 writes none (see [Bookmarks and history](#bookmarks-and-history)) |
| `--check-bookmarks` | off | Fail if the outline of the PDF is not the headings of the document |
| `--history` | off | Append the amendments of the document, read from git (see [Bookmarks and history](#bookmarks-and-history)) |
| `--history-path PATH` | the input file | A file or directory that makes the document; repeatable |
| `--history-unit UNIT` | `merge` | `merge`: a merge or pull request, or a commit made on the main line; `commit`: every commit |
| `--history-tags PATTERN` | | Group the amendments by the tags matching this git pattern, e.g. `'v*'` |
| `--history-trailer KEY` | `Doc-Change` | Commit trailer `KEY: <document id>: <text>` that words an amendment |
| `--history-id ID` | path of the first source | The document id that trailers name |
| `--history-ignore-line REGEX` | | A changed line that does not make an amendment (a version stamp); repeatable |
| `--history-title TEXT` | `History` | Heading of the section |
| `--history-extra FILE.json` | | Lines computed by another tool, printed under a version |
| `--history-json FILE` | | Write the history as JSON (`-`: standard output) and stop, without converting |
| `--no-title` | off | Do not print the title block at the top of the document; the PDF properties keep the title declared in the YAML frontmatter (falling back to the first `# ` heading, then the file name) |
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

### In lists and block quotes

A block under a list item or after a `> ` is rendered like any other, at any
depth: a diagram, a tree or box art, a table, a highlighted block. The image
takes the place of the block, indented with its item or quote:

    1. Visualise the pipeline:

       ```dot
       digraph { rankdir=LR; md -> pandoc -> pdf; }
       ```

    > ```mermaid
    > flowchart LR
    >     A --> B --> C
    > ```

A fence inside a longer fence stays as it is written, whatever the container.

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
for untagged code, the formulas rendered, the pandoc command with its
duration, and what the [render cache](#the-render-cache) was set to and what
it reused.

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
some shapes painted with a shared gradient). The outline of a note, which
PlantUML draws with arcs of radius 0, comes out straight, as the SVG
specification defines it, rather than bent over the text as WeasyPrint alone
would draw it.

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

### A language pandoc does not know

pandoc colours the languages of its own list (`pandoc
--list-highlight-languages`). For another one, give md2pdf a syntax
definition in the KDE format, the XML files Kate uses:

```
md2pdf --syntax-definition path/to/mylang.xml document.md
```

A block tagged with the name of the language, or with one of the names in the
`alternativeNames` of its definition, in lower case (```` ```mylang ````), is
then coloured with the chosen `--highlight-style`, like any other. Repeat the
option for several languages. md2pdf ships no definition of its own and does
not guess such a language for an untagged block.

The file must exist, or md2pdf stops before converting; a relative path is
read from the directory md2pdf is called in, not from the document's. A file
pandoc cannot read as a syntax definition makes the conversion fail with
pandoc's message. `--no-highlight` ignores the option.

### The syntax directory

A definition used often does not need the option: md2pdf gives pandoc every
`*.xml` file of its syntax directory, on each conversion.

| System | Directory |
|---|---|
| Linux, macOS | `${XDG_DATA_HOME:-~/.local/share}/md2pdf/syntax/` |
| Windows | `%LOCALAPPDATA%\md2pdf\syntax\` |

md2pdf does not create the directory; create it and copy the definitions
into it. Its sub-directories are not read. The environment variable
`MD2PDF_SYNTAX_DIR` names another directory, which then replaces this one,
and `--no-syntax-dir` ignores the directory for one conversion, as
`--no-highlight` does. The menu Explorer shows on Windows uses the directory
too.

The files are given in the order of their names, after those of
`--syntax-definition`: pandoc keeps the first definition of a language, so
the one named on the command line is used rather than the directory's.

md2pdf reads a directory of its own, not the one of Kate
(`~/.local/share/org.kde.syntax-highlighting/syntax/`), and pandoc reads
neither by itself. A file pandoc cannot read makes every conversion fail
with pandoc's message, which names the file, and a definition can replace
one of pandoc's own languages; a directory filled for an editor would bring
both without anybody asking. To use Kate's directory all the same, set
`MD2PDF_SYNTAX_DIR` to it.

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

## The render cache

Diagrams and formulas are the slow part of a conversion: Graphviz, Mermaid,
PlantUML and MathJax each start a program, and Mermaid starts a browser. The
same ones come back, too — a document rebuilt after a prose edit has the same
diagrams in it. md2pdf therefore keeps every image it renders in a cache on
disk and reads it back the next time, which roughly halves the time a rebuild
takes.

| What | Where |
|---|---|
| Linux, macOS | `${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache/` |
| Windows | `%LOCALAPPDATA%\md2pdf\cache\` |

The directory holds one sub-directory per kind of image (`dot`, `mermaid`,
`plantuml`, `mathjax`), and its files are named after everything that can
change what is drawn: the source of the block, the options it is rendered
with, and the version of the renderer. A newer Graphviz or a different DPI
therefore never reads an image drawn by the old one, and nothing needs
clearing by hand after an upgrade.

An entry is swept once it has not been written for 8 hours: rebuilding the
same document on the next working day draws its diagrams again, once, and
the cache of a machine that no longer converts anything does not grow for
ever. The sweep runs in the background, at the start of a conversion, so it
costs no time; it never delays the conversion, and it only ever deletes what
that conversion will not read again.

Three environment variables configure it. The options of the same name do the
same thing for one run, and the environment wins over them: a value the
installer or a shell profile set is not overridden by an option that was not
given.

| Variable | What it does |
|---|---|
| `MD2PDF_CACHE` | `0`, `off`, `no`, `false`, `none` or `disabled` turns the cache off; anything else leaves it on |
| `MD2PDF_CACHE_DIR` | The directory of the cache, instead of the default above |
| `MD2PDF_CACHE_MAX_AGE` | How long an entry stays useful: `900`, `90s`, `45m`, `8h`, `7d`; `0` keeps entries for ever |

```sh
md2pdf --no-cache report.md          # draw everything again, write nothing
md2pdf --cache-dir /tmp/c report.md  # a cache of its own, e.g. on a tmpfs
MD2PDF_CACHE_MAX_AGE=7d md2pdf report.md
```

The cache is only ever a copy of something md2pdf can draw again: deleting
the directory by hand, or emptying it, costs one slower conversion and
nothing else. `--verbose` prints where the cache is, how long it keeps an
entry, and what was reused:

```
md2pdf: render cache /home/me/.local/share/md2pdf/cache (8h)
md2pdf: render cache reused: dot 4 reused/0 rendered, mermaid 1 reused/0 rendered
```

## Emoji

Emoji render in colour, and the same way wherever md2pdf runs. They do not
have to be typed: pandoc's shortcodes work too, so `:rocket:` comes out as
🚀.

Getting there took carrying a font. Asking the machine for an emoji font
gives a different document on each platform, because the formats differ and
WeasyPrint reads only one of them: Debian ships Noto Color Emoji as CBDT
bitmaps, which WeasyPrint writes into the PDF as images, while Fedora ships
`Noto-COLRv1.ttf` and Windows has Segoe UI Emoji -- COLR fonts, whose
coloured layers WeasyPrint does not compose, so it draws only their
monochrome outline. md2pdf therefore ships its own pinned copy of Noto Color
Emoji and names it in the stylesheet, under its own directory so that it
never competes with the font the system installs.

On Windows the font is optional: it adds about 11 MB, the installer asks,
and `EMOJIFONT=0` declines it in a silent installation. Declining costs the
colour, nothing else -- md2pdf falls back to the font Windows provides and
keeps converting. The same is true anywhere the file is missing: a pip
install, the single-file asset, or a copy you deleted from the zip.

Two details follow from a font nobody measured before. An emoji is wider
than a letter -- Noto Color Emoji advances 1.25 em where DejaVu Sans gives a
lowercase letter 0.61 -- so md2pdf measures it that way when it decides
whether a table fits the page; measured as a letter, a row of emoji ran off
the right margin with nothing in the document to show for it. On the fixed
advance of an ASCII drawing it covers two cells. The pieces of one emoji are
counted once, so a flag, a skin tone and a family each measure as the single
glyph they draw, and md2pdf never cuts a word between an emoji and its
modifier. A drawing holding an emoji is set as text rather than as a vector
image, which is the one rendering that cannot carry the font.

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

## Report documents

A specification, a design note or a test report has a shape of its own: a
cover, a header and footer of its own, numbered headings, and a table of
contents whose entries lead the eye to a page number. Four options cover that
without giving up md2pdf's diagram and syntax-highlighting pipeline.

```sh
md2pdf spec.md spec.pdf --no-title --number-sections \
  --toc-leaders --toc-page --css house-style.css
```

`--css FILE` adds a stylesheet after the built-in one, so its rules win at
equal specificity. Repeat it to stack several sheets; the last one named wins.
The path is resolved from where you run md2pdf, not from the document's
directory, and a missing file prints `Warning: stylesheet not found: ...,
ignored.` rather than failing the conversion.

`--number-sections` makes pandoc number the headings in the body and in the
table of contents. Do not combine it with a document whose headings already
carry a number in their text, or the number appears twice.

`--toc-leaders` draws the table of contents as a printed report does: each
entry is followed by a dotted leader running to a right-aligned page number.
The numbers come from `target-counter`, so they are right without a second
pass over the document. `--toc-page` puts the table of contents on pages of
its own, so the body starts on a fresh page.

### A house style

`--css` is where a project states its page setup. Every margin box of the
built-in sheet can be overridden, including the running head and the folio:

```css
@page {
  size: A4;
  margin: 25mm 20mm 20mm;
  @top-left   { content: "ACME — Technical Specification"; font-size: 8pt; color: #555; }
  @bottom-right { content: "Page " counter(page) "/" counter(pages); font-size: 8pt; }
}
```

Setting `content: none` on `@top-left` or `@bottom-right` removes the built-in
running head and folio. A full-bleed cover is a named page:

```css
@page cover { margin: 0; @top-left { content: none; } @bottom-right { content: none; } }
.cover { page: cover; width: 210mm; height: 297mm; break-after: page; }
```

with the cover written as HTML in the document, starting every line in column
one — pandoc escapes any line indented by four spaces or more and prints it as
text. [`example/example-customlayout.md`](example/example-customlayout.md) is a
worked example of the whole recipe, with its stylesheet
([`example/example-customlayout.css`](example/example-customlayout.css)) and its
raw HTML cover commented element by element:

```sh
md2pdf example/example-customlayout.md example/example-customlayout.pdf \
  --no-title --toc-depth 0 --css example/example-customlayout.css
```

All four options are off by default: an existing document converts exactly as
it did before.

## Bookmarks and history

The outline of the PDF has one entry per heading, at the heading's level and
with its text: the title once, the table of contents too, every level whatever
`--toc-depth` is (`--bookmarks-depth N` limits it, `0` writes none).
`--check-bookmarks` reads the outline back from the PDF and fails, with a
diff, when it is not the headings of the document, which is how a stylesheet
that drops or renames a bookmark gets noticed.

`--history` appends the amendments of the document, read from git at the time
of the conversion; the Markdown file is not modified.

```sh
md2pdf --history --history-tags 'v*' --history-ignore-line '^\*\*Version ' guide.md
```

An amendment is what reached the main line in one step: a merge or pull
request with its commits, or a commit made on the main line. Each one shows
its date, the title of the request (or a `Doc-Change: <document id>: <text>`
commit trailer when the title is about something else), the headings above
the lines it changed, and its authors. `--history-tags` groups them by
release; `--history-json` gives the same data to a tool that lays out its own
revision table. A shallow clone is refused, since its history is truncated.
The manual's *Bookmarks and history* page has the details.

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

[`example/example-customlayout.pdf`](example/example-customlayout.pdf) is
a second, shorter document: the report layout built with `--no-title --css`
rather than the default one. See [A house style](#a-house-style).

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

The Windows package is built by `pwsh packaging/windows/build.ps1 -OutDir dist`
and tested by `pwsh packaging/windows/smoke-test.ps1 -Dist dist` (PowerShell 7
on Windows; the smoke test needs administrator rights). The `windows-package`
job of CI runs both on every push to `main` and every pull request, unless
the change touches only `README.md`, `CHANGELOG.md` or `RELEASE.md`, and keeps
the zip and the MSI as a workflow artifact for 7 days. [packaging/windows/README.md](packaging/windows/README.md) describes
the scripts, the pinned components and the MSI.

The release procedure is described in [RELEASE.md](RELEASE.md).

## License

The software is [MIT](LICENSE) © Rémi Cohen-Scali.

The documentation — this README and everything under `docs/` — is
[CC BY-SA 4.0](LICENSE-docs), the same author and year.
