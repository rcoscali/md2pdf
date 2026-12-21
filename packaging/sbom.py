#!/usr/bin/env python3
"""Write the CycloneDX SBOM of a release, derived from the pins.

The inventory of what md2pdf ships is `packaging/windows/components.json`:
every component there carries its version, the SHA-256 of the file that is
downloaded, its licence as an SPDX expression and where it came from. This
script turns that into CycloneDX 1.6 JSON; it never holds a version of its
own, so a pin and the SBOM cannot disagree.

    python3 packaging/sbom.py dist/md2pdf-1.11.0-sbom.cdx.json

The SBOM describes the self-contained Windows package plus the project
itself. The single file, the deb and the rpm embed nothing: their
dependencies are the system's, and the package manager already declares
them.
"""

import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS = ROOT / "packaging/windows/components.json"
CLI = ROOT / "src/md2pdf/cli.py"

REPOSITORY = "https://github.com/rcoscali/md2pdf"
# The PyPI name `md2pdf` belongs to another project, so `pkg:pypi/md2pdf`
# would name someone else's package: a scanner reading this SBOM would
# attribute their advisories to md2pdf, and md2pdf's to them. The repository
# is what identifies this project.
PURL = "pkg:github/rcoscali/md2pdf"

# Components that are programs rather than libraries. CycloneDX asks for a
# type on every component and the distinction is the only one that matters
# to a reader here.
APPLICATIONS = {"python", "pandoc", "graphviz"}

# The hosts that make a component a PyPI component, matched as hosts.
PYPI_HOSTS = ("pypi.org", "pythonhosted.org")


def version():
    """The version of the release, from the one place that holds it."""
    text = CLI.read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "(.*)"$', text, re.MULTILINE)
    if not match:
        raise SystemExit(f"no __version__ in {CLI}")
    return match.group(1)


def licenses(expression):
    """An SPDX id goes in as an id; anything compound goes in as an expression.

    CycloneDX keeps the two apart: `license.id` must be a single identifier
    from the SPDX list, and a conjunction or a LicenseRef- only validates as
    `expression`. `Bitstream-Vera AND LicenseRef-Arev-Fonts` is the second
    kind.
    """
    if not expression:
        return []
    compound = re.search(r"\s(AND|OR|WITH)\s", expression) or "LicenseRef-" in expression
    if compound:
        return [{"expression": expression}]
    return [{"license": {"id": expression}}]


def from_pypi(*locations):
    """Whether a component comes from PyPI, decided by host.

    `"pythonhosted.org" in url` would be wrong: the name can sit anywhere in
    the string, so https://pythonhosted.org.example.net/x and
    https://example.net/?r=pypi.org would both pass. Only the host decides,
    and a subdomain counts only with the dot in front of it --
    files.pythonhosted.org is PyPI, notpythonhosted.org is not.
    """
    for location in locations:
        if not location:
            continue
        host = (urlparse(location).hostname or "").lower()
        if any(host == known or host.endswith("." + known)
               for known in PYPI_HOSTS):
            return True
    return False


def purl_of(name, release, url, source=""):
    """Where the file comes from says which kind of identifier applies."""
    if from_pypi(url, source):
        return f"pkg:pypi/{name.lower().replace('_', '-')}@{release}"
    purl = f"pkg:generic/{name}@{release}"
    if url:
        # The download URL is what makes a `generic` purl resolvable; without
        # it the identifier says nothing about where the bytes came from.
        return purl + "?download_url=" + url
    return purl


def component(name, release, *, url="", sha256="", license_="", source=""):
    purl = purl_of(name, release, url, source)
    out = {
        "bom-ref": purl,
        "type": "application" if name in APPLICATIONS else "library",
        "name": name,
        "version": release,
        "purl": purl,
    }
    if sha256:
        out["hashes"] = [{"alg": "SHA-256", "content": sha256}]
    if license_:
        out["licenses"] = licenses(license_)
    if url:
        out["externalReferences"] = [{"type": "distribution", "url": url}]
        out["_file"] = url.rsplit("/", 1)[-1]
    return out


