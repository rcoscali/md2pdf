# Windows packaging: zip, MSI and WinGet

Date: 2026-12-05. Status: approved by the maintainer (approach A; dual-scope MSI).

## Intent

md2pdf must install on Windows like ordinary software, so that it can be
deployed to Windows workstations whether or not Python is installed on them.
Today there is no Windows package: the README tells Windows users to install
Python, pandoc and MSYS2's Pango themselves, and WeasyPrint is downloaded on
first use.

Requested by the maintainer:

- a self-contained package ("paquet autonome");
- three deliverables: a zip, an MSI, and a WinGet package;
- works on workstations without Python, and also on those that have one;
- precise documentation of all of it.

## Goals

1. A plain Markdown document, with `dot` blocks and ASCII trees, converts to
   PDF on a bare Windows x64 workstation with no network access, straight
   after installing the MSI or unpacking the zip.
2. The PDF uses the DejaVu fonts, as on Linux.
3. Zip and MSI are built, tested on a real Windows runner and published by
   the existing tag-driven release, next to the current assets.
4. `winget install rcoscali.md2pdf` installs the MSI.
5. The documentation states exactly what is in the package (with versions),
   what is not, how to install, upgrade, uninstall and deploy silently, how
   to build the package, and how to release it.

## Non-goals

- Embedding Node.js, mermaid-cli, MathJax, Java or PlantUML. As today: used
  if `node`/`npm`/`java` are on the workstation, installed on first use under
  `%LOCALAPPDATA%\md2pdf`; otherwise the blocks stay as code. (Agreed.)
- Embedding LaTeX for `--math latex`.
- ARM64 or 32-bit builds.
- Buying or obtaining a code-signing certificate. The release only gains
  an optional signing step (below); the MSI is unsigned until the maintainer
  sets it up.
- Chocolatey, Scoop or Microsoft Store packages.
- Shell completions for PowerShell.

## Anti-goals

- The package must not use, modify or depend on a Python already installed
  on the workstation, nor register its own Python (no registry keys, no
  `py` launcher entry, `python.exe` not on the `PATH`).
- The package must not put `pandoc`, `dot` or `weasyprint` on the system
  `PATH`: only `md2pdf` becomes visible. A workstation's own pandoc must keep
  working unchanged for other uses.
- The Linux behaviour and the single-file `md2pdf` asset must not change.
- No download at install time or at first run for the embedded features.

## Constraints

- `src/md2pdf/cli.py` stays one file, shipped as-is on every platform, with
  no third-party import required.
- WeasyPrint stays pinned to `WEASYPRINT_VERSION` (67.0); the embedded one
  must report that version or the build fails.
- The release is driven by a `v*` tag (`.github/workflows/release.yml`).
- Third-party licences (pandoc GPL-2+, Graphviz EPL-2.0, WeasyPrint BSD,
  Python PSF, DejaVu) must be shipped with the package.
- WinGet's community repository needs a public, immutable installer URL and
  its SHA-256: the GitHub release asset.

## Approaches

**A. Official embeddable Python + launcher — chosen.** The package holds
python.org's embeddable distribution, `cli.py` unchanged, the official
`weasyprint.exe`, `pandoc.exe`, Graphviz, the fonts, and `md2pdf.cmd`, which
runs the embedded Python. MSI built with WiX on a `windows-latest` job.
`cli.py` stays the same single file; nothing is frozen; the content is
readable and easy to debug. Cost: the launcher is a `.cmd`, so the zip cannot
be a WinGet "portable" package (WinGet uses the MSI, so this does not matter).

**B. PyInstaller.** `cli.py` frozen into `md2pdf.exe`. A real `.exe`, no
visible Python. Rejected: one more build tool, frequent antivirus false
positives, and the code paths that re-run Python (`sys.executable`, venv
fallback) break once frozen.

**C. As A, MSI built on Linux with `wixl`.** Keeps the release on one Ubuntu
job. Rejected: `wixl` covers only part of WiX and nothing would be tested on
a real Windows before publication.

Enabling fact for all three: WeasyPrint publishes an official Windows
executable for 67.0 (`weasyprint-windows.zip`, Pango included), and pandoc an
official Windows zip, so neither MSYS2 nor a first-use venv is needed.

