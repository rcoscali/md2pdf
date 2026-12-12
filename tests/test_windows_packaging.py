"""Static checks of the Windows package sources (packaging/windows)."""

import hashlib
import json
import pathlib
import re

import pytest

from md2pdf import cli

ROOT = pathlib.Path(__file__).parent.parent
COMPONENTS = json.loads((ROOT / "packaging/windows/components.json").read_text(encoding="utf-8"))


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


def test_third_party_licence_texts_are_committed():
    licenses = ROOT / "packaging/windows/licenses"
    table = (licenses / "THIRD-PARTY.txt").read_text(encoding="utf-8")
    referenced = set(re.findall(r"[A-Za-z0-9.+-]+\.txt", table))
    built = {f"{name}.txt" for name in COMPONENTS}     # written by build.ps1
    assert referenced - built                          # the table names some
    missing = sorted(f for f in referenced - built if not (licenses / f).is_file())
    assert not missing


def test_launcher_contract():
    cmd = (ROOT / "packaging/windows/md2pdf.cmd").read_text(encoding="utf-8")
    assert "MD2PDF_BUNDLE" in cmd and "PYTHONUTF8=1" in cmd
    assert r"python\python.exe" in cmd and "md2pdf.py" in cmd and "%*" in cmd
    assert "exit /b %ERRORLEVEL%" in cmd
    assert r'python\python.exe" -B ' in cmd       # no __pycache__ left by an uninstall


def test_launcher_keeps_crlf_line_endings():
    # cmd.exe can miss labels in a file with LF line endings.
    data = (ROOT / "packaging/windows/md2pdf.cmd").read_bytes()
    lines = data.split(b"\n")
    assert lines[-1] == b""                        # ends with a line ending
    assert all(line.endswith(b"\r") for line in lines[:-1])
    assert b"call :set_bundle\r\n" in data


def test_wix_source_invariants():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    upgrade = re.search(r'UpgradeCode="([0-9A-Fa-f-]{36})"', wxs)
    assert upgrade, "UpgradeCode must be a literal GUID, never generated"
    assert "MajorUpgrade" in wxs
    assert "CustomAction" not in wxs
    # user PATH and system PATH, then the Explorer menu's options, per scope
    assert wxs.count("<Environment") == 12  # PATH, menu options, cache, per scope
    assert wxs.count('Name="PATH"') == 2
    assert "python.exe" not in wxs                 # files are harvested, none named


def test_explorer_command_contract():
    cmd = (ROOT / "packaging/windows/explorer/convert.cmd").read_text(encoding="ascii")
    # The package's launcher, one directory up, with the options variable
    # before the file name, which stays one quoted argument.
    assert r'"%MD2PDF_EXPLORER_PACKAGE%\md2pdf.cmd" %MD2PDF_EXPLORER_OPTIONS% "%~1"' in cmd
    assert '"%~dp0.."' in cmd
    # A failed conversion keeps the window open and returns md2pdf's code.
    assert "pause >nul" in cmd
    assert cmd.index("pause >nul") < cmd.index("exit /b %MD2PDF_EXPLORER_STATUS%")
    assert 'if "%MD2PDF_EXPLORER_STATUS%"=="0" exit /b 0' in cmd


def test_explorer_command_keeps_crlf_line_endings():
    data = (ROOT / "packaging/windows/explorer/convert.cmd").read_bytes()
    lines = data.split(b"\n")
    assert lines[-1] == b""
    assert all(line.endswith(b"\r") for line in lines[:-1])
    assert b"call :set_package\r\n" in data


def test_explorer_command_is_packaged_outside_the_path_directory():
    # The directory of md2pdf.cmd goes on the PATH and holds that one program.
    build = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    assert r"(Join-Path $Bundle 'explorer\convert.cmd')" in build
    assert "'md2pdf/explorer/convert.cmd'" in build
    assert [p.name for p in (ROOT / "packaging/windows").glob("*.cmd")] == ["md2pdf.cmd"]


