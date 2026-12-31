# The Windows package of md2pdf

This directory holds what builds the self-contained Windows x64 package of
md2pdf: a zip and an MSI with the same content. For installing and using the
package, see the [Windows section of the main README](../../README.md#windows).
This file is for whoever builds, changes or releases it. The procedure that
publishes it is in [RELEASE.md](../../RELEASE.md).

| File | Role |
|---|---|
| `build.ps1` | Downloads the pinned components, assembles the package tree, writes the zip and the MSI |
| `smoke-test.ps1` | Installs and uses the zip and the MSI, as a user would, and uninstalls them |
| `components.json` | The pins: version, URL, SHA-256 and licence of each embedded component |
| `md2pdf.cmd` | The launcher, the only program on the `PATH` |
| `explorer\convert.cmd` | What the Explorer menu runs: the launcher, on the file that was clicked |
| `md2pdf.wxs` | The WiX source of the MSI |
| `licenses\` | The licence texts committed to the repository and shipped in the package |

## The package tree

`build.ps1` assembles this tree in `<OutDir>\stage\md2pdf`. The zip holds it
as it is, every entry under `md2pdf/`; the MSI installs it as it is.

```text
md2pdf\
  md2pdf.cmd         launcher
  explorer\          convert.cmd, the command of the Explorer menu
  md2pdf.py          a copy of the checked-out src\md2pdf\cli.py, which build.ps1 verifies by hash
  README.md  CHANGELOG.md  LICENSE  LICENSE-docs
  VERSIONS.txt       name, version and download address of md2pdf and of each component
  python\            python.org embeddable distribution; fontTools and Pillow unpacked in Lib\site-packages
  weasyprint\        weasyprint.exe and _internal\, its DLLs and its Python packages
  pandoc\            pandoc.exe
  graphviz\          bin\ (dot.exe, its DLLs and plugin configuration) and share\
  fonts\             the eight DejaVu Sans and DejaVu Sans Mono faces
  licenses\          packaging\windows\licenses\*.txt, and one <component>.txt per component
```

The embeddable Python ignores `PYTHONPATH` and reads only its `python312._pth`
file, so `build.ps1` inserts the line `Lib\site-packages` after the `.` line of
that file; this is how `fontTools` and `PIL` are found.

The text files of the package (`md2pdf.py`, `README.md`, `CHANGELOG.md`,
`LICENSE`, `LICENSE-docs`, the licence texts) are copied from the checkout as
they are. For
them to equal the repository's files, build from a checkout made with
`core.autocrlf=false`: Git for Windows defaults to `true`, which checks them
out with CRLF line endings. Both CI jobs that build the package run
`git config --global core.autocrlf false` before their checkout. Locally,
clone with `git clone -c core.autocrlf=false https://github.com/rcoscali/md2pdf.git`.

The fonts of the package reach the body text and the code blocks through
`@font-face`. Text inside Graphviz diagrams and trees is not: `dot.exe` draws
it into a PNG with whatever font it resolves on the workstation (trees ask
for `DejaVu Sans`, which Windows does not have). Which font that is has not
been verified yet; it is an open point.

## How the launcher works

`md2pdf.cmd` runs `python\python.exe -B -X utf8 md2pdf.py` with all its
arguments and returns its exit code. Before that it:

- sets `MD2PDF_BUNDLE` to its own directory, without the trailing backslash.
  When this variable is set, `md2pdf.py` takes the package's own tools: it
  runs `pandoc\pandoc.exe`, and `graphviz\bin\dot.exe` and `unflatten.exe`
  when present, by their full paths (Windows looks for a program in the
  current directory before the `PATH`, so a `pandoc.exe` in the folder being
  converted would otherwise win); it also puts `pandoc` and `graphviz\bin`
  first on the `PATH` of its process, for the programs pandoc starts itself;
  it runs `weasyprint\weasyprint.exe` instead of building a WeasyPrint
  virtual environment, and declares the fonts of `fonts\` with `@font-face`
  rules. If `MD2PDF_BUNDLE` names something that is not a directory, or if
  `pandoc\pandoc.exe` or `weasyprint\weasyprint.exe` is missing, or the
  latter does not report version `WEASYPRINT_VERSION`, md2pdf stops with an
  error saying the installation is damaged. Without `graphviz\bin\dot.exe`
  it uses a `dot` found on the `PATH`, as it does without a package. Setting
  the variable by hand on any other layout of the same names has the same
  effect;
- sets `PYTHONUTF8=1`, passes `-X utf8` to Python, and empties `PYTHONHOME`
  and `PYTHONPATH`, so that the embedded Python runs in UTF-8 mode and never
  uses the settings of another Python;
- runs with `-B`, so that Python writes no `__pycache__` into the package
  directory: an MSI uninstallation would leave those files behind.

All of this happens inside `setlocal`: nothing leaks into the caller's
environment.

The directory of the launcher is read in a subroutine (`call :set_bundle`).
When cmd.exe runs a launcher invoked quoted through the `PATH`
(`"md2pdf" file.md`), `%~dp0` is wrong in the body of the file; evaluated in a
subroutine it is right. The file keeps its CRLF line endings, because
cmd.exe can miss labels in a file that has only LF.

An unquoted argument containing `&` is split by cmd.exe before the launcher
sees it. This cannot be fixed in a `.cmd` file; the user must quote such
arguments.

## The Explorer menu

The MSI registers the verb `md2pdf`, shown as "Convert to PDF with md2pdf",
under `Software\Classes\SystemFileAssociations\.md\shell` and the same key
for `.markdown`, in `HKCU` for a per-user installation and in `HKLM` for a
per-machine one (`HKMU` in the source). A verb on `SystemFileAssociations`
shows whatever program is associated with the extension, and associates
nothing. Its command is:

```text
"<System32>\cmd.exe" /d /c ""<install directory>\explorer\convert.cmd" "%1""
```

Explorer replaces `%1` and gives the string to `CreateProcess`. cmd.exe is
named in full, and the two quoted paths stand between one more pair of
quotes: with `/c`, cmd.exe removes that outer pair and reads the rest as
written, so a path with spaces or `&` stays one argument. A path with `%` is
not safe: cmd.exe expands `%name%`. This is a classic verb; the menu of
Windows 11 shows it under "Show more options" only. An entry in that menu
itself needs a shell extension in a signed package with an identity, which
this package does not have.

`explorer\convert.cmd` finds the package directory as the parent of its own
(read in a subroutine, like the launcher's), then runs
`md2pdf.cmd %MD2PDF_EXPLORER_OPTIONS% "<file>"`: with no output argument,
md2pdf writes the PDF next to the file. It returns md2pdf's exit code; when
that is not 0 it first prints a line and waits for a key, so that the window
Explorer opened does not close on the error. With its input closed or
redirected from `NUL`, as in the smoke test, that wait ends at once. It is in
a subdirectory because the directory of `md2pdf.cmd` is on the `PATH` and
must expose one program only.

Two public properties drive it, from the installer's "Explorer menu" page or
from the `msiexec` command line: `EXPLORERMENU` (`1` or `0`) and
`EXPLOREROPTIONS`. How the MSI handles them:

- `EXPLORERMENU = "1"` installs the component with the two verbs; any other
  value, or none, installs instead a marker, the value `ExplorerMenu` = `0`
  of `Software\md2pdf` in the hive of the scope.
- A non-empty `EXPLOREROPTIONS` installs an `Environment` element that sets
  `MD2PDF_EXPLORER_OPTIONS` to it, in the user's environment or the system's
  by scope, with the same two conditions as the `PATH`.
- Four registry searches read the marker and the variable back, in both
  hives, into properties of their own: `AppSearch` would overwrite a value
  given on the command line if it wrote to the public ones. Three property
  assignments (`SetProperty`) then give `EXPLOREROPTIONS` the value found,
  the user's first, and `EXPLORERMENU` the value `1` unless the marker was
  found. None replaces a value given to `msiexec`. This is what makes an
  upgrade keep the choices: `AppSearch` runs before the older version is
  removed.
- The assignments run once (`Sequence="first"`): before the dialogs, which
  therefore show the remembered values, or in the execute sequence of a
  silent installation. The dialog sets `EXPLORERMENUDLG` when it is answered,
  and no assignment runs after that: an unticked box and an emptied field are
  answers. The tick box removes `EXPLORERMENU` when unticked, which is why
  the property has no default in the Property table and the default is an
  assignment.
- The three properties and the four search properties are secure, so that
  they reach the elevated part of an all-users installation.

## The optional emoji font

`fonts\NotoColorEmoji.ttf` is the one file of the package a user may decline.
It is 11 MB, and md2pdf renders without it, so `EmojiFontDlg` asks and
`EMOJIFONT` (1 by default, 0 to decline) carries the answer to the install
level of the `EmojiFont` feature -- through `Level`, not a custom action. The
`Main` feature excludes that one path from its harvesting glob, which is why
the glob has an `Exclude`.

Unlike the Explorer menu and the cache, the answer is NOT searched for again
at the next installation. A major upgrade is an uninstall and a reinstall, so
the dialog asks once more with the box ticked; a user who still does not want
the font unticks it again. Offering it through "Change" in Add/Remove
Programs instead would mean dropping `ARPNOMODIFY` and reworking the
maintenance dialog flow for every installation, which is a larger change than
this font warrants.

Without the file md2pdf falls back to the font Windows provides. Emoji are
then drawn in black and white: Segoe UI Emoji is a COLR font, and WeasyPrint
composes none of its coloured layers. Scenario 3c of `smoke-test.ps1` covers
that path, because an untested supported state is one that breaks.

## components.json and the bump of a component

`components.json` pins each embedded component: `python`, `weasyprint`,
`pandoc`, `graphviz`, `dejavu-fonts`, `noto-emoji`, `fonttools` and `pillow`. Each
entry has
`version`, `url` (exact, never "latest"; it must contain the version),
`sha256` of the file at that URL, `license` (SPDX expression) and
`license_files`, the paths of its licence files inside the downloaded archive.
Graphviz's archive holds no licence, so its entry has `license_url` and
`license_sha256` instead, pointing at the `LICENSE` file at the tag of the
release. `noto-emoji` is pinned the same way: it is a bare `.ttf`, not an
archive, so there is no file beside it to name.

`build.ps1` downloads each file into the cache directory
(`<OutDir>\downloads`, or `-CacheDir`) and refuses it unless its SHA-256
equals the pin. A cached file is reused only if its checksum still matches.

`weasyprint` is the exception: it has no `url` and no `sha256`, because
md2pdf does not download it. Its entry has instead a `build` object that
pins everything needed to build it:

- `python` and `pyinstaller`: the two versions of the build. `python` must
  be the same major.minor as the embedded Python of the `python` entry, since
  a C extension of one cannot run on the other; `build.ps1` stops if it is
  not, and `-PythonExe` must name an interpreter of that version.
- `msys2.repository` and `msys2.packages`: the mingw64 packages that provide
  the GTK, Pango, HarfBuzz, GLib and C++ runtime DLLs. Each package has
  `name`, `version`, `file` and `sha256`. PyInstaller finds those DLLs with
  `ctypes.util.find_library`, which only scans the `PATH`: the packages are
  therefore downloaded and unpacked by `build.ps1` rather than taken from the
  machine that builds, so that the same bytes are bundled everywhere. Pin
  the whole dependency closure, not just the packages that are named: a
  package such as `mingw-w64-x86_64-cc-libs` is a stub of zero bytes whose
  dependencies ship the actual DLLs, so pinning it alone provides nothing.
  `build.ps1` fails when a DLL it copies comes from no pinned package.
- `wheels`: the Python packages, each with `name`, `version`, `file`,
  `sha256` and `url`. They are downloaded with `pip download --platform
  win_amd64 --python-version 3.12` and each one is checked against its pin
  before the offline install.

MSYS2 publishes no release archive: a pinned `.pkg.tar.zst` stays on
`repo.msys2.org` only until a newer build supersedes it. A bump of an MSYS2
package is therefore a deliberate act, and an old pin can stop being
downloadable. The wheels, by contrast, are permanent on PyPI.

To bump a component:

1. Choose the new version and find the exact download address of the same
   file as the current one (same archive, same platform).
2. Download it and compute its SHA-256, for instance in PowerShell
   `(Get-FileHash .\the-file -Algorithm SHA256).Hash.ToLower()`. Where the
   publisher gives a checksum, compare it.
3. In `components.json`, change `version`, `url` and `sha256`. If the
   archive's layout changed, correct `license_files`; for Graphviz, change
   `license_url` and `license_sha256`. For `weasyprint`, which has no url,
   change `version` and the `build.wheels` entry of the same name instead
   (plus `build.pyinstaller` if PyInstaller is bumped too).
4. Check what depends on the component:
   - `weasyprint`: its `version` must equal `WEASYPRINT_VERSION` in
     `src/md2pdf/cli.py`, or `build.ps1` stops. Change both, and the main
     README wherever it names the pinned version.
   - `python`: the Pillow wheel must be for the same Python, that is its
     file name must contain `-cp312-cp312-win_amd64.whl` for Python 3.12 (or
     the digits of the new minor version); a change of minor version changes
     the name of the `._pth` file, which the script derives from the pin.
     Only Python releases that have a Windows embeddable distribution can be
     used: some security releases are source-only.
   - `graphviz` and `weasyprint`: both carry libraries of other projects, and
     `licenses\THIRD-PARTY.txt` lists them for the pinned sources. Redo that
     list for the new source: new or removed libraries, versions, licences,
     and add the standard licence texts it now names to `licenses\`. A
     `test_windows_packaging.py` test compares the versions of that table
     with the pins, so a version left behind fails the suite.
5. Run `build.ps1` and `smoke-test.ps1` (see below), or push the change and
   read the `windows-package` job. `tests/test_windows_packaging.py` checks
   the pins and that the licence texts named in `THIRD-PARTY.txt` exist.
6. Update the table "What the package contains" in the main README with the
   new version. `tests/test_windows_packaging.py` fails if a row of that
   table does not carry the version of `components.json`.

The CI cache of the downloads is keyed on the hash of `components.json`, so a
change of pins starts a fresh cache.

## Building and testing on Windows

Prerequisites: Windows x64, PowerShell 7 (`pwsh`), network access for the
downloads. For the MSI, also the .NET SDK, with which `build.ps1` installs
WiX 5.0.2 as a global tool
(`dotnet tool install --global wix --version 5.0.2`) and adds its UI
extension, `WixToolset.UI.wixext/5.0.2`, to the global WiX cache. If another
version of `wix` is already on the `PATH`, the script stops and says so;
`dotnet tool update --global wix --version 5.0.2` fixes it.

From the root of the repository:

```powershell
pwsh packaging/windows/build.ps1 -OutDir dist
```

`-OutDir` (default `dist`) receives the work; `-CacheDir` (default
`<OutDir>\downloads`) holds the downloads; `-SkipMsi` builds the zip only,
without WiX or the .NET SDK. The script prints a `==>` line for each step and
stops with a non-zero exit code at the first failure. It leaves:

- `dist\md2pdf-X.Y.Z-windows-x64.zip` and `dist\md2pdf-X.Y.Z-windows-x64.msi`,
  X.Y.Z being `__version__` of `src\md2pdf\cli.py`;
- `dist\stage\md2pdf`, the package tree;
- `dist\msi`, the intermediate files of the MSI, including `License.rtf`,
  the `LICENSE` converted for the installer's licence dialog;
- `dist\downloads`, the cache.

Before it zips, the script checks that the embedded `weasyprint.exe` reports
the version `WEASYPRINT_VERSION` and that the embedded Python imports
`fontTools` and `PIL` (with `-B`, so that the check leaves no `__pycache__`
in the package). After building the MSI it validates it with the
standard ICE rules (`wix msi validate`).

`weasyprint\` is not a download: `build.ps1` BUILDS it as a PyInstaller
onedir bundle (`Build-WeasyprintOnedir`), because upstream publishes only a
onefile executable, which unpacks itself on every launch. See the next
section.

A onefile executable unpacks its whole runtime into `%TEMP%` on every run,
which cost about 1.5 to 1.8 s per conversion. The onedir bundle skips that
step: it holds 223 files under `weasyprint\_internal\` and starts in about
0.4 s. The trade-off is a heavier zip, because the archive stores those files
one by one instead of one compressed blob, and a lighter MSI, because the
Windows Installer compresses the whole tree as one solid block:

| | onefile | onedir |
|---|---|---|
| `md2pdf-X.Y.Z-windows-x64.msi` | 79.4 MiB | 67.9 MiB |
| `md2pdf-X.Y.Z-windows-x64.zip` | 99.9 MiB | 102.4 MiB |

Measured on 1.9.0, built by CI. The Windows Installer is the form WinGet and
most workstations use, so the bundle that starts faster is also the one that
takes less disk and less download.

To test what was built:

```powershell
pwsh packaging/windows/smoke-test.ps1 -Dist dist
```

Run it in a PowerShell started as administrator: one scenario installs for
all users. `-Dist` must hold exactly one `md2pdf-*-windows-x64.zip` and one
`md2pdf-*-windows-x64.msi`. `-PreviousMsi <file>` is an MSI of an older
version to upgrade from; without it, the script rebuilds the MSI with the
patch number incremented, which needs WiX and the `stage` and `msi`
directories that `build.ps1` left in `-Dist`, and upgrades to that. It prints one `ok` or
`FAILED` line per check and exits with 0 only if every check passes. Every
md2pdf run in it, but one, is a `cmd.exe` child process with a `PATH` reduced
to Windows' own directories plus the package directory, no `PYTHONHOME` or
`PYTHONPATH`, started from another directory, with the launcher quoted
(`"md2pdf" ...`) so that it is found through the `PATH`. The exception is
the run on a missing file in scenario 1, which is repeated from PowerShell
to check `$LASTEXITCODE`. The scenarios:

1. The zip, unpacked in a directory whose name has spaces and an accent:
   converts a sample document, converts a file whose name contains a space
   and `&`, and reports a missing input file with a non-zero exit code.
2. The MSI installed for the current user: one per-user product, files under
   `%LOCALAPPDATA%\Programs\md2pdf` and nowhere under `%ProgramFiles%`, the
   directory once in the user `PATH` and not in the system `PATH`, a
   successful conversion; the Explorer menu registered in `HKCU` only, with
   no options variable, and its command converting a file whose name has a
   space, `&` and parentheses, then failing on a missing file without
   waiting for a key; then uninstalled: no product, no directory, no `PATH`
   entry, no menu entry, variable or marker left.
3. The same for all users (`ALLUSERS=1`), with `EXPLOREROPTIONS=-v`:
   `%ProgramFiles%\md2pdf`, the system `PATH`, the menu in `HKLM` only, the
   variable in the system environment, and a menu conversion whose output is
   the verbose one.
4. The upgrade from an older MSI, installed with `EXPLORERMENU=0
   EXPLOREROPTIONS=--no-toc`: one product at the new version, one uninstall
   entry, one `PATH` entry, a working md2pdf; the menu still declined and
   the options kept when the older version had the menu, the default menu
   when it is from before it; then the older MSI is refused.
5. The `PATH` entry exposes md2pdf only: the only program in the directory is
   `md2pdf.cmd`, and `python`, `pandoc`, `dot` and `weasyprint` are not found.

A conversion counts as good when the exit code is 0, the PDF starts with
`%PDF`, it embeds DejaVu Sans (DejaVu Sans Mono alone does not count), and
the verbose output shows that md2pdf used the package's `dot.exe` and bundle
directory, that the DOT diagram of the sample document came back from `dot`
as a picture (`Diagram laid out with dot`), and no `dot rendering failed` or
`dot execution error` warning.

In CI, `windows-package` in `.github/workflows/ci.yml` runs `build.ps1` then
`smoke-test.ps1` on `windows-latest`, which runs as administrator, and keeps
the zip and the MSI for 7 days as the artifact `windows-packages`. The release
workflow's `windows` job does the same, with signing between the build and
the smoke test (see [RELEASE.md](../../RELEASE.md)).

## The MSI source

`md2pdf.wxs` is built with WiX 5.0.2 (the version is the `$WixVersion` of
`build.ps1`, which `smoke-test.ps1` reads; change it there only).

- Scope. The package is dual-scope ("single package authoring"): by default,
  and with `msiexec /i ... /qn`, it installs for the current user in
  `%LOCALAPPDATA%\Programs\md2pdf`, without administrator rights, and appends
  that directory to the user's `PATH`. With `ALLUSERS=1`, or when the user
  chooses "all users" in the installer's scope dialog, it installs in
  `%ProgramFiles%\md2pdf`, with administrator rights, and appends to the system
  `PATH`. One directory tree serves both: `ProgramFiles64Folder` resolves to
  one place or the other according to the scope.
- `PATH`. Two components, each with its `Environment` element, one per scope;
  their conditions are exact opposites, so exactly one is installed. The entry
  is the install directory alone and is removed on uninstallation.
- Files. The whole tree of `-bindpath Stage=...` is harvested at build time;
  no file is named in the source.
- Upgrades. `MajorUpgrade`: a newer version replaces the installed one of the
  same scope; an older one is refused. The per-user and the all-users
  installations are different products for Windows Installer, so neither
  replaces the other: a user who moves from one scope to the other must
  uninstall first, or both stay installed, with two `PATH` entries. Rebuilding
  an MSI without changing the version does not replace what is installed
  either.
- No code of its own. The package's only actions are the three property
  assignments of [the Explorer menu](#the-explorer-menu). The others in the
  MSI belong to the WiX UI extension's dialogs (the Print button of the
  licence dialog) and do not run in a silent installation.
- Dialogs: welcome, licence (from `LICENSE`, converted to RTF by `build.ps1`),
  scope (current user preselected), Explorer menu (`ExplorerMenuDlg`, the
  only dialog authored here), ready to install, and the maintenance
  dialogs. The package has one feature, so there is nothing to modify, only
  to repair or remove.

**Never change the `UpgradeCode`** (`7DEA4C73-7662-4A6C-BA69-973264499FC0`).
It identifies md2pdf across all its versions: with another one, Windows
Installer sees a different product, so an upgrade installs beside the old
version instead of replacing it, both with a `PATH` entry.

The source gives a literal GUID to the two `PATH` components only (WiX cannot
generate one for a component whose key path is a directory); the components
of the harvested files get theirs from WiX. A component's GUID must stay the
same from one version to the next, as the Windows Installer component rules
require, so do not change those two either.
`tests/test_windows_packaging.py` checks that the `UpgradeCode` is a literal
GUID, but not its value.

## Licences

`licenses\` holds, in the repository:

- `README.txt`, the index shipped in the package, which also says where the
  source code of the GPL and LGPL programs is published (pandoc, and the
  libraries bundled in Graphviz and WeasyPrint);
- `THIRD-PARTY.txt`, the list of the libraries bundled inside the Graphviz and
  WeasyPrint archives, with version, licence and the file that holds the
  licence text. It was derived from the pinned archives: for Graphviz from the
  names and version resources of its DLLs, for the onedir bundle md2pdf builds
  itself, from the sources pinned in `components.json` (its `build` section);
- the standard licence texts, named by their SPDX identifier (`GPL-2.0.txt`,
  `LGPL-2.1.txt`, `MIT.txt`, and so on), from gnu.org for the GPL and LGPL
  and from the SPDX License List 3.29.0 for the others.

`build.ps1` copies every `*.txt` file of that directory into `licenses\` of
the package, then writes one `<component>.txt` per entry of `components.json`
from the licence files of the downloaded archive (`license_files`), each
preceded by a line naming it. A committed file may not have the name of a
component: the script stops rather than overwrite it.
