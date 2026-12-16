#!/usr/bin/env python3
"""Write the WinGet manifests of one md2pdf release from its MSI.

    make-manifests.py MSI OUT_DIR [--identifier rcoscali.md2pdf]

Writes the three files microsoft/winget-pkgs expects for a version:

    OUT_DIR/rcoscali.md2pdf.yaml                    the version, and the locale
    OUT_DIR/rcoscali.md2pdf.locale.en-US.yaml       and installer files it names
    OUT_DIR/rcoscali.md2pdf.installer.yaml

Everything the catalogue can check is read from the MSI rather than typed
here: ProductCode, UpgradeCode, ProductVersion, ProductName and Manufacturer
come from its Property table, and InstallerSha256 from the file itself. The
descriptions and URLs are the only authored fields, so that a new release
needs no edit of this script.

Reading the Property table needs msitools (msiinfo) on Linux and Windows
Installer (msi.dll) on Windows. Install msitools on Debian or Ubuntu with
`apt-get install msitools`.

The manifests are what `winget validate --manifest` and
`winget install --manifest` take on Windows; see RELEASE.md.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

IDENTIFIER = "rcoscali.md2pdf"
LOCALE = "en-US"
MONIKER = "md2pdf"
COMMAND = "md2pdf"
REPOSITORY = "https://github.com/rcoscali/md2pdf"
MANIFEST_VERSION = "1.9.0"


def die(message: str) -> None:
    sys.exit(f"make-manifests.py: {message}")


def msi_properties(msi: Path) -> dict[str, str]:
    """The Property table of the MSI.

    On Linux this is msitools' `msiinfo export`; on Windows there is no
    msitools, so it is Windows Installer's own database API through msi.dll.
    The workflow that validates the manifests runs on Windows and the
    release is built there, so both paths are used in practice.
    """
    if shutil.which("msiinfo") is not None:
        return _msitools_properties(msi)
    if sys.platform == "win32":
        return _win32_properties(msi)
    die("msiinfo not found; install msitools (apt-get install msitools)")


def _msitools_properties(msi: Path) -> dict[str, str]:
    out = subprocess.run(
        ["msiinfo", "export", str(msi), "Property"],
        check=True, capture_output=True, text=True,
    ).stdout
    properties: dict[str, str] = {}
    # The export is a stream: a header line, then "name<TAB>value" pairs. The
    # value may hold a tab of its own, hence the split on the first one only.
    for line in out.splitlines():
        name, tab, value = line.partition("\t")
        if tab and name:
            properties[name] = value
    return properties


def _win32_properties(msi: Path) -> dict[str, str]:
    """The same table, through msi.dll (Windows Installer).

    MsiOpenDatabase / MsiDatabaseOpenView / MsiViewFetch + MsiRecordGetString,
    which is what `msiinfo export` implements on top of libmsi. Handles are
    closed in the finally blocks, since a leaked handle keeps the file open.
    """
    import ctypes
    from ctypes import wintypes

    msi_dll = ctypes.WinDLL("msi")
    # MSIDBOPEN_READONLY: the 32-bit 0, cast to the LPCWSTR the API expects.
    open_readonly = ctypes.cast(0, wintypes.LPCWSTR)
    no_more_items = 259

    for name, argtypes, restype in (
        ("MsiOpenDatabaseW", [wintypes.LPCWSTR, wintypes.LPCWSTR,
                              ctypes.POINTER(wintypes.UINT)], wintypes.UINT),
        ("MsiDatabaseOpenViewW", [wintypes.UINT, wintypes.LPCWSTR,
                                  ctypes.POINTER(wintypes.UINT)], wintypes.UINT),
        ("MsiViewExecute", [wintypes.UINT, wintypes.UINT], wintypes.UINT),
        ("MsiViewFetch", [wintypes.UINT, ctypes.POINTER(wintypes.UINT)], wintypes.UINT),
        ("MsiRecordGetStringW", [wintypes.UINT, wintypes.UINT, wintypes.LPWSTR,
                                 ctypes.POINTER(wintypes.DWORD)], wintypes.UINT),
        ("MsiCloseHandle", [wintypes.UINT], wintypes.UINT),
    ):
        function = getattr(msi_dll, name)
        function.argtypes = argtypes
        function.restype = restype

    def record_string(record: int, field: int) -> str:
        # The size query answers ERROR_MORE_DATA (234) and fills `size` with
        # the length the value needs; only a real error is anything else.
        more_data = 234
        size = wintypes.DWORD(0)
        result = msi_dll.MsiRecordGetStringW(record, field, None, ctypes.byref(size))
        if result not in (0, more_data):
            return ""
        # On input pcchValueBuf is the buffer's capacity in characters, the
        # terminator included: passing the length alone asks for one character
        # too few and every value comes back ERROR_MORE_DATA.
        capacity = wintypes.DWORD(size.value + 1)
        buffer = ctypes.create_unicode_buffer(capacity.value)
        if msi_dll.MsiRecordGetStringW(record, field, buffer,
                                       ctypes.byref(capacity)) != 0:
            return ""
        return buffer.value

    properties: dict[str, str] = {}
    database = wintypes.UINT(0)
    result = msi_dll.MsiOpenDatabaseW(str(msi), open_readonly, ctypes.byref(database))
    if result != 0:
        die(f"MsiOpenDatabase failed on {msi} (error {result})")
    try:
        view = wintypes.UINT(0)
        result = msi_dll.MsiDatabaseOpenViewW(
            database, "SELECT `Property`, `Value` FROM `Property`", ctypes.byref(view))
        if result != 0:
            die(f"MsiDatabaseOpenView failed on {msi} (error {result})")
        try:
            result = msi_dll.MsiViewExecute(view, 0)
            if result != 0:
                die(f"MsiViewExecute failed on {msi} (error {result})")
            while True:
                record = wintypes.UINT(0)
                result = msi_dll.MsiViewFetch(view, ctypes.byref(record))
                if result == no_more_items:
                    break
                if result != 0:
                    die(f"MsiViewFetch failed on {msi} (error {result})")
                try:
                    properties[record_string(record, 1)] = record_string(record, 2)
                finally:
                    msi_dll.MsiCloseHandle(record)
        finally:
            msi_dll.MsiCloseHandle(view)
    finally:
        msi_dll.MsiCloseHandle(database)
    if not properties:
        die(f"read no rows from the Property table of {msi}")
    return properties


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def yaml_string(value: str) -> str:
    """A YAML scalar that always reads back as the same string.

    Quoted rather than plain: an unquoted 2026-12-16 reads as a date in most
    parsers, and the installer schema wants a string.
    """
    if "'" in value or "\\" in value:
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return f"'{value}'"


def schema_header(kind: str) -> str:
    """The two comment lines each manifest opens with.

    The `yaml-language-server` one is not decoration: `winget validate` runs
    a full validation, which reports a manifest without it as a schema-header
    warning, and it fails on warnings. `kind` is the kind the schema URL names,
    which is the ManifestType spelled exactly: `defaultLocale`, not
    `defaultlocale`, or `winget validate` stops on "Unsupported
    ManifestType: defaultlocale".
    """
    url = f"https://aka.ms/winget-manifest.{kind}.{MANIFEST_VERSION}.schema.json"
    return (
        f"# yaml-language-server: $schema={url}\n"
        "# Generated by packaging/winget/make-manifests.py: do not edit.\n"
    )


def version_manifest(identifier: str, version: str) -> str:
    return (
        f"{schema_header('version')}"
        f"PackageIdentifier: {identifier}\n"
        f"PackageVersion: {version}\n"
        f"DefaultLocale: {LOCALE}\n"
        "ManifestType: version\n"
        f"ManifestVersion: {MANIFEST_VERSION}\n"
    )


def locale_manifest(identifier: str, version: str, properties: dict[str, str]) -> str:
    """The en-US default locale, from the fields the MSI states about itself."""
    publisher = properties["Manufacturer"]
    name = properties["ProductName"]
    tag = f"v{version}"
    description = (
        f"{name} converts Markdown to PDF through pandoc and a pinned "
        "WeasyPrint. It produces a linked table of contents, working internal "
        "links and \"page N / total\" footers, and renders DOT, Mermaid, "
        "PlantUML and ASCII-tree diagrams, highlighted code and math formulas. "
        "The whole tool is a single Python file with no runtime dependency "
        "beyond the standard library."
    )
    return (
        f"{schema_header('defaultLocale')}"
        f"PackageIdentifier: {identifier}\n"
        f"PackageVersion: {version}\n"
        f"PackageLocale: {LOCALE}\n"
        f"Publisher: {publisher}\n"
        "PublisherUrl: https://github.com/rcoscali\n"
        f"PublisherSupportUrl: {REPOSITORY}/issues\n"
        f"PackageName: {name}\n"
        f"PackageUrl: {REPOSITORY}\n"
        "License: MIT\n"
        f"LicenseUrl: {REPOSITORY}/blob/main/LICENSE\n"
        f"Copyright: Copyright (c) {datetime.date.today().year} {publisher}\n"
        "ShortDescription: Markdown to PDF with diagrams, math and a linked table of contents\n"
        "Description: >-\n"
        f"  {_fold(description)}\n"
        f"Moniker: {MONIKER}\n"
        "Tags:\n"
        "- markdown\n- pdf\n- pandoc\n- weasyprint\n- converter\n- cli\n"
        f"ReleaseNotesUrl: {REPOSITORY}/releases/tag/{tag}\n"
        "ManifestType: defaultLocale\n"
        f"ManifestVersion: {MANIFEST_VERSION}\n"
    )


def _fold(text: str, width: int = 76) -> str:
    """Break prose on spaces so no line runs past `width`, indented by two.

    YAML folds it back into one string; the break only keeps the generated
    file readable in a diff.
    """
    lines: list[str] = []
    current = ""
    for word in text.split():
        if current and len(current) + 1 + len(word) > width:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}" if current else word
    if current:
        lines.append(current)
    return "\n  ".join(lines)


def installer_manifest(
    identifier: str,
    version: str,
    properties: dict[str, str],
    msi: Path,
    digest: str,
    release_date: datetime.date,
) -> str:
    return (
        f"{schema_header('installer')}"
        f"PackageIdentifier: {identifier}\n"
        f"PackageVersion: {version}\n"
        "Platform:\n- Windows.Desktop\n"
        # 10.0.0.0 rather than a build number: the MSI installs on Windows 10
        # and later, and no dependency of the bundle needs a newer build.
        "MinimumOSVersion: 10.0.0.0\n"
        # wix: let Windows Installer handle the MSI. The package is
        # perUserOrMachine, so WinGet passes ALLUSERS=2 and MSIINSTALLPERUSER=1
        # for the user scope below, which is the MSI's own preselected default.
        "InstallerType: wix\n"
        "Scope: user\n"
        "InstallModes:\n- interactive\n- silent\n- silentWithProgress\n"
        "UpgradeBehavior: install\n"
        f"Commands:\n- {COMMAND}\n"
        f"ReleaseDate: {yaml_string(release_date.isoformat())}\n"
        "Installers:\n"
        "- Architecture: x64\n"
        f"  InstallerUrl: {REPOSITORY}/releases/download/v{version}/{msi.name}\n"
        f"  InstallerSha256: {digest}\n"
        f"  ProductCode: {yaml_string(properties['ProductCode'])}\n"
        "  AppsAndFeaturesEntries:\n"
        f"  - UpgradeCode: {yaml_string(properties['UpgradeCode'])}\n"
        "ManifestType: installer\n"
        f"ManifestVersion: {MANIFEST_VERSION}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("msi", type=Path, help="the release's md2pdf-X.Y.Z-windows-x64.msi")
    parser.add_argument("out", type=Path, help="directory to write the three files to")
    parser.add_argument("--identifier", default=IDENTIFIER,
                        help=f"WinGet package identifier (default {IDENTIFIER})")
    parser.add_argument("--release-date", default=datetime.date.today().isoformat(),
                        help="ISO date of the release (default today)")
    args = parser.parse_args()

    msi = args.msi
    if not msi.is_file():
        die(f"{msi} is not a file")
    properties = msi_properties(msi)
    for required in ("ProductCode", "UpgradeCode", "ProductVersion",
                     "ProductName", "Manufacturer"):
        if required not in properties:
            # Name what was read: an empty Property table and a table whose
            # names differ are both "missing ProductCode" otherwise.
            die(f"{msi} has no {required} property "
                f"(read: {', '.join(sorted(properties)) or 'nothing'})")
    version = properties["ProductVersion"]
    if msi.name != f"md2pdf-{version}-windows-x64.msi":
        die(f"{msi.name} does not name the version of its Property table ({version})")
    release_date = datetime.date.fromisoformat(args.release_date)

    digest = sha256(msi)
    args.out.mkdir(parents=True, exist_ok=True)
    written = {
        f"{args.identifier}.yaml":
            version_manifest(args.identifier, version),
        f"{args.identifier}.locale.{LOCALE}.yaml":
            locale_manifest(args.identifier, version, properties),
        f"{args.identifier}.installer.yaml":
            installer_manifest(args.identifier, version, properties, msi,
                               digest, release_date),
    }
    for name, text in written.items():
        path = args.out / name
        path.write_text(text, encoding="utf-8")
        print(path)


if __name__ == "__main__":
    main()