def test_wix_explorer_menu():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    command = ('Value="&quot;[System64Folder]cmd.exe&quot; /d /c '
               '&quot;&quot;[InstallDir]explorer\\convert.cmd&quot; &quot;%1&quot;&quot;"')
    assert wxs.count(command) == 2
    for extension in (".md", ".markdown"):
        key = rf'Root="HKMU" Key="Software\Classes\SystemFileAssociations\{extension}\shell\md2pdf"'
        assert key in wxs, extension
    assert "HKCR" not in wxs                       # the verb takes over no file type
    # Chosen in the dialog or on the command line, kept by an upgrade.
    for name in ("EXPLORERMENU", "EXPLOREROPTIONS", "EXPLORERMENUDLG"):
        assert f'<Property Id="{name}" Secure="yes" />' in wxs, name
    assert wxs.count("<RegistrySearch") == 12   # 4 for the menu, 8 for the cache
    assert wxs.count("<SetProperty") == 11      # property assignments, no code
    assert 'Name="MD2PDF_EXPLORER_OPTIONS" Value="[EXPLOREROPTIONS]"' in wxs
    assert '<Dialog Id="ExplorerMenuDlg"' in wxs
    assert 'Property="EXPLORERMENU" CheckBoxValue="1"' in wxs


def test_wix_decides_the_cache_was_answered_before_defaulting_it():
    """An installation that says nothing must write no MD2PDF_CACHE.

    The 1.8.2 build made CacheDlg's default (CACHEMENU=1) and then asked
    whether CACHEMENU was set to decide the cache had been answered, so a
    silent install with no cache options wrote MD2PDF_CACHE=1 behind the
    user's back. The command-line test has to come first, and see only what
    msiexec supplied.
    """
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    given = wxs.index('Action="CacheGivenOnCommandLine"')
    # Everything that fills a value in, and would otherwise look like an
    # answer: the read-back, the default, and the two fields.
    for later in ("CacheMenuFromOff", "CacheMenuDefault",
                  "CacheDirFromUser", "CacheAgeFromMachine"):
        assert given < wxs.index(f'Action="{later}"'), later
    # The read-back confirmation, by contrast, comes after the restore.
    assert wxs.index('Action="CacheKeptFromPrevious"') > wxs.index('Action="CacheAgeFromMachine"')


def test_wix_render_cache():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    # The three settings the installer writes, in both scopes, and the two
    # that switch it off.
    for name in ("MD2PDF_CACHE_DIR", "MD2PDF_CACHE_MAX_AGE"):
        # Two RegistrySearch (user and machine) and two Environment entries.
        assert wxs.count(f'Name="{name}"') == 4, name
    # MD2PDF_CACHE reads 1 when the cache is chosen, 0 when declined.
    assert wxs.count('Name="MD2PDF_CACHE"') == 6
    assert wxs.count('Name="MD2PDF_CACHE" Value="1"') == 2
    assert wxs.count('Name="MD2PDF_CACHE" Value="0"') == 2
    # Chosen in the dialog or on the command line, kept by an upgrade.
    for name in ("CACHEMENU", "CACHEDIR", "CACHEAGE", "CACHEDIALOG", "CACHECONFIRMED"):
        assert f'<Property Id="{name}" Secure="yes" />' in wxs, name
    assert '<Dialog Id="CacheDlg"' in wxs
    assert 'Property="CACHEMENU" CheckBoxValue="1"' in wxs
    assert wxs.count('DisabledCondition') == 0                 # WiX 5 spelling below
    assert wxs.count('DisableCondition="NOT (CACHEMENU = &quot;1&quot;)"') == 5
    # The dialog sits between the menu and the confirmation, and comes back.
    assert 'Control="Next" Event="NewDialog" Value="CacheDlg"' in wxs
    assert 'Control="Next" Event="NewDialog" Value="VerifyReadyDlg" Order="3"' in wxs
    assert 'Control="Back" Event="NewDialog" Value="CacheDlg"' in wxs


