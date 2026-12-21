"""The SBOM says exactly what the pins say, and names the project correctly."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from md2pdf import cli

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "packaging" / "sbom.py"
PINS = json.loads((ROOT / "packaging/windows/components.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sbom_module():
    spec = importlib.util.spec_from_file_location("sbom", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def document(sbom_module):
    return sbom_module.sbom(cli.__version__, PINS)


def test_the_document_is_a_cyclonedx_bom(document):
    assert document["bomFormat"] == "CycloneDX"
    assert document["specVersion"] == "1.6"
    assert document["version"] == 1
    assert re.fullmatch(r"urn:uuid:[0-9a-f-]{36}", document["serialNumber"])
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",
                        document["metadata"]["timestamp"])


def test_the_project_is_named_by_its_repository_not_by_the_pypi_name(document):
    """`pkg:pypi/md2pdf` is another project: see the note in sbom.py."""
    root = document["metadata"]["component"]
    assert root["purl"] == f"pkg:github/rcoscali/md2pdf@v{cli.__version__}"
    assert root["version"] == cli.__version__
    assert root["bom-ref"] == root["purl"]
    assert root["licenses"] == [{"license": {"id": "MIT"}}]
    assert "pypi" not in root["purl"]


def test_the_version_of_the_sbom_follows_the_tool(sbom_module):
    """The release's SBOM is the release's, whoever asks for it."""
    assert sbom_module.version() == cli.__version__


def test_every_pinned_component_is_in_the_sbom(document):
    named = {(c["name"], c["version"]) for c in document["components"]}
    for name, pin in PINS.items():
        assert (name, pin["version"]) in named, name
    build = PINS["weasyprint"]["build"]
    for wheel in build["wheels"]:
        assert (wheel["name"], wheel["version"]) in named, wheel["name"]
    for package in build["msys2"]["packages"]:
        assert (package["name"], package["version"]) in named, package["name"]


def test_every_pinned_file_is_in_the_sbom_with_its_hash(document):
    """A component without its hash is an inventory entry nobody can check.

    The pins are the reference: every SHA-256 they name must be in the SBOM,
    and the SBOM must name no other -- an inventory that invents a file is as
    wrong as one that loses one.
    """
    build = PINS["weasyprint"]["build"]
    pinned = {p["sha256"] for p in list(PINS.values()) + build["wheels"]
              + build["msys2"]["packages"] if "sha256" in p}

    listed = set()
    for component in document["components"]:
        assert component["hashes"], component["name"]
        for entry in component["hashes"]:
            assert entry["alg"] == "SHA-256"
            assert re.fullmatch(r"[0-9a-f]{64}", entry["content"])
            listed.add(entry["content"])

    assert listed == pinned


def test_one_name_pinned_twice_for_one_file_is_one_component(document):
    """weasyprint and pillow are named twice and ship one file each."""
    for name in ("weasyprint", "pillow"):
        component, = [c for c in document["components"] if c["name"] == name]
        # The licence comes from the top-level pin; weasyprint's file and hash
        # come from the wheel, where they are.
        assert component["licenses"] == [{"license": {"id": PINS[name]["license"]}}]
        assert component["hashes"]
        assert component["bom-ref"] == component["purl"]


def test_one_name_pinned_twice_for_two_files_is_two_components(document):
    """fonttools ships twice: the pure-Python wheel and the cp312 one.

    Merging them on their shared purl would drop a file that the package
    actually carries, so each file is its own component and the file name is
    what tells the two bom-refs apart.
    """
    entries = [c for c in document["components"] if c["name"] == "fonttools"]
    assert len(entries) == 2
    assert {c["purl"] for c in entries} == {"pkg:pypi/fonttools@4.69.1"}
    assert {c["bom-ref"] for c in entries} == {
        "pkg:pypi/fonttools@4.69.1#fonttools-4.69.1-py3-none-any.whl",
        "pkg:pypi/fonttools@4.69.1#fonttools-4.69.1-cp312-cp312-win_amd64.whl",
    }
    assert len({c["hashes"][0]["content"] for c in entries}) == 2
    # The licence is the project's, so it is on both files.
    for component in entries:
        assert component["licenses"] == [{"license": {"id": "MIT"}}]


def test_the_bom_refs_are_unique(document):
    refs = [c["bom-ref"] for c in document["components"]]
    assert len(refs) == len(set(refs))


def test_the_internals_of_the_generator_do_not_leak(document):
    """The file name is carried between steps under `_file`; it must not ship."""
    for component in document["components"]:
        assert not [key for key in component if key.startswith("_")]


def test_a_wheel_is_a_pypi_purl_and_an_msys2_package_a_generic_one(document):
    by_name = {c["name"]: c for c in document["components"]}
    assert by_name["cffi"]["purl"].startswith("pkg:pypi/cffi@")
    pango = by_name["mingw-w64-x86_64-pango"]
    assert pango["purl"].startswith("pkg:generic/mingw-w64-x86_64-pango@")
    # A generic purl says nothing about where the bytes came from without it.
    assert "?download_url=https://repo.msys2.org/" in pango["purl"]


def test_pypi_is_recognised_by_host_and_not_by_substring(sbom_module):
    """A host name inside a URL is not the URL's host.

    CodeQL flagged the first version of this, rightly: `"pythonhosted.org" in
    url` accepts a look-alike domain and a query string that merely mentions
    it. The pins are trusted input, so nothing was exploitable here, but the
    test pins the shape of the check rather than its result.
    """
    assert sbom_module.from_pypi("https://pypi.org/project/WeasyPrint/67.0/")
    assert sbom_module.from_pypi(
        "https://files.pythonhosted.org/packages/a9/ba/x-0.1-py3-none-any.whl")

    # The name is there, the host is not.
    assert not sbom_module.from_pypi("https://pythonhosted.org.example.net/x")
    assert not sbom_module.from_pypi("https://example.net/?r=pypi.org")
    assert not sbom_module.from_pypi("https://example.net/pypi.org/x")
    assert not sbom_module.from_pypi("https://notpythonhosted.org/x")
    assert not sbom_module.from_pypi("https://repo.msys2.org/mingw/mingw64/x")
    assert not sbom_module.from_pypi("", None)
    assert not sbom_module.from_pypi()


def test_a_look_alike_host_does_not_become_a_pypi_purl(sbom_module):
    """The check governs the kind of identifier, so get it wrong and the
    component is named as something it is not."""
    assert sbom_module.purl_of("x", "1.0", "https://files.pythonhosted.org/x.whl") \
        == "pkg:pypi/x@1.0"
    assert sbom_module.purl_of("x", "1.0", "https://pythonhosted.org.example.net/x.whl") \
        == "pkg:generic/x@1.0?download_url=https://pythonhosted.org.example.net/x.whl"


def test_an_underscore_in_a_wheel_name_becomes_a_dash_in_its_purl(document):
    """PyPI normalises the name; the file keeps the underscore."""
    hooks, = [c for c in document["components"]
              if c["name"] == "pyinstaller_hooks_contrib"]
    assert hooks["purl"].startswith("pkg:pypi/pyinstaller-hooks-contrib@")


def test_a_compound_licence_goes_in_as_an_expression(sbom_module, document):
    """CycloneDX validates `A AND B` only as an expression, never as an id."""
    fonts, = [c for c in document["components"] if c["name"] == "dejavu-fonts"]
    assert fonts["licenses"] == [
        {"expression": "Bitstream-Vera AND LicenseRef-Arev-Fonts"}]
    assert sbom_module.licenses("MIT") == [{"license": {"id": "MIT"}}]
    assert sbom_module.licenses("MIT OR Apache-2.0") == [
        {"expression": "MIT OR Apache-2.0"}]
    assert sbom_module.licenses("LicenseRef-Arev-Fonts") == [
        {"expression": "LicenseRef-Arev-Fonts"}]
    assert sbom_module.licenses("") == []


def test_the_sbom_of_a_release_is_always_the_same_document(sbom_module, monkeypatch):
    """Regenerating a release's SBOM must not give it a new identity."""
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "0")
    first = sbom_module.sbom("1.11.0", PINS)
    second = sbom_module.sbom("1.11.0", PINS)
    assert first == second
    assert first["metadata"]["timestamp"] == "1970-01-01T00:00:00Z"
    assert sbom_module.sbom("1.11.1", PINS)["serialNumber"] != first["serialNumber"]


