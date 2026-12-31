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
                               "dejavu-fonts", "noto-emoji", "fonttools", "pillow"}
    for name, c in COMPONENTS.items():
        assert c["version"] and c["license"], name
        if name == "weasyprint":
            # Built, not downloaded: its sources are pinned in c["build"], and
            # the archive url of the upstream onefile is gone on purpose.
            assert "url" not in c and "sha256" not in c, name
            assert c["source"].startswith("https://"), name
            continue
        assert c["url"].startswith("https://"), name
        assert re.fullmatch(r"[0-9a-f]{64}", c["sha256"]), name
        assert c["version"] in c["url"], name          # no "latest" URLs


def test_weasyprint_build_is_fully_pinned():
    """Every input of the WeasyPrint build is pinned by hash and by version.

    The build is a build of a third-party tool, so it is only reproducible if
    each wheel and each GTK package is named at an exact version whose bytes
    are checked. Nothing is resolved from "latest" at build time.
    """
    build = COMPONENTS["weasyprint"]["build"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", build["python"]), build["python"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", build["pyinstaller"]), build["pyinstaller"]
    assert build["msys2"]["repository"].startswith("https://")

    wheels = build["wheels"]
    assert len(wheels) == len({w["name"] for w in wheels})       # no duplicates
    for w in wheels:
        assert re.fullmatch(r"[0-9a-f]{64}", w["sha256"]), w["name"]
        assert w["url"].startswith("https://"), w["name"]
        assert w["version"] in w["file"], w["name"]
        assert w["file"].endswith(".whl"), w["name"]
    # The pins exist to install exactly these versions, offline.
    assert {"weasyprint", "pyinstaller"} <= {w["name"] for w in wheels}
    assert any(w["name"] == "weasyprint" and w["version"] == COMPONENTS["weasyprint"]["version"]
               for w in wheels)

    packages = build["msys2"]["packages"]
    assert len(packages) == len({p["name"] for p in packages})   # no duplicates
    for p in packages:
        assert re.fullmatch(r"[0-9a-f]{64}", p["sha256"]), p["name"]
        # MSYS2 names the archive after the package and its version, so the
        # pin is verifiable from the file name alone: the file must be exactly
        # <name>-<version>-any.pkg.tar.zst. The names are fully qualified
        # (mingw-w64-x86_64-pango), and the arch is `any` for these.
        assert p["file"] == f"{p['name']}-{p['version']}-any.pkg.tar.zst", p["name"]
        # The parts are dot-separated and the release follows the only hyphen;
        # no part may hold a dot, so the pattern never backtracks (CodeQL
        # flagged the ambiguous `\d[^-]*(\.\d+[^-]*)*` as exponential).
        assert re.fullmatch(r"\d[^.-]*(\.[^.-]*)*-\d+", p["version"]), p["name"]
    names = {p["name"] for p in packages}
    assert {"mingw-w64-x86_64-pango", "mingw-w64-x86_64-harfbuzz",
            "mingw-w64-x86_64-glib2", "mingw-w64-x86_64-fontconfig"} <= names


def test_a_component_pinned_in_both_places_has_one_version():
    """A name can be pinned at the top level and among the wheels.

    The top-level pin is a file the package downloads, with the licence texts
    it ships; the wheels are what PyInstaller bundles into the WeasyPrint
    program. For weasyprint and pillow the two name the same release of the
    same project. For fonttools they name two *different* files -- the
    pure-Python wheel and the cp312 one -- so nothing in the file names makes
    the two pins agree, and a bump to one of them would leave the other
    behind: the package would ship one version, credit the licence of
    another, and its SBOM would list both as shipped.
    """
    wheels = {w["name"]: w["version"]
              for w in COMPONENTS["weasyprint"]["build"]["wheels"]}
    both = sorted(set(COMPONENTS) & set(wheels))
    # Named here so that pinning a new component in both places is noticed.
    assert both == ["fonttools", "pillow", "weasyprint"]
    for name in both:
        assert COMPONENTS[name]["version"] == wheels[name], name


def test_the_build_interpreter_is_the_embedded_one():
    """A wheel built for one Python cannot run on another."""
    assert COMPONENTS["weasyprint"]["build"]["python"] == COMPONENTS["python"]["version"]


def test_the_ci_interpreter_matches_the_pinned_build_python():
    """The workflows must build with the exact pinned patch version.

    PyInstaller bundles the *build interpreter's* standard library, including
    its OpenSSL and zlib DLLs. Asking setup-python for "3.12" would let the
    patch float, and the bundle's contents with it, so the workflows ask for
    the full version pinned as weasyprint.build.python.
    """
    pin = COMPONENTS["weasyprint"]["build"]["python"]
    for workflow in ("ci.yml", "release.yml"):
        path = ROOT / ".github/workflows" / workflow
        text = path.read_text(encoding="utf-8")
        versions = re.findall(
            r"uses: actions/setup-python@v5\n\s+with:\n\s+python-version: ['\"]?([0-9.]+)['\"]?\n",
            text)
        assert versions, f"{workflow}: no setup-python step with a version"
        assert pin in versions, f"{workflow}: setup-python asks for {versions}, pin is {pin}"