def test_smoke_test_names_the_cache_as_the_wix_source_does():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    smoke = (ROOT / "packaging/windows/smoke-test.ps1").read_text(encoding="utf-8")
    for needle in ("MD2PDF_CACHE_MAX_AGE", "MD2PDF_CACHE_DIR", "CACHEMENU",
                   "CACHEDIR", "CACHEAGE", "CACHECONFIRMED"):
        assert needle in wxs and needle in smoke, needle


def test_smoke_test_names_the_menu_as_the_wix_source_does():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    smoke = (ROOT / "packaging/windows/smoke-test.ps1").read_text(encoding="utf-8")
    for needle in (r"Software\Classes\SystemFileAssociations\.md\shell\md2pdf",
                   r"Software\Classes\SystemFileAssociations\.markdown\shell\md2pdf",
                   "Convert to PDF with md2pdf", "MD2PDF_EXPLORER_OPTIONS",
                   r"Software\md2pdf", "ExplorerMenu"):
        assert needle in wxs and needle in smoke, needle


def test_readme_names_embedded_versions_and_commands():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in ("python", "weasyprint", "pandoc", "graphviz"):
        assert COMPONENTS[name]["version"] in readme, name
    for needle in ("winget install rcoscali.md2pdf", "msiexec /i", "/qn", "ALLUSERS=1",
                   r"%LOCALAPPDATA%\Programs\md2pdf", r"%ProgramFiles%\md2pdf",
                   "SHA256SUMS", "SmartScreen", "Convert to PDF with md2pdf",
                   "EXPLORERMENU=0", "EXPLOREROPTIONS=", "MD2PDF_EXPLORER_OPTIONS",
                   "Show more options"):
        assert needle in readme, needle


def test_readme_component_table_matches_the_pins():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    labels = {"python": "Python (embeddable distribution)", "weasyprint": "WeasyPrint",
              "pandoc": "pandoc", "graphviz": "Graphviz", "dejavu-fonts": "DejaVu fonts",
              "fonttools": "fontTools", "pillow": "Pillow"}
    assert set(labels) == set(COMPONENTS)
    rows = {}
    for line in readme.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 4:
            rows[cells[0]] = cells[1]
    for name, label in labels.items():
        assert rows.get(label) == COMPONENTS[name]["version"], name


def test_readme_publishes_the_certificate_fingerprint():
    cer = ROOT / "packaging/windows/md2pdf-codesign.cer"
    if not cer.is_file():
        pytest.skip("no packaging/windows/md2pdf-codesign.cer yet: nothing to publish")
    digest = hashlib.sha256(cer.read_bytes()).hexdigest()
    assert digest in (ROOT / "README.md").read_text(encoding="utf-8").lower()


def test_release_doc_names_the_secrets():
    doc = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
    for needle in ("WINGET_TOKEN", "SIGNPATH_API_TOKEN", "SIGNPATH_ORGANIZATION_ID",
                   "WINDOWS_SIGNING_PFX", "WINDOWS_SIGNING_PFX_PASSWORD",
                   "md2pdf-codesign.cer", "extendedKeyUsage", "TrustedPublisher",
                   "wingetcreate new", "microsoft/winget-pkgs"):
        assert needle in doc, needle


def test_package_doc_matches_the_sources():
    doc = (ROOT / "packaging/windows/README.md").read_text(encoding="utf-8")
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    build = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    upgrade = re.search(r'UpgradeCode="([0-9A-Fa-f-]{36})"', wxs).group(1)
    wix = re.search(r"^\$WixVersion = '([^']+)'", build, re.M).group(1)
    assert upgrade in doc and wix in doc
    for name, c in COMPONENTS.items():
        assert f"`{name}`" in doc, name
