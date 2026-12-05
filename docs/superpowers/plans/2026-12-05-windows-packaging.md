# Windows Packaging (zip, MSI, WinGet) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish a self-contained md2pdf for Windows x64 as a zip and a dual-scope MSI at every release, with an automated WinGet update, an optional signing step, and precise documentation.

**Architecture:** One staging tree (embeddable Python, unchanged `cli.py`, official `weasyprint.exe`, pandoc, Graphviz, DejaVu fonts, `md2pdf.cmd`) is zipped and packed into an MSI by a PowerShell build script run on `windows-latest`. `cli.py` learns to use that tree when the launcher sets `MD2PDF_BUNDLE`, and is inert otherwise.

**Tech Stack:** Python 3 stdlib (cli.py, pytest), PowerShell 7, WiX v5 (.NET tool), GitHub Actions, `wingetcreate`, SignPath GitHub action.

**Spec:** `docs/superpowers/specs/2026-12-05-windows-packaging-design.md`

## Global Constraints

- `src/md2pdf/cli.py` stays one file, no third-party import required, shipped as-is on every platform.
- Everything new in `cli.py` is inert unless `MD2PDF_BUNDLE` is set; Linux behaviour and the single-file asset do not change.
- WeasyPrint pinned to `WEASYPRINT_VERSION` (`67.0`); the build fails if the embedded one reports anything else.
- Only `md2pdf` goes on `PATH`: never `python`, `pandoc`, `dot` or `weasyprint`. No registry keys for Python.
- No download at install time or first run for embedded features.
- x64 only. Asset names: `md2pdf-X.Y.Z-windows-x64.zip`, `md2pdf-X.Y.Z-windows-x64.msi`.
- MSI: per-user by default (`%LOCALAPPDATA%\Programs\md2pdf`, user `PATH`, no admin); `ALLUSERS=1` or the dialog choice installs for all users (`%ProgramFiles%\md2pdf`, system `PATH`). Fixed `UpgradeCode`, major upgrade, no custom actions.
- WinGet identifier `rcoscali.md2pdf`, MSI installer, user scope.
- Third-party licences shipped in `licenses\`.
- Repository documentation and code comments are in English.
- The working tree has uncommitted changes in `CHANGELOG.md`, `README.md`, `src/md2pdf/cli.py`, `tests/test_plantuml.py` (unrelated work in progress). Do not revert, reformat or commit them; work on a branch and stage only the lines this plan adds. Commit or push only with the maintainer's go-ahead.
- PowerShell and WiX cannot run on the Linux dev machine: Tasks 2–4 are verified on a `windows-latest` runner (the `windows-package` CI job on a pushed branch, with the maintainer's agreement to push), or through `powershell.exe` if WSL interop offers it.
- WiX v5, `wingetcreate` and SignPath action syntax: check the current official documentation before writing; do not rely on memory.

## Review Focus

1. Bundle directory with spaces and non-ASCII characters (the per-user default is under `C:\Users\<name>\…`, and the maintainer's name has an accent): fonts, pandoc and WeasyPrint must still be found. → Task 1 test `test_font_face_urls_are_file_uris`, Task 3 smoke test installs the zip under `…\md2 pdf é\`.
2. Arguments with spaces, `&`, `%` or `^` passed through `md2pdf.cmd`: the input file must reach Python intact and the exit code must come back. → Task 3 smoke test converts `a b & c.md` and checks `$LASTEXITCODE` on a missing input.
3. Workstation already has an older `pandoc`/`dot` on `PATH`: the embedded ones must win. → Task 1 test `test_bundle_dirs_come_first_on_path`.
4. `MD2PDF_BUNDLE` set to a directory that is missing or incomplete: a clear error, never a venv build or a download. → Task 1 tests `test_damaged_bundle_is_an_error`, `test_missing_bundle_dir_is_an_error`.
5. Upgrade from an installed older version, and all-users install after a per-user one: one entry in Add/Remove Programs, one `PATH` entry, files replaced. → Task 3 smoke test, upgrade scenario.

---

### Task 1: Bundle support in `cli.py`

**Files:**
- Modify: `src/md2pdf/cli.py` (near `data_home()` l.185, `pinned_weasyprint()` l.3486, stylesheet write l.3665, verbose line l.3570, `main()` l.4192)
- Test: `tests/test_bundle.py` (new)

**Interfaces:**
- Produces, all in `md2pdf.cli`:
  - `bundle_dir() -> str | None` — absolute path from `MD2PDF_BUNDLE`, `None` when unset or empty.
  - `use_bundle_tools() -> None` — prepends `<bundle>\pandoc` and `<bundle>\graphviz\bin` to `os.environ["PATH"]`; no-op without a bundle; exits with an error if the bundle directory does not exist. Called once at the top of `main()`.
  - `bundled_weasyprint() -> str | None` — `<bundle>/weasyprint/weasyprint.exe` (`weasyprint` on POSIX, for tests) if a bundle is in use.
  - `bundle_font_css() -> str` — `@font-face` rules, `""` without a bundle or without `<bundle>/fonts`.
  - Bundle layout contract for Task 2: `pandoc/`, `graphviz/bin/`, `weasyprint/weasyprint.exe`, `fonts/*.ttf`.

- [ ] **Step 1: Write the failing tests** in `tests/test_bundle.py`. Each builds a fake bundle under `tmp_path` and sets `MD2PDF_BUNDLE` with `monkeypatch`; WeasyPrint is faked by monkeypatching `cli.weasyprint_version`.

```python
def test_no_bundle_changes_nothing(monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    before = os.environ["PATH"]
    cli.use_bundle_tools()
    assert cli.bundle_dir() is None
    assert os.environ["PATH"] == before
    assert cli.bundle_font_css() == ""
    assert cli.bundled_weasyprint() is None

def test_bundle_dirs_come_first_on_path(bundle, monkeypatch):
    monkeypatch.setenv("PATH", os.pathsep.join(["/usr/bin", "/opt/old-pandoc"]))
    cli.use_bundle_tools()
    parts = os.environ["PATH"].split(os.pathsep)
    assert parts[:2] == [str(bundle / "pandoc"), str(bundle / "graphviz" / "bin")]
    assert parts[2:] == ["/usr/bin", "/opt/old-pandoc"]

def test_missing_bundle_dir_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("MD2PDF_BUNDLE", str(tmp_path / "gone"))
    with pytest.raises(SystemExit) as exc:
        cli.use_bundle_tools()
    assert "MD2PDF_BUNDLE" in str(exc.value)

def test_bundled_weasyprint_is_used(bundle, monkeypatch):
    monkeypatch.setattr(cli, "weasyprint_version", lambda exe: "67.0")
    assert cli.pinned_weasyprint() == cli.bundled_weasyprint()

def test_damaged_bundle_is_an_error(bundle, monkeypatch):
    # wrong version, then missing: never a venv, never a subprocess
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("ran " + str(a)))
    for reported in ("66.0", None):
        monkeypatch.setattr(cli, "weasyprint_version", lambda exe, r=reported: r)
        with pytest.raises(SystemExit) as exc:
            cli.pinned_weasyprint()
        assert "reinstall" in str(exc.value).lower()

def test_font_face_urls_are_file_uris(tmp_path, monkeypatch):
    root = tmp_path / "md2 pdf é"
    (root / "fonts").mkdir(parents=True)
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf"):
        (root / "fonts" / name).write_bytes(b"")
    monkeypatch.setenv("MD2PDF_BUNDLE", str(root))
    css = cli.bundle_font_css()
    assert css.count("@font-face") == 3
    assert (root / "fonts" / "DejaVuSans-Bold.ttf").as_uri() in css   # percent-encoded
    assert 'font-family: "DejaVu Sans"' in css and 'font-family: "DejaVu Sans Mono"' in css
    assert "font-weight: bold" in css
```

  The `bundle` fixture creates `pandoc/`, `graphviz/bin/`, `weasyprint/` and `fonts/` under `tmp_path` and sets the variable.

- [ ] **Step 2: Run** `uv run --extra test pytest tests/test_bundle.py -v` — expected: all fail with `AttributeError: module 'md2pdf.cli' has no attribute 'bundle_dir'`.

- [ ] **Step 3: Implement the four functions** next to `data_home()`. `bundle_font_css()` maps file names to descriptors: family `DejaVu Sans` for `DejaVuSans*`, `DejaVu Sans Mono` for `DejaVuSansMono*`; `font-weight: bold` when the name contains `Bold`; `font-style: italic` when it contains `Oblique`; `src: url("<Path.as_uri()>")`; files sorted by name.

- [ ] **Step 4: Wire them in.**
  - `main()`: call `use_bundle_tools()` first.
  - `pinned_weasyprint()`: when `bundle_dir()` is set, return `bundled_weasyprint()` if `weasyprint_version()` equals `WEASYPRINT_VERSION`, else `sys.exit("Error: the md2pdf installation in <bundle> is damaged (weasyprint <found> instead of <pinned>); reinstall md2pdf.")`. The venv code below is not reached with a bundle.
  - Stylesheet (l.3665): write `bundle_font_css()` before `CSS_TEMPLATE`.
  - Verbose settings line (l.3570): append `, bundle <dir>` when a bundle is in use.

- [ ] **Step 5: Run** `uv run --extra test pytest -v` — expected: `tests/test_bundle.py` passes, and the rest of the suite is as before the change (run it once before Step 3 to know the baseline, given the unrelated uncommitted work).

- [ ] **Step 6: Commit** `feat(windows): use the tools and fonts of a bundle when MD2PDF_BUNDLE is set` (only this task's hunks of `cli.py`, plus the new test).

---

### Task 2: Staging tree and zip

**Files:**
- Create: `packaging/windows/components.json`, `packaging/windows/build.ps1`, `packaging/windows/md2pdf.cmd`, `packaging/windows/licenses/README.txt`
- Test: `tests/test_windows_packaging.py` (new, runs on every platform)

**Interfaces:**
- Consumes: bundle layout contract from Task 1.
- Produces:
  - `components.json`: `{"<name>": {"version": str, "url": str, "sha256": str, "license": str}}` for exactly `python`, `weasyprint`, `pandoc`, `graphviz`, `dejavu-fonts`, `fonttools`, `pillow`.
  - `build.ps1 -OutDir <dir> [-SkipMsi]` → `<dir>\stage\md2pdf\` (the tree of the spec) and `<dir>\md2pdf-X.Y.Z-windows-x64.zip`, whose single top-level entry is `md2pdf\`. Exit code non-zero on any failure. Task 3 adds the MSI to the same script.
  - `md2pdf.cmd` sets `MD2PDF_BUNDLE` to its own directory (no trailing backslash) and `PYTHONUTF8=1`, runs `python\python.exe md2pdf.py %*`, exits with Python's code.

- [ ] **Step 1: Write the failing test** `tests/test_windows_packaging.py`:

```python
ROOT = pathlib.Path(__file__).parent.parent
COMPONENTS = json.loads((ROOT / "packaging/windows/components.json").read_text())

def test_components_are_fully_pinned():
    assert set(COMPONENTS) == {"python", "weasyprint", "pandoc", "graphviz",
                               "dejavu-fonts", "fonttools", "pillow"}
    for name, c in COMPONENTS.items():
        assert c["url"].startswith("https://"), name
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]), name
        assert c["version"] and c["license"], name
        assert c["version"] in c["url"], name          # no "latest" URLs

def test_embedded_weasyprint_is_the_pinned_one():
    assert COMPONENTS["weasyprint"]["version"] == cli.WEASYPRINT_VERSION

def test_launcher_contract():
    cmd = (ROOT / "packaging/windows/md2pdf.cmd").read_text()
    assert "MD2PDF_BUNDLE" in cmd and "PYTHONUTF8=1" in cmd
    assert r"python\python.exe" in cmd and "md2pdf.py" in cmd and "%*" in cmd
    assert "exit /b %ERRORLEVEL%" in cmd
```

- [ ] **Step 2: Run** `uv run --extra test pytest tests/test_windows_packaging.py -v` — expected: collection error, `components.json` missing.

- [ ] **Step 3: Write `components.json`.** Sources: python.org embeddable `python-3.12.x-embed-amd64.zip` (latest 3.12 patch); `https://github.com/Kozea/WeasyPrint/releases/download/v67.0/weasyprint-windows.zip`; pandoc `pandoc-<v>-windows-x86_64.zip` from jgm/pandoc releases; Graphviz official Windows x64 zip from the Graphviz GitLab release; DejaVu fonts release archive (`dejavu-fonts-ttf-2.37`); `fonttools` and `pillow` wheels from PyPI file URLs (`cp312-win_amd64` for Pillow). Download each once and record its real SHA-256; cross-check against the checksum the publisher lists where there is one.

- [ ] **Step 4: Write `md2pdf.cmd`** per the Interfaces block, with `setlocal` and quoted paths.

- [ ] **Step 5: Write `build.ps1`.** `Set-StrictMode`, `$ErrorActionPreference = 'Stop'`. Steps, in order: read version from `__version__` in `src/md2pdf/cli.py`; download every component to a cache directory (skip when the cached file already has the right hash) and fail on a SHA-256 mismatch; assemble the tree of the spec (`md2pdf.py` is a byte-for-byte copy of `cli.py`); install the two wheels into `python\Lib\site-packages` by unzipping them and add that path to the `python312._pth` file; copy only DejaVu Sans and Sans Mono (regular, bold, oblique, bold-oblique) to `fonts\`; collect each component's licence text into `licenses\<name>.txt`; write `VERSIONS.txt` (name, version, URL per line, md2pdf first); run `weasyprint\weasyprint.exe --version` and fail unless it reports `WEASYPRINT_VERSION`; run `python\python.exe -c "import fontTools, PIL"`; create the zip.

- [ ] **Step 6: Run** `uv run --extra test pytest tests/test_windows_packaging.py -v` — expected: PASS. The script itself is exercised in Task 4's CI job; if `powershell.exe`/`pwsh` is reachable now, run `build.ps1 -OutDir dist -SkipMsi` and check the zip lists `md2pdf/md2pdf.cmd`.

- [ ] **Step 7: Commit** `build(windows): assemble the self-contained tree and its zip`.

---

### Task 3: MSI and smoke test

**Files:**
- Create: `packaging/windows/md2pdf.wxs`, `packaging/windows/smoke-test.ps1`
- Modify: `packaging/windows/build.ps1` (MSI step), `tests/test_windows_packaging.py`

**Interfaces:**
- Consumes: `<OutDir>\stage\md2pdf\` and the version from Task 2.
- Produces:
  - `<OutDir>\md2pdf-X.Y.Z-windows-x64.msi`.
  - `smoke-test.ps1 -Dist <dir> [-PreviousMsi <path>]`, exit code 0 only if every check passes; prints one `ok`/`FAILED` line per check.

- [ ] **Step 1: Add the failing test:**

```python
def test_wix_source_invariants():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text()
    upgrade = re.search(r'UpgradeCode="([0-9A-Fa-f-]{36})"', wxs)
    assert upgrade, "UpgradeCode must be a literal GUID, never generated"
    assert "MajorUpgrade" in wxs
    assert "CustomAction" not in wxs
    assert wxs.count("<Environment") == 2          # user PATH and system PATH
    assert "python.exe" not in wxs                 # files are harvested, none named
```

- [ ] **Step 2: Run** the test — expected: FAIL, file missing.

- [ ] **Step 3: Write `md2pdf.wxs`** (WiX v5): package name `md2pdf`, manufacturer `Rémi Cohen-Scali`, version passed as a define, dual scope (per-user default, per-machine with `ALLUSERS=1`), a newly generated literal `UpgradeCode` with a comment "never change", `MajorUpgrade` refusing downgrades, embedded cabinet, the staging tree harvested with a `Files` glob, two `Environment` components appending the install directory to `PATH` (one user, one system, each conditioned on the scope), a UI offering the per-user / all-users choice, and `LICENSE` as the licence text. Install directory: `%LOCALAPPDATA%\Programs\md2pdf` per-user, `%ProgramFiles%\md2pdf` per-machine.

- [ ] **Step 4: Extend `build.ps1`**: unless `-SkipMsi`, `dotnet tool install --global wix` (pinned 5.x) if absent, add the UI extension, build the MSI from the staging tree.

- [ ] **Step 5: Write `smoke-test.ps1`.** Every conversion runs in a child process whose `PATH` is only `C:\Windows\System32;C:\Windows` plus the install directory, with `PYTHONHOME`/`PYTHONPATH` unset, on `example/example.md`. A conversion is good when: exit code 0; the PDF exists and starts with `%PDF`; its bytes contain `DejaVuSans`; `md2pdf -v` output shows `graphviz <install dir>\graphviz\bin\dot.exe` and `bundle`. Scenarios:
  1. zip unpacked to `$env:TEMP\md2 pdf é\` → good conversion; then converts a copy named `a b & c.md`; then `md2pdf missing.md` returns a non-zero `$LASTEXITCODE`.
  2. `msiexec /i <msi> /qn` (per-user) → files under `%LOCALAPPDATA%\Programs\md2pdf`, that directory once in the user `PATH` (registry `HKCU\Environment`), not in the system `PATH`, good conversion; `msiexec /x` → directory and `PATH` entry gone.
  3. `msiexec /i <msi> /qn ALLUSERS=1` → files under `%ProgramFiles%\md2pdf`, directory once in the system `PATH`, good conversion; uninstall → both gone.
  4. Upgrade, when `-PreviousMsi` is given: install it, then the new MSI → exactly one `md2pdf` uninstall registry entry, at the new version, one `PATH` entry. Without `-PreviousMsi`, build a second MSI with the patch number incremented and upgrade to it.
  5. After all scenarios: neither `python`, `pandoc`, `dot` nor `weasyprint` resolves from the `PATH` entries the MSI added (only `md2pdf.cmd` lives in that directory's top level as an executable).

- [ ] **Step 6: Run** the pytest file — expected: PASS. MSI and smoke test are run in Task 4's CI job.

- [ ] **Step 7: Commit** `build(windows): dual-scope MSI and its smoke test`.

---

### Task 4: CI, release, signing and WinGet jobs

**Files:**
- Modify: `.github/workflows/ci.yml`, `.github/workflows/release.yml`

**Interfaces:**
- Consumes: `build.ps1`, `smoke-test.ps1`.
- Produces: artifact `windows-packages` (zip + MSI); secrets/variables read: `WINDOWS_SIGNING_PFX` (secret, base64 of the PFX), `WINDOWS_SIGNING_PFX_PASSWORD` (secret), `SIGNPATH_API_TOKEN` (secret), `SIGNPATH_ORGANIZATION_ID` (variable), `WINGET_TOKEN` (secret). Public certificate expected at `packaging/windows/md2pdf-codesign.cer` (added by the maintainer; every step that uses it is skipped while the file is absent). Task 5 documents these exact names.

- [ ] **Step 1: `ci.yml`** — add job `windows-package` on `windows-latest`: checkout, cache the component downloads keyed on `hashFiles('packaging/windows/components.json')`, `pwsh packaging/windows/build.ps1 -OutDir dist`, `pwsh packaging/windows/smoke-test.ps1 -Dist dist`, upload the zip and MSI as an artifact (retention 7 days).

- [ ] **Step 2: `release.yml`** — add job `windows` (same build), then:
  - optional signing, secrets mapped to job `env`, two mutually exclusive steps:
    - SignPath, `if: env.SIGNPATH_API_TOKEN != ''`: upload the unsigned MSI as an artifact, submit it with SignPath's GitHub action and wait, replace the MSI with the signed one, check `Get-AuthenticodeSignature` status is `Valid`;
    - own certificate, `if: env.SIGNPATH_API_TOKEN == '' && env.WINDOWS_SIGNING_PFX != ''`: decode the PFX to `$env:RUNNER_TEMP`, sign with `signtool sign /fd SHA256 /tr <RFC 3161 timestamp URL> /td SHA256 /f <pfx> /p <password> /d "md2pdf"`, delete the PFX in an `always()` step, then check with `Get-AuthenticodeSignature` that the MSI carries a signature whose signer thumbprint equals that of `packaging/windows/md2pdf-codesign.cer` when that file exists (the status is `UnknownError`/untrusted root on the runner, which is expected for a self-signed certificate; a `NotSigned` or `HashMismatch` status fails the job). The password must never appear in the log;
  - when `packaging/windows/md2pdf-codesign.cer` exists, add it to the `windows-packages` artifact so that the release publishes it;
  - smoke test (after signing, so the published file is the tested file), passing the previous release's MSI as `-PreviousMsi` when `gh release download` finds one;
  - upload artifact `windows-packages`.

  Job `release`: `needs: windows`, download the artifact into `dist/` before "Single file and checksums", and add `*.zip *.msi` to the `sha256sum` line.

- [ ] **Step 3: `release.yml`** — add job `winget`, `needs: release`, `runs-on: windows-latest`, `continue-on-error: true`, `if` the `WINGET_TOKEN` secret is set: run `wingetcreate update rcoscali.md2pdf --version <X.Y.Z> --urls <release MSI URL> --submit --token …`. Add `pull-requests`-free permissions only (the token is the maintainer's PAT).

- [ ] **Step 4: Verify.** `actionlint` on both workflows if available (else a YAML parse with Python). With the maintainer's go-ahead, push the branch and open a PR: expected, `windows-package` green, every smoke-test line `ok`. Fix Tasks 2–3 scripts from the job log until it is.

- [ ] **Step 5: Commit** `ci(windows): build, sign when configured, smoke-test and publish the Windows packages; update WinGet`.

---

### Task 5: Documentation

**Files:**
- Modify: `README.md` (section *Windows* l.67–84, *Requirements* l.47, development section l.776–786), `RELEASE.md`, `CHANGELOG.md`, `packaging/nfpm.yaml` is not touched
- Create: `packaging/windows/README.md`
- Test: `tests/test_windows_packaging.py`

**Interfaces:**
- Consumes: names and values fixed by Tasks 1–4 (asset names, paths, `ALLUSERS=1`, secret names, `components.json`).

- [ ] **Step 1: Add the failing test** — the documentation must not drift from the pins:

```python
def test_readme_names_embedded_versions_and_commands():
    readme = (ROOT / "README.md").read_text()
    for name in ("python", "weasyprint", "pandoc", "graphviz"):
        assert COMPONENTS[name]["version"] in readme, name
    for needle in ("winget install rcoscali.md2pdf", "msiexec /i", "/qn", "ALLUSERS=1",
                   r"%LOCALAPPDATA%\Programs\md2pdf", r"%ProgramFiles%\md2pdf",
                   "SHA256SUMS", "SmartScreen"):
        assert needle in readme, needle

def test_release_doc_names_the_secrets():
    doc = (ROOT / "RELEASE.md").read_text()
    for needle in ("WINGET_TOKEN", "SIGNPATH_API_TOKEN", "SIGNPATH_ORGANIZATION_ID",
                   "WINDOWS_SIGNING_PFX", "WINDOWS_SIGNING_PFX_PASSWORD",
                   "md2pdf-codesign.cer", "extendedKeyUsage", "TrustedPublisher",
                   "wingetcreate new", "microsoft/winget-pkgs"):
        assert needle in doc, needle
```

- [ ] **Step 2: Run** — expected: FAIL on the first missing needle.

- [ ] **Step 3: Rewrite README *Windows*** with these subsections, in this order: *Install with WinGet*; *Install with the MSI* (interactive; silent per-user `msiexec /i md2pdf-X.Y.Z-windows-x64.msi /qn`; silent for all users with `ALLUSERS=1`; where each installs; the `PATH` entry; a new terminal is needed); *Portable zip*; *Verify the download* (`Get-FileHash` against `SHA256SUMS`; signature status and the SmartScreen warning while the MSI is unsigned or has no reputation; trusting the maintainer's self-signed certificate on a workstation: download `md2pdf-codesign.cer` from the release, check its thumbprint, `Import-Certificate` into the `Root` and `TrustedPublisher` stores of `Cert:\LocalMachine` (or `Cert:\CurrentUser`), and the GPO/Intune equivalent in one sentence); *What the package contains* (table: component, version, purpose, licence — versions equal to `components.json`); *What it does not contain* (Mermaid and MathJax need Node.js ≥ 18.19 and Chrome or Edge; PlantUML needs Java; `--math latex` needs LaTeX; each with what to install and where md2pdf then puts its first-use downloads, `%LOCALAPPDATA%\md2pdf`); *Upgrade and uninstall* (WinGet, `msiexec /x`, deleting the zip folder; what stays under `%LOCALAPPDATA%\md2pdf`); *Without the package* (today's MSYS2 instructions, kept). Update l.47 and the "There is no Windows package" sentence, and the development section (the `windows-package` job, the two scripts).

- [ ] **Step 4: Write `packaging/windows/README.md`**: the package tree; how `md2pdf.cmd` and `MD2PDF_BUNDLE` work; `components.json` and the exact procedure to bump a component (new URL, new SHA-256, run the build, README table); building and smoke-testing locally on Windows (prerequisites: PowerShell 7, .NET SDK); the WiX source — scopes, `PATH`, and that `UpgradeCode` must never change; licences and where they come from.

- [ ] **Step 5: Update `RELEASE.md`**: the Windows assets in the list of what the workflow publishes; *One-time setup — WinGet* (after the first release that carries the MSI: `wingetcreate new <MSI URL>`, answers to give, PR to `microsoft/winget-pkgs`, creating a PAT with `public_repo` and storing it as `WINGET_TOKEN`); *One-time setup — signing with your own certificate* (the exact `openssl` commands creating a self-signed code-signing certificate — RSA 4096, SHA-256, `extendedKeyUsage=codeSigning`, three years — and its PFX; keeping the key outside the repository; `gh secret set WINDOWS_SIGNING_PFX` / `WINDOWS_SIGNING_PFX_PASSWORD`; committing the public `packaging/windows/md2pdf-codesign.cer`; renewal before expiry; what such a signature does and does not give); *One-time setup — SignPath Foundation* (takes precedence once configured: applying, installing its GitHub app, the project/policy/artifact-configuration slugs the workflow expects, `SIGNPATH_API_TOKEN` and `SIGNPATH_ORGANIZATION_ID`); *At each release* (what the `windows` and `winget` jobs do, how to redo the WinGet update by hand, that a `winget` failure does not fail the release).

- [ ] **Step 6: `CHANGELOG.md`**: add the Windows packages under the topmost, not yet released section, following its existing style; do not bump `__version__`.

- [ ] **Step 7: Run** `uv run --extra test pytest tests/test_windows_packaging.py tests/test_bundle.py -v` — expected: PASS.

- [ ] **Step 8: Commit** `docs(windows): installing, deploying, building and releasing the Windows packages`.