The maintainer chose A ("oui pars sur A").

## Design

### Package layout

The same tree is zipped and packed into the MSI:

```
md2pdf\
  md2pdf.cmd            launcher, the only thing on PATH
  md2pdf.py             src/md2pdf/cli.py, unchanged
  python\               python.org embeddable distribution, x64
  weasyprint\           content of weasyprint-windows.zip (67.0)
  pandoc\               pandoc.exe
  graphviz\             official Graphviz Windows build (bin\dot.exe, …)
  fonts\                DejaVu Sans, Sans Mono (+ bold/oblique)
  licenses\             one file per embedded component
  README.md  CHANGELOG.md  LICENSE
  VERSIONS.txt          name, version, source URL of each component
```

`md2pdf.cmd` sets `MD2PDF_BUNDLE` to its own directory and runs
`python\python.exe md2pdf.py` with all arguments, returning its exit code.

### Changes to `cli.py`

Small, and inert unless `MD2PDF_BUNDLE` is set:

1. At start-up, if `MD2PDF_BUNDLE` is set, prepend `<bundle>\pandoc` and
   `<bundle>\graphviz\bin` to the process `PATH`. Every existing
   `shutil.which` / `subprocess.run(["pandoc", …])` call then finds the
   embedded tools with no further change, and the embedded versions win over
   any installed on the workstation (reproducible output).
2. `pinned_weasyprint()`: if the bundle holds a `weasyprint.exe` reporting
   `WEASYPRINT_VERSION`, return it. If `MD2PDF_BUNDLE` is set and that
   executable is missing or reports another version, stop with an error
   saying the installation is damaged and must be reinstalled. There is no
   fall-through to the venv logic inside a bundle: the embedded Python has
   neither `venv` nor pip, and a download would break the anti-goals. The
   venv logic is unchanged when `MD2PDF_BUNDLE` is unset.
3. Fonts: when the bundle has a `fonts` directory, add `@font-face` rules
   for the DejaVu families pointing at those files to the generated
   stylesheet, so WeasyPrint uses them without their being installed in
   Windows.
4. `--version` / verbose output names the bundle when one is in use.

### Build

`packaging/windows/build.ps1 [-OutDir dist]`:

- reads component versions, URLs and SHA-256 from one pin file,
  `packaging/windows/components.json`; downloads, verifies each checksum,
  fails on mismatch;
- assembles the tree above in a staging directory; writes `VERSIONS.txt`;
- checks that the embedded `weasyprint.exe --version` equals
  `WEASYPRINT_VERSION` from `cli.py`;
- produces `md2pdf-X.Y.Z-windows-x64.zip`;
- builds `md2pdf-X.Y.Z-windows-x64.msi` with WiX (installed as a .NET tool)
  from `packaging/windows/md2pdf.wxs`.

MSI scope, decided by the maintainer: per-user by default, with the option
to install for all users. By default it needs no administrator rights,
installs to `%LOCALAPPDATA%\Programs\md2pdf` and appends that directory to
the user's `PATH`. For all users (a choice in the installer's dialog, or
`ALLUSERS=1` on the `msiexec` command line, administrator rights required)
it installs to `%ProgramFiles%\md2pdf` and appends to the system `PATH`.
The WinGet manifest declares the default (user) scope. The smoke test
covers both scopes.

Other MSI properties: fixed `UpgradeCode`, major-upgrade
behaviour (a newer version replaces the older one, downgrades refused),
standard Add/Remove Programs entry, no custom actions, silent install with
`msiexec /i … /qn`. Version taken from `__version__`.

`packaging/windows/smoke-test.ps1`: installs the MSI silently, then, with a
`PATH` reduced to Windows' own directories plus the install directory,
converts `example/example.md` and checks that a PDF is produced, that it
embeds DejaVu, and that a `dot` block was rendered; repeats with the zip
unpacked to a temporary directory; uninstalls and checks that the install
directory and the `PATH` entry are gone.

### CI and release

- `ci.yml`: new job `windows-package` (windows-latest) running `build.ps1`
  then `smoke-test.ps1`, so packaging breakage shows up before a tag.
- `release.yml`: new job `windows` doing the same and uploading the zip and
  MSI as artifacts; the existing `release` job depends on it, downloads
  them into `dist/`, includes them in `SHA256SUMS` and in the GitHub release.