def test_the_script_writes_the_file_it_is_given(sbom_module, tmp_path, capsys):
    out = tmp_path / "nested" / "md2pdf-sbom.cdx.json"
    assert sbom_module.main(["sbom.py", str(out)]) == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert written["bomFormat"] == "CycloneDX"
    assert str(len(written["components"])) in capsys.readouterr().out


def test_the_script_says_how_to_call_it(sbom_module):
    with pytest.raises(SystemExit, match="usage"):
        sbom_module.main(["sbom.py"])


def test_the_release_workflow_builds_the_sbom_and_lists_it(document):
    """A release that forgets the SBOM, or leaves it out of SHA256SUMS."""
    workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "python3 packaging/sbom.py" in workflow
    assert '"dist/md2pdf-$v-sbom.cdx.json"' in workflow
    checksums, = [line for line in workflow.splitlines()
                  if "sha256sum" in line and "SHA256SUMS" in line]
    assert "*-sbom.cdx.json" in checksums


def test_the_readme_and_the_policy_name_the_sbom(document):
    """The inventory is only useful to someone who knows it is published."""
    for name in ("README.md", "SECURITY.md", "RELEASE.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "sbom.cdx.json" in text, name
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "pkg:github/rcoscali/md2pdf@vX.Y.Z" in readme
