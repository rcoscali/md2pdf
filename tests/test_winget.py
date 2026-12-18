import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf.cli import __version__

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = str(ROOT / "packaging" / "winget" / "make-manifests.py")

pytestmark = pytest.mark.skipif(shutil.which("msiinfo") is None,
                                reason="msitools not installed")


def _msi(tmp_path, version, product_code, upgrade_code,
         name=None, manufacturer="Rémi Cohen-Scali"):
    """An MSI-shaped file whose Property table msiinfo will read back.

    Built with `msibuild`, so the test needs no Windows and no WiX: what the
    generator reads is the Property table, and this is a real one.
    """
    msi = tmp_path / (name or f"md2pdf-{version}-windows-x64.msi")
    rows = "\n".join(f"{k}\t{v}" for k, v in (
        ("ProductName", "md2pdf"),
        ("ProductVersion", version),
        ("ProductCode", product_code),
        ("UpgradeCode", upgrade_code),
        ("Manufacturer", manufacturer),
    ))
    table = tmp_path / "Property.idt"
    # An IDT is tab-separated: a title row, a column-type row, then the rows.
    table.write_text(
        "Property\tValue\n"
        "s72\tl0\n"
        "Property\tProperty\n"
        f"{rows}\n", encoding="utf-8")
    # msibuild names the table after the file, without extension: no ":Property"
    # suffix, and the file must be named Property.idt.
    subprocess.run(["msibuild", str(msi), "-i", str(table)],
                   check=True, capture_output=True, text=True)
    return msi


def _generate(tmp_path, msi, *args):
    out = tmp_path / "out"
    subprocess.run([sys.executable, GENERATOR, str(msi), str(out), *args],
                   check=True, capture_output=True, text=True)
    return out


def test_the_three_files_are_named_after_the_identifier(tmp_path):
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi)
    assert sorted(p.name for p in out.iterdir()) == [
        "rcoscali.md2pdf.installer.yaml",
        "rcoscali.md2pdf.locale.en-US.yaml",
        "rcoscali.md2pdf.yaml",
    ]


def test_identifiers_and_version_agree_across_the_three_files(tmp_path):
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi)
    texts = [p.read_text(encoding="utf-8") for p in out.iterdir()]
    for text in texts:
        assert "PackageIdentifier: rcoscali.md2pdf" in text
        assert "PackageVersion: 9.9.9" in text
        assert "ManifestVersion: 1.9.0" in text
    types = sorted(line.split(": ")[1] for text in texts
                   for line in text.splitlines() if line.startswith("ManifestType:"))
    assert types == ["defaultLocale", "installer", "version"]


def test_the_codes_come_from_the_msi_property_table(tmp_path):
    msi = _msi(tmp_path, "9.9.9", "{11111111-2222-3333-4444-555555555555}",
               "{66666666-7777-8888-9999-AAAAAAAAAAAA}")
    out = _generate(tmp_path, msi)
    installer = (out / "rcoscali.md2pdf.installer.yaml").read_text(encoding="utf-8")
    assert "{11111111-2222-3333-4444-555555555555}" in installer   # ProductCode
    assert "{66666666-7777-8888-9999-AAAAAAAAAAAA}" in installer   # UpgradeCode
    locale = (out / "rcoscali.md2pdf.locale.en-US.yaml").read_text(encoding="utf-8")
    # The publisher and the name are the MSI's, not this script's.
    assert "Publisher: Rémi Cohen-Scali" in locale
    assert "PackageName: md2pdf" in locale


def test_the_installer_url_and_the_sha_name_the_file_that_was_read(tmp_path):
    import hashlib
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi)
    installer = (out / "rcoscali.md2pdf.installer.yaml").read_text(encoding="utf-8")
    expected = hashlib.sha256(msi.read_bytes()).hexdigest().upper()
    assert f"InstallerSha256: {expected}" in installer
    assert ("InstallerUrl: https://github.com/rcoscali/md2pdf/releases/download/"
            "v9.9.9/md2pdf-9.9.9-windows-x64.msi") in installer
    assert "Architecture: x64" in installer
    assert "InstallerType: wix" in installer


