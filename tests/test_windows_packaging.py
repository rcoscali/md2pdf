"""Static checks of the Windows package sources (packaging/windows)."""

import json
import pathlib
import re

from md2pdf import cli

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


def test_third_party_licence_texts_are_committed():
    licenses = ROOT / "packaging/windows/licenses"
    table = (licenses / "THIRD-PARTY.txt").read_text()
    referenced = set(re.findall(r"[A-Za-z0-9.+-]+\.txt", table))
    built = {f"{name}.txt" for name in COMPONENTS}     # written by build.ps1
    assert referenced - built                          # the table names some
    missing = sorted(f for f in referenced - built if not (licenses / f).is_file())
    assert not missing


def test_launcher_contract():
    cmd = (ROOT / "packaging/windows/md2pdf.cmd").read_text()
    assert "MD2PDF_BUNDLE" in cmd and "PYTHONUTF8=1" in cmd
    assert r"python\python.exe" in cmd and "md2pdf.py" in cmd and "%*" in cmd
    assert "exit /b %ERRORLEVEL%" in cmd
    assert r'python\python.exe" -B ' in cmd       # no __pycache__ left by an uninstall


def test_wix_source_invariants():
    wxs = (ROOT / "packaging/windows/md2pdf.wxs").read_text()
    upgrade = re.search(r'UpgradeCode="([0-9A-Fa-f-]{36})"', wxs)
    assert upgrade, "UpgradeCode must be a literal GUID, never generated"
    assert "MajorUpgrade" in wxs
    assert "CustomAction" not in wxs
    assert wxs.count("<Environment") == 2          # user PATH and system PATH
    assert "python.exe" not in wxs                 # files are harvested, none named
