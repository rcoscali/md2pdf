import os
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    os.name == "nt" or not (shutil.which("bash") and shutil.which("curl")),
    reason="needs a POSIX system with bash and curl")


def _release(tmp_path, tamper=False):
    rel = tmp_path / "release"
    rel.mkdir()
    data = (ROOT / "src" / "md2pdf" / "cli.py").read_bytes()
    (rel / "md2pdf").write_bytes(data)
    digest = hashlib.sha256(data + (b"x" if tamper else b"")).hexdigest()
    (rel / "SHA256SUMS").write_text(f"{digest}  md2pdf\n")
    return rel


def _run(tmp_path, rel, path="/usr/bin:/bin", args=()):
    return subprocess.run(
        ["bash", str(ROOT / "install.sh"), "--prefix", str(tmp_path / "pfx"), *args],
        capture_output=True, text=True,
        env={"PATH": path, "HOME": str(tmp_path),
             "MD2PDF_RELEASE_BASE": rel.as_uri()})


def test_installs_and_runs(tmp_path):
    res = _run(tmp_path, _release(tmp_path))
    assert res.returncode == 0, res.stderr
    exe = tmp_path / "pfx" / "bin" / "md2pdf"
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True)
    assert out.stdout.startswith("md2pdf ")


def test_prints_the_cache_settings_it_was_given(tmp_path):
    res = _run(tmp_path, _release(tmp_path),
               args=("--cache-dir", "/tmp/md2pdf-cache", "--cache-age", "45m"))
    assert res.returncode == 0, res.stderr
    # Nothing is written: the settings are printed for the caller's profile.
    assert "export MD2PDF_CACHE_DIR='/tmp/md2pdf-cache'" in res.stdout
    assert "export MD2PDF_CACHE_MAX_AGE='45m'" in res.stdout
    assert "MD2PDF_CACHE=0" not in res.stdout


def test_no_cache_prints_the_switch_off(tmp_path):
    res = _run(tmp_path, _release(tmp_path), args=("--no-cache",))
    assert res.returncode == 0, res.stderr
    assert "export MD2PDF_CACHE=0" in res.stdout


def test_no_cache_option_says_nothing_without_cache_options(tmp_path):
    res = _run(tmp_path, _release(tmp_path))
    assert res.returncode == 0, res.stderr
    assert "MD2PDF_CACHE" not in res.stdout


def test_cache_age_is_a_shorthand_for_cache_age(tmp_path):
    res = _run(tmp_path, _release(tmp_path), args=("--cache", "8h"))
    assert res.returncode == 0, res.stderr
    assert "export MD2PDF_CACHE_MAX_AGE='8h'" in res.stdout


def test_refuses_a_bad_checksum(tmp_path):
    res = _run(tmp_path, _release(tmp_path, tamper=True))
    assert res.returncode != 0
    assert not (tmp_path / "pfx" / "bin" / "md2pdf").exists()


@pytest.mark.skipif(not shutil.which("shasum"), reason="needs shasum")
@pytest.mark.parametrize("tamper", [False, True])
def test_shasum_fallback_without_sha256sum(tmp_path, tamper):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("bash", "curl", "shasum", "perl", "grep", "mktemp", "install",
                 "rm", "sed", "python3", "env", "dirname", "cat"):
        found = shutil.which(tool, path="/usr/bin:/bin")
        if found:
            (bin_dir / tool).symlink_to(found)
    res = _run(tmp_path, _release(tmp_path, tamper=tamper), path=str(bin_dir))
    installed = (tmp_path / "pfx" / "bin" / "md2pdf").exists()
    if tamper:
        assert res.returncode != 0 and not installed
    else:
        assert res.returncode == 0 and installed, res.stderr
