import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from md2pdf.cli import __version__

ROOT = Path(__file__).resolve().parents[1]
BUILD_REPO = str(ROOT / "packaging" / "repo" / "build-repo.sh")
TOOLS = ("nfpm", "apt-ftparchive", "createrepo_c", "rpmsign", "rpmkeys", "gpg")
URL = "https://packages.example.invalid/md2pdf"
DEB = f"md2pdf_{__version__}-1_all.deb"
RPM = f"md2pdf-{__version__}-1.noarch.rpm"

pytestmark = pytest.mark.skipif(any(shutil.which(t) is None for t in TOOLS),
                                reason="repository tools not installed")


def _run(*cmd, env=None, check=True):
    return subprocess.run(cmd, check=check, capture_output=True, text=True, env=env)


@pytest.fixture(scope="module")
def keyring(tmp_path_factory):
    home = tmp_path_factory.mktemp("gnupg")
    home.chmod(0o700)
    env = {**os.environ, "GNUPGHOME": str(home)}
    _run("gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "",
         "--quick-gen-key", "md2pdf test <test@example.invalid>", "ed25519", "sign", "never",
         env=env)
    listing = _run("gpg", "--with-colons", "--list-secret-keys", env=env).stdout
    fpr = next(line.split(":")[9] for line in listing.splitlines() if line.startswith("fpr:"))
    yield env, fpr
    subprocess.run(["gpgconf", "--kill", "gpg-agent"], env=env, check=False)


@pytest.fixture(scope="module")
def packages(tmp_path_factory):
    out = tmp_path_factory.mktemp("pkgs")
    _run(str(ROOT / "packaging" / "build-packages.sh"), str(out))
    return out


@pytest.fixture(scope="module")
def site(tmp_path_factory, keyring, packages):
    env, fpr = keyring
    out = tmp_path_factory.mktemp("site") / "site"
    _run(BUILD_REPO, str(packages), str(out),
         env={**env, "MD2PDF_REPO_KEY": fpr, "MD2PDF_REPO_URL": URL + "/"})
    return out


def test_layout(site):
    for rel in ("index.html", "md2pdf.asc",
                f"apt/{DEB}", "apt/Packages", "apt/Packages.gz",
                "apt/Release", "apt/InRelease", "apt/Release.gpg",
                f"rpm/{RPM}", "rpm/md2pdf.repo",
                "rpm/repodata/repomd.xml", "rpm/repodata/repomd.xml.asc"):
        assert (site / rel).is_file(), rel
    release = (site / "apt" / "Release").read_text()
    assert " Packages\n" in release and " Packages.gz\n" in release
    assert " Release\n" not in release


def test_directory_listings(site):
    apt = (site / "apt" / "index.html").read_text()
    assert f'<a href="{DEB}">' in apt and '<a href="InRelease">' in apt
    assert "index.html" not in apt
    rpm = (site / "rpm" / "index.html").read_text()
    assert f'<a href="{RPM}">' in rpm and '<a href="md2pdf.repo">' in rpm
    assert '<a href="repodata/">' in rpm
    assert "index.html" not in (site / "apt" / "Release").read_text()


def test_screenshots_are_published(site):
    images = site / "images"
    gallery = (images / "screenshots.html").read_text()
    thumbs = sorted({p.name for p in images.glob("*.jpg")})
    assert thumbs, "no screenshot published"
    for name in thumbs:
        assert f'href="{name}"' in gallery, name
        assert f'src="{name}"' in gallery, name
    assert (images / "screenshots.md").is_file()
    assert '<a href="screenshots.html">' in (images / "index.html").read_text()
    assert f'<a href="{URL}/images/screenshots.html">' in (site / "index.html").read_text()


def test_metadata_signatures(site, keyring):
    env, fpr = keyring
    shown = _run("gpg", "--with-colons", "--show-keys", str(site / "md2pdf.asc"), env=env).stdout
    assert f"fpr:::::::::{fpr}:" in shown
    _run("gpg", "--verify", str(site / "apt" / "InRelease"), env=env)
    _run("gpg", "--verify", str(site / "apt" / "Release.gpg"), str(site / "apt" / "Release"), env=env)
    repodata = site / "rpm" / "repodata"
    _run("gpg", "--verify", str(repodata / "repomd.xml.asc"), str(repodata / "repomd.xml"), env=env)


def test_rpm_is_signed(site, tmp_path):
    db = str(tmp_path / "rpmdb")
    _run("rpmkeys", "--dbpath", db, "--import", str(site / "md2pdf.asc"))
    out = _run("rpmkeys", "--dbpath", db, "-Kv", str(site / "rpm" / RPM)).stdout
    assert re.search(r"(?i)signature, key (?:id|fingerprint:) [0-9a-f]+: OK", out), out