def test_a_file_whose_name_disagrees_with_its_version_is_refused(tmp_path):
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}",
               name="md2pdf-1.2.3-windows-x64.msi")
    result = subprocess.run([sys.executable, GENERATOR, str(msi), str(tmp_path / "out")],
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert "does not name the version" in result.stderr


def test_the_release_date_is_a_quoted_string(tmp_path):
    # An unquoted 2026-12-16 reads as a date in YAML, and the installer
    # schema wants a string. The quotes are what keep it one.
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi, "--release-date", "2026-12-16")
    installer = (out / "rcoscali.md2pdf.installer.yaml").read_text(encoding="utf-8")
    assert "ReleaseDate: '2026-12-16'" in installer


def test_each_manifest_opens_with_the_schema_header_it_belongs_to(tmp_path):
    # `winget validate` runs a full validation: a manifest with no
    # yaml-language-server comment above its root node is reported as a
    # schema-header warning, and the command fails on warnings.
    msi = _msi(tmp_path, "9.9.9", "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi)
    kinds = {}
    for path in out.iterdir():
        text = path.read_text(encoding="utf-8")
        first, second = text.splitlines()[:2]
        match = re.fullmatch(
            r"# yaml-language-server: \$schema="
            r"https://aka\.ms/winget-manifest\.([A-Za-z]+)\.(1\.9\.0)\.schema\.json",
            first)
        assert match, f"{path.name}: {first}"
        assert second.startswith("# Generated by")
        manifest_type = next(line.split(": ")[1] for line in text.splitlines()
                             if line.startswith("ManifestType:"))
        # The URL names the ManifestType exactly, `defaultLocale` included:
        # winget lowercases nothing before resolving it.
        assert match.group(1) == manifest_type
        assert match.group(2) == "1.9.0"
        kinds[manifest_type] = first
    assert sorted(kinds) == ["defaultLocale", "installer", "version"]


def test_the_manifests_of_the_repository_version_can_be_regenerated(tmp_path):
    # The committed manifests under packaging/winget/ are the generator's
    # output for the release they name; this is what keeps them from drifting
    # apart. They name the last release whose MSI exists: they are generated
    # from it, after the release, so the commit that bumps __version__ (and
    # the tag the release workflow tests) still holds the previous ones.
    committed = ROOT / "packaging" / "winget" / "manifests"
    if not committed.is_dir():
        pytest.skip("no manifests committed yet")
    named = re.search(r"^PackageVersion: (\S+)$",
                      (committed / "rcoscali.md2pdf.yaml").read_text(encoding="utf-8"),
                      re.M).group(1)
    as_tuple = lambda v: tuple(int(part) for part in v.split("."))
    assert as_tuple(named) <= as_tuple(__version__), (
        f"the manifests name {named}, a release after this one ({__version__})")
    msi = _msi(tmp_path, named, "{AAAA}", "{BBBB}")
    out = _generate(tmp_path, msi, "--release-date",
                    (committed / "rcoscali.md2pdf.installer.yaml")
                    .read_text(encoding="utf-8").split("ReleaseDate: '")[1][:10])
    for path in sorted(out.iterdir()):
        expected = (committed / path.name).read_text(encoding="utf-8")
        actual = path.read_text(encoding="utf-8")
        # The codes and the hash are the ones of the throwaway MSI here; the
        # rest, which is what an edit of the script can break, must agree.
        strip = lambda t: [line for line in t.splitlines()
                           if not line.startswith(("  InstallerSha256:",
                                                   "  ProductCode:",
                                                   "  - UpgradeCode:"))]
        assert strip(actual) == strip(expected), path.name
