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