def test_base_url_and_fingerprint(site, keyring):
    _, fpr = keyring
    repo = (site / "rpm" / "md2pdf.repo").read_text()
    assert f"baseurl={URL}/rpm\n" in repo and f"gpgkey={URL}/md2pdf.asc\n" in repo
    assert "repo_gpgcheck=1\n" in repo and "gpgcheck=1\n" in repo
    index = (site / "index.html").read_text()
    assert f"[signed-by=/etc/apt/keyrings/md2pdf.asc] {URL}/apt ./" in index
    assert fpr in index and "@BASE_URL@" not in index and "@KEY_FPR@" not in index


def test_refuses_missing_packages(tmp_path, keyring):
    env, fpr = keyring
    (tmp_path / "empty").mkdir()
    r = _run(BUILD_REPO, str(tmp_path / "empty"), str(tmp_path / "out"),
             env={**env, "MD2PDF_REPO_KEY": fpr}, check=False)
    assert r.returncode == 1 and "no .deb" in r.stderr


def test_refuses_unknown_key(tmp_path, keyring, packages):
    env, _ = keyring
    r = _run(BUILD_REPO, str(packages), str(tmp_path / "out"),
             env={**env, "MD2PDF_REPO_KEY": "0" * 40}, check=False)
    assert r.returncode == 1 and "not in the keyring" in r.stderr


def test_manual_is_published_when_given(tmp_path, keyring, packages):
    """The manual sits beside the packages, so one host serves both."""
    env, fpr = keyring
    manual = tmp_path / "md2pdf-manual.pdf"
    manual.write_bytes(b"%PDF-1.4\n% the manual\n")
    out = tmp_path / "site"
    _run(BUILD_REPO, str(packages), str(out), str(manual),
         env={**env, "MD2PDF_REPO_KEY": fpr, "MD2PDF_REPO_URL": URL})
    assert (out / "md2pdf-manual.pdf").read_bytes() == manual.read_bytes()
    index = (out / "index.html").read_text(encoding="utf-8")
    assert f'<a href="{URL}/md2pdf-manual.pdf">' in index


def test_no_manual_link_without_the_manual(site):
    """A repository built without the manual must not link to one.

    The Pages site is rebuilt by repo.yml, which only produces a PDF when the
    build succeeded; a link left unconditionally would 404 in that case.
    """
    assert not (site / "md2pdf-manual.pdf").exists()
    assert "md2pdf-manual.pdf" not in (site / "index.html").read_text(encoding="utf-8")


def test_refuses_a_missing_manual(tmp_path, keyring, packages):
    env, fpr = keyring
    r = _run(BUILD_REPO, str(packages), str(tmp_path / "out"), str(tmp_path / "no.pdf"),
             env={**env, "MD2PDF_REPO_KEY": fpr}, check=False)
    assert r.returncode == 1 and "is not a file" in r.stderr


def test_readme_links_the_manual_the_site_publishes():
    """The README's PDF link must name the file build-repo.sh copies.

    The two live in different files, and a rename on one side would leave a
    link that only fails when a reader clicks it.
    """
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "https://github.com/rcoscali/md2pdf/wiki" in readme
    link = re.search(r"\((https://[^)]*/md2pdf-manual\.pdf)\)", readme)
    assert link, "the README links no manual PDF"
    script = (ROOT / "packaging/repo/build-repo.sh").read_text(encoding="utf-8")
    assert link.group(1).endswith("/md2pdf-manual.pdf")
    assert '"$out/md2pdf-manual.pdf"' in script


def test_the_docs_licence_travels_with_the_prose():
    """README.md is shipped everywhere, and it is not MIT: its licence must.

    The README is the wheel's description, a file of the deb and rpm, and a
    file of the Windows bundle. It is CC BY-SA 4.0, so a package carrying it
    with only LICENSE (MIT) would state the wrong terms.
    """
    docs = (ROOT / "LICENSE-docs").read_text(encoding="utf-8")
    assert "Attribution-ShareAlike 4.0 International" in docs
    assert "SPDX-License-Identifier: CC-BY-SA-4.0" in docs
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "CC BY-SA 4.0](LICENSE-docs)" in readme
    assert "LICENSE-docs" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "LICENSE-docs" in (ROOT / "packaging/nfpm.yaml").read_text(encoding="utf-8")
    bundle = (ROOT / "packaging/windows/build.ps1").read_text(encoding="utf-8")
    assert "'LICENSE-docs'" in bundle
