import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not (shutil.which("bash") and shutil.which("curl")), reason="needs bash and curl")


def _release(tmp_path, tamper=False):
    rel = tmp_path / "release"
    rel.mkdir()
    data = (ROOT / "src" / "md2pdf" / "cli.py").read_bytes()
    (rel / "md2pdf").write_bytes(data)
    digest = hashlib.sha256(data + (b"x" if tamper else b"")).hexdigest()
    (rel / "SHA256SUMS").write_text(f"{digest}  md2pdf\n")
    return rel


def _run(tmp_path, rel):
    return subprocess.run(
        ["bash", str(ROOT / "install.sh"), "--prefix", str(tmp_path / "pfx")],
        capture_output=True, text=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path),
             "MD2PDF_RELEASE_BASE": rel.as_uri()})


def test_installs_and_runs(tmp_path):
    res = _run(tmp_path, _release(tmp_path))
    assert res.returncode == 0, res.stderr
    exe = tmp_path / "pfx" / "bin" / "md2pdf"
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True)
    assert out.stdout.startswith("md2pdf ")


def test_refuses_a_bad_checksum(tmp_path):
    res = _run(tmp_path, _release(tmp_path, tamper=True))
    assert res.returncode != 0
    assert not (tmp_path / "pfx" / "bin" / "md2pdf").exists()
