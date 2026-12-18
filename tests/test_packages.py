import shutil
import subprocess
from pathlib import Path

import pytest

from md2pdf.cli import __version__

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("nfpm") is None, reason="nfpm not installed")


@pytest.fixture(scope="module")
def packages(tmp_path_factory):
    out = tmp_path_factory.mktemp("packages")
    subprocess.run([str(ROOT / "packaging" / "build-packages.sh"), str(out)],
                   check=True, capture_output=True, text=True)
    debs, rpms = sorted(out.glob("*.deb")), sorted(out.glob("*.rpm"))
    assert [p.name for p in debs] == [f"md2pdf_{__version__}-1_all.deb"]
    assert [p.name for p in rpms] == [f"md2pdf-{__version__}-1.noarch.rpm"]
    return debs[0], rpms[0]


def _run(*cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


@pytest.mark.skipif(shutil.which("dpkg-deb") is None, reason="dpkg-deb not installed")
def test_deb_metadata_and_contents(packages):
    deb = str(packages[0])
    assert _run("dpkg-deb", "-f", deb, "Version").strip() == f"{__version__}-1"
    assert _run("dpkg-deb", "-f", deb, "Architecture").strip() == "all"
    depends = _run("dpkg-deb", "-f", deb, "Depends")
    for dep in ("python3 (>= 3.10)", "pandoc", "python3-venv"):
        assert dep in depends
    listing = _run("dpkg-deb", "-c", deb)
    assert any(line.startswith("-rwxr-xr-x") and line.endswith("./usr/bin/md2pdf")
               for line in listing.splitlines())
    for page in ("man1/md2pdf.1.gz", "man7/md2pdf.7.gz"):
        assert any(line.endswith(f"./usr/share/man/{page}") for line in listing.splitlines()), page
    # The documents are compressed; the licences are not.
    for doc in ("README.md.gz", "CHANGELOG.md.gz", "LICENSE", "LICENSE-docs"):
        assert any(line.endswith(f"./usr/share/doc/md2pdf/{doc}") for line in listing.splitlines()), doc
    assert not any(line.endswith(("/README.md", "/CHANGELOG.md")) for line in listing.splitlines())


@pytest.mark.skipif(shutil.which("rpm") is None, reason="rpm not installed")
def test_rpm_metadata_and_contents(packages):
    rpm = str(packages[1])
    requires = _run("rpm", "-qp", "--requires", rpm).splitlines()
    assert "python3 >= 3.10" in requires and "pandoc" in requires
    files = _run("rpm", "-qlp", rpm).splitlines()
    assert "/usr/bin/md2pdf" in files
    assert "/usr/share/man/man1/md2pdf.1.gz" in files
    assert "/usr/share/man/man7/md2pdf.7.gz" in files
    assert "/usr/share/doc/md2pdf/README.md.gz" in files
    assert "/usr/share/doc/md2pdf/CHANGELOG.md.gz" in files
    assert "/usr/share/doc/md2pdf/README.md" not in files