def test_third_party_table_agrees_with_the_pins_of_the_weasyprint_build():
    """The licence table must name the versions the build actually ships.

    The table was first written from the upstream onefile, and so named Python
    3.13, GLib 2.86, HarfBuzz 12.1 and others while the pins -- and therefore
    the bundle -- carried different versions. A licence inventory that
    misstates versions is worse than none, so the versions of the WeasyPrint
    section are checked against components.json.
    """
    table = (ROOT / "packaging/windows/licenses/THIRD-PARTY.txt").read_text(encoding="utf-8")
    build = COMPONENTS["weasyprint"]["build"]
    wheels = {w["name"]: w["version"] for w in build["wheels"]}
    packages = {}
    for p in build["msys2"]["packages"]:
        # mingw-w64-x86_64-pango-1.59.0-1 -> pango, 1.59.0
        short = p["name"].removeprefix("mingw-w64-x86_64-")
        packages[short] = p["version"].rsplit("-", 1)[0]

    rows = {}
    for line in table.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) == 6 and cells[2] and re.fullmatch(r"[0-9][\w.+-]*", cells[2] or ""):
            rows[cells[1]] = cells[2]

    # The version a reader would look up, and the pin it must equal.
    expected = {
        "WeasyPrint": wheels["weasyprint"],
        "PyInstaller bootloader": wheels["pyinstaller"],
        "Python": COMPONENTS["weasyprint"]["build"]["python"],
        "Pango": packages["pango"],
        "HarfBuzz": packages["harfbuzz"],
        "GLib": packages["glib2"],
        "Fontconfig": packages["fontconfig"],
        "FreeType": packages["freetype"],
        "Cairo": packages["cairo"],
        "Expat": packages["expat"],
        "libpng": packages["libpng"],
        "Pillow": wheels["pillow"],
        "fontTools": wheels["fonttools"],
        "cffi": wheels["cffi"],
        "cssselect2": wheels["cssselect2"],
        "tinycss2": wheels["tinycss2"],
        "tinyhtml5": wheels["tinyhtml5"],
        "pydyf": wheels["pydyf"],
        "Pyphen": wheels["pyphen"],
        "packaging": wheels["packaging"],
        "pycparser": wheels["pycparser"],
        "webencodings": wheels["webencodings"],
        "zopfli (Python)": wheels["zopfli"],
        "Brotli (Python)": wheels["brotli"],
        "setuptools": wheels["setuptools"],
    }
    missing = sorted(k for k in expected if k not in rows)
    assert not missing, missing
    wrong = {k: (rows[k], v) for k, v in expected.items() if rows[k] != v}
    assert not wrong, wrong


def test_msys2_pins_cover_the_libraries_the_build_copies():
    """Every DLL build.ps1 copies must come from a pinned package.

    This is the regression guard for a real defect: the first pin set named
    `mingw-w64-x86_64-cc-libs` as the source of the C++ runtime, but that
    package is a dependency-only stub of zero bytes, so `libgcc_s_seh-1.dll`,
    `libstdc++-6.dll` and `libwinpthread-1.dll` had no source at all. The
    build copied nothing, silently, and the bundle only worked because the
    build machine happened to have those DLLs on its PATH -- exactly the
    machine-dependent behaviour the pins exist to prevent.
    """
    build = COMPONENTS["weasyprint"]["build"]
    packages = {p["name"] for p in build["msys2"]["packages"]}

    # The DLLs build.ps1 copies that a package name does not spell out, and
    # the package that ships each.
    suppliers = {
        "libgcc_s_seh-1.dll": "mingw-w64-x86_64-libgcc",
        "libstdc++-6.dll": "mingw-w64-x86_64-libstdc++",
        "libwinpthread-1.dll": "mingw-w64-x86_64-libwinpthread",
        "libpango-1.0-0.dll": "mingw-w64-x86_64-pango",
        "libharfbuzz-0.dll": "mingw-w64-x86_64-harfbuzz",
        "libglib-2.0-0.dll": "mingw-w64-x86_64-glib2",
        "libfontconfig-1.dll": "mingw-w64-x86_64-fontconfig",
        "libfreetype-6.dll": "mingw-w64-x86_64-freetype",
        "zlib1.dll": "mingw-w64-x86_64-zlib",
    }
    missing = sorted(p for p in suppliers.values() if p and p not in packages)
    assert not missing, missing

    # cc-libs is a stub whose dependencies ship the files: pinning it and
    # nothing else provides no DLL.
    assert "mingw-w64-x86_64-cc-libs" not in packages

    # The list of DLLs the build copies must be non-empty and must not name a
    # Windows system library, which would shadow the system's own.
    build_ps1 = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    block = re.search(r"\$NativeLibraries = @\((.*?)\n    \)", build_ps1, re.S)
    assert block, "no $NativeLibraries list in build.ps1"
    copied = set(re.findall(r"'([^']+\.dll)'", block.group(1)))
    assert copied, "the build copies no native library"
    for name in copied:
        assert not name.lower().startswith(("api-ms-win", "msvcp140", "vcruntime140",
                                            "ucrtbase", "python3")), name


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
    # The dialog sits between the menu and the emoji font, and comes back.
    assert 'Control="Next" Event="NewDialog" Value="CacheDlg"' in wxs
    assert 'Control="Next" Event="NewDialog" Value="EmojiFontDlg" Order="3"' in wxs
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
              "noto-emoji": "Noto Color Emoji",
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