def components(pins):
    """Every pinned artefact, each one once.

    A name can be pinned more than once, and the three cases are different:

    - weasyprint is named at the top level for the licence it ships and again
      among the wheels, which is where its file and hash are. One component,
      with both facts.
    - pillow is named twice with the same file and the same hash. One
      component.
    - fonttools is named twice with two different files -- the pure-Python
      wheel the package downloads, and the cp312 wheel PyInstaller bundles.
      Both ship, so both are components; merging them would drop a file from
      the inventory, which is the one thing an SBOM must not do.

    So the unit is the artefact, identified by its hash, and an entry with no
    hash is metadata about the others. Whether two pins of one name *should*
    agree is a question for the pins; an SBOM reports what the release
    contains.
    """
    groups = {}

    def add(entry):
        groups.setdefault(entry["purl"], []).append(entry)

    for name, pin in pins.items():
        add(component(
            name, pin["version"],
            url=pin.get("url", ""), sha256=pin.get("sha256", ""),
            license_=pin.get("license", ""), source=pin.get("source", ""),
        ))

    build = pins["weasyprint"]["build"]
    for wheel in build["wheels"]:
        add(component(wheel["name"], wheel["version"],
                      url=wheel["url"], sha256=wheel["sha256"]))

    repository = build["msys2"]["repository"]
    for package in build["msys2"]["packages"]:
        add(component(package["name"], package["version"],
                      url=f"{repository}/{package['file']}",
                      sha256=package["sha256"]))

    out = []
    for purl in sorted(groups):
        entries = groups[purl]
        artefacts = {}
        for entry in entries:
            if entry.get("hashes"):
                artefacts.setdefault(entry["hashes"][0]["content"], entry)
        metadata = [e for e in entries if not e.get("hashes")]
        chosen = list(artefacts.values()) or metadata[:1]
        for entry in chosen:
            for other in metadata:
                for key, value in other.items():
                    entry.setdefault(key, value)
        # The licence belongs to the project, not to one of its files: two
        # wheels of one version are the same code built twice.
        for entry in entries:
            if entry.get("licenses"):
                for other in chosen:
                    other.setdefault("licenses", entry["licenses"])
                break
        if len(chosen) > 1:
            # Two artefacts share a purl, so the purl cannot be the bom-ref:
            # the file name is what tells them apart.
            for entry in chosen:
                entry["bom-ref"] = f"{purl}#{entry['_file']}"
        out.extend(sorted(chosen, key=lambda e: e["bom-ref"]))

    for entry in out:
        entry.pop("_file", None)
    return out


def timestamp():
    """SOURCE_DATE_EPOCH, when the caller sets it, so a build can repeat."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    when = (datetime.fromtimestamp(int(epoch), timezone.utc) if epoch
            else datetime.now(timezone.utc))
    return when.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sbom(release, pins):
    root = f"{PURL}@v{release}"
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        # Derived from the release, so regenerating the SBOM of a release
        # gives the same document rather than a new identity.
        "serialNumber": "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, root)),
        "version": 1,
        "metadata": {
            "timestamp": timestamp(),
            "tools": {"components": [{
                "type": "application",
                "name": "md2pdf-sbom",
                "version": release,
            }]},
            "component": {
                "bom-ref": root,
                "type": "application",
                "name": "md2pdf",
                "version": release,
                "purl": root,
                "description": "Markdown to PDF through pandoc and a pinned "
                               "WeasyPrint.",
                "licenses": [{"license": {"id": "MIT"}}],
                "externalReferences": [
                    {"type": "vcs", "url": REPOSITORY},
                    {"type": "distribution",
                     "url": f"{REPOSITORY}/releases/tag/v{release}"},
                ],
            },
        },
        "components": components(pins),
    }


def main(argv):
    if len(argv) != 2:
        raise SystemExit(f"usage: {argv[0]} <output.cdx.json>")
    pins = json.loads(COMPONENTS.read_text(encoding="utf-8"))
    document = sbom(version(), pins)
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(f"{out}: {len(document['components'])} components")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