- New job `winget`, after `release`: runs `wingetcreate update
  rcoscali.md2pdf` with the new version and MSI URL and submits the PR to
  `microsoft/winget-pkgs`. It runs only when the secret `WINGET_TOKEN`
  exists, and its failure does not fail the release.

The first WinGet submission (creating the package with `wingetcreate new`)
is a one-time manual step by the maintainer, documented in `RELEASE.md`.
It can only happen after a first release has published the MSI, and its
acceptance depends on Microsoft's review. So this work is done when the
MSI and zip are released, the `winget` job exists and the procedure is
documented; goal 4 is reached by the maintainer afterwards, and the
`winget` job is first exercised at the following release.

Signing: the `windows` job has an optional step, between building and
smoke-testing the MSI, that signs it and verifies the signature. It runs
only when signing secrets exist. Two providers, decided by the maintainer
on 2026-12-05:

- Now: the maintainer's own self-signed code-signing certificate, stored
  as a PFX in the secrets `WINDOWS_SIGNING_PFX` (base64) and
  `WINDOWS_SIGNING_PFX_PASSWORD`; signed with `signtool`, SHA-256, with an
  RFC 3161 timestamp. Its public certificate is committed as
  `packaging/windows/md2pdf-codesign.cer` and published as a release asset,
  so that administrators can trust it on their workstations. Such a
  signature proves integrity and origin only where that certificate has
  been installed; elsewhere Windows still reports an unknown publisher.
- Later: SignPath Foundation (enrolment under way, pending their
  conditions). When `SIGNPATH_API_TOKEN` exists it takes precedence over
  the PFX.

`RELEASE.md` documents creating the certificate, the secrets, trusting the
certificate on a workstation, and the SignPath setup.

### Tests

- Unit tests (run on every platform, bundle simulated with a temporary
  directory and `monkeypatch`): PATH prepending, embedded-WeasyPrint
  selection, the error on a missing or mismatched embedded WeasyPrint,
  `@font-face` injection, and
  nothing changes when `MD2PDF_BUNDLE` is unset.
- The Windows smoke test above.

### Documentation

- `README.md`, section *Windows*, rewritten: installing with WinGet, with
  the MSI (interactive and silent, for deployment tools), with the zip;
  checksum verification; the SmartScreen warning for the unsigned MSI; what
  is embedded, with versions; what is not (Mermaid, MathJax, PlantUML,
  LaTeX) and how to enable each; where things are installed and where
  first-use downloads go; upgrade and uninstall; running without the
  package (today's instructions, kept as the alternative).
- `packaging/windows/README.md`: layout of the package, the pin file and
  how to bump a component, building and testing locally, the WiX source and
  what must never change (`UpgradeCode`), licences.
- `RELEASE.md`: the Windows assets, the one-time WinGet setup (first
  submission, creating the token and the secret), what the `winget` job
  does at each release and how to redo it by hand.
- `CHANGELOG.md`: entry for the release that introduces the packages.

## Calls made by the designer (not decided by the maintainer)

- x64 only; unsigned until the optional signing step is set up.
- A damaged bundle is a hard error, not a fallback to a venv.
- WinGet identifier `rcoscali.md2pdf`, community repository, MSI installer.
- Embedded tools reached by prepending to the process `PATH` rather than by
  rewriting each call site.
- Fonts delivered by `@font-face`, not installed into Windows.
- Embedded tools take precedence over the workstation's.
- `fonttools` and `Pillow` are added to the embedded Python so that
  `--ascii-art-font` and the oversized-image warning work as on Linux.
- A CI job builds the package on every push, not only at release.

## Left to the builder

- Exact Python, pandoc and Graphviz versions to pin (latest stable at build
  time; Python 3.12 or 3.13 embeddable).
- How the embeddable Python is configured to import `fonttools`/`Pillow`
  (`._pth` file).
- Whether Graphviz's text in `dot` output picks up DejaVu on Windows; if
  not, the simplest fix that keeps diagrams legible, documented.
- WiX file harvesting details and the `UpgradeCode` GUID (generated once).
- Checking that `rcoscali.md2pdf` is free in `winget-pkgs`.