def test_every_component_without_a_licence_file_pins_its_licence():
    """A component is either an archive holding its licence, or a bare file
    whose licence is pinned by URL. Neither is optional: the bundle ships one
    licence file per component, and build.ps1 stops rather than guess."""
    for name, c in COMPONENTS.items():
        if name == "weasyprint":
            continue
        has_files = bool(c.get("license_files"))
        has_url = bool(c.get("license_url")) and bool(c.get("license_sha256"))
        assert has_files != has_url, name
        if has_url:
            assert re.fullmatch(r"[0-9a-f]{64}", c["license_sha256"]), name
            assert c["version"] in c["license_url"], name


def test_the_build_stages_the_emoji_font():
    """The font is what makes the PDF the same on Windows as on Linux; it has
    to reach the bundle's fonts directory, where emoji_font_path looks."""
    build = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    assert "NotoColorEmoji.ttf" in build
    assert "$Files['noto-emoji']" in build


def test_the_licence_loop_is_driven_by_the_pin_not_by_a_name():
    """Two components now carry a pinned licence URL. A loop that names
    graphviz would ship the emoji font with no licence at all."""
    build = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    assert "$name -eq 'graphviz'" not in build


def test_the_emoji_font_is_a_feature_of_its_own():
    """The font is the one file the user may decline, so it is the one file
    the harvesting glob must not swallow."""
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    # Exclude is a CHILD ELEMENT of Files, not an attribute: wix 5 fails the
    # build with WIX0004 on the attribute form, which is how CI caught it.
    main = re.search(r'<Files Directory="InstallDir" Include="!\(bindpath\.Stage\)\\\*\*">'
                     r'\s*<Exclude Files="([^"]+)"\s*/>\s*</Files>', wxs)
    assert main, "the Main feature must exclude the emoji font from its glob"
    assert main.group(1).endswith(r"fonts\NotoColorEmoji.ttf")
    assert 'Exclude="!(bindpath' not in wxs, "Exclude is an element here, not an attribute"
    assert re.search(r'<Feature Id="EmojiFont"', wxs)
    assert wxs.count("NotoColorEmoji.ttf") == 2      # excluded once, included once


def test_declining_the_font_is_driven_by_a_public_property():
    """EMOJIFONT, like EXPLORERMENU and CACHEMENU: one idiom for a scripted
    install, and the feature level reads it rather than a custom action."""
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    assert re.search(r'<Property Id="EMOJIFONT"[^>]*Secure="yes"', wxs)
    # An MSI tick box sets its property to NULL when unticked, never to "0"
    # -- this file says so itself about EXPLORERMENU. A condition testing
    # = "0" is therefore never true from the dialog, and the box would be
    # decorative. Every other condition here is written the same way.
    assert re.search(r'<Level Value="0" Condition="NOT \(EMOJIFONT = &quot;1&quot;\)"\s*/>', wxs)
    assert 'EMOJIFONT = &quot;0&quot;' not in wxs
    assert 'Property="EMOJIFONT"' in wxs           # the tick box
    assert 'CheckBoxValue="1"' in wxs


def test_the_emoji_dialog_sits_in_the_sequence():
    """A dialog nothing routes to is a dialog the user never sees."""
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    assert '<Dialog Id="EmojiFontDlg"' in wxs
    assert 'Dialog="CacheDlg" Control="Next" Event="NewDialog" Value="EmojiFontDlg"' in wxs
    assert 'Dialog="EmojiFontDlg" Control="Next" Event="NewDialog" Value="VerifyReadyDlg"' in wxs
    assert 'Dialog="EmojiFontDlg" Control="Back" Event="NewDialog" Value="CacheDlg"' in wxs


def test_the_maintenance_flow_is_untouched():
    """The choice is made at install time. Offering it through Change would
    rework how every installation presents itself in Add/Remove Programs."""
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    assert '<Property Id="ARPNOMODIFY" Value="1" />' in wxs
    assert "ChangeButton" not in wxs


def test_the_emoji_font_is_installed_into_the_fonts_directory():
    """md2pdf looks for the font at <bundle>\\fonts\\NotoColorEmoji.ttf. A
    literal Include carries no tree for wix to mirror, so without
    Subdirectory the file landed beside md2pdf.cmd and the colour was lost --
    which the Windows smoke test caught and nothing here did."""
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text(encoding="utf-8")
    feature = wxs.split('<Feature Id="EmojiFont"', 1)[1].split("</Feature>", 1)[0]
    assert 'Subdirectory="fonts"' in feature
    assert "NotoColorEmoji.ttf" in feature
