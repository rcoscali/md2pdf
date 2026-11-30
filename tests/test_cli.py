import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf import cli

ROOT = Path(__file__).resolve().parents[1]


def test_version_flag_prints_version(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--version"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"md2pdf {cli.__version__}"


def test_package_reexports_version():
    import md2pdf
    assert md2pdf.__version__ == cli.__version__


def test_cli_file_runs_standalone():
    out = subprocess.run(
        [sys.executable, str(ROOT / "src" / "md2pdf" / "cli.py"), "--version"],
        capture_output=True, text=True, check=True,
    )
    assert out.stdout.strip() == f"md2pdf {cli.__version__}"


def test_venv_dir_is_under_md2pdf(monkeypatch, tmp_path):
    monkeypatch.delenv("MD2PDF_VENV", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert cli.weasyprint_venv_dir() == str(
        tmp_path / "md2pdf" / f"weasyprint-{cli.WEASYPRINT_VERSION}")


def test_md2pdf_venv_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("MD2PDF_VENV", str(tmp_path / "v"))
    assert cli.weasyprint_venv_dir() == str(tmp_path / "v")


def test_several_inputs_with_same_basename_are_refused(tmp_path, monkeypatch, capsys):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    for d in ("a", "b"):
        (tmp_path / d / "doc.md").write_text("# T\n")
    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "pinned_weasyprint",
                        lambda: pytest.fail("must refuse before converting"))
    monkeypatch.setattr(sys, "argv", [
        "md2pdf", str(tmp_path / "a" / "doc.md"), str(tmp_path / "b" / "doc.md"),
        str(tmp_path / "out") + "/"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert "several inputs would write the same PDF" in str(exc.value.code)


def test_several_inputs_need_a_directory_target(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(sys, "argv", ["md2pdf", "a.md", "b.md", "c.pdf"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert "the last argument must be a directory" in str(exc.value.code)
