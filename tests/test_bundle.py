import os

import pytest

from md2pdf import cli


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    for sub in ("pandoc", "graphviz/bin", "weasyprint", "fonts"):
        (tmp_path / sub).mkdir(parents=True)
    monkeypatch.setenv("MD2PDF_BUNDLE", str(tmp_path))
    return tmp_path


def test_no_bundle_changes_nothing(monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    before = os.environ["PATH"]
    cli.use_bundle_tools()
    assert cli.bundle_dir() is None
    assert os.environ["PATH"] == before
    assert cli.bundle_font_css() == ""
    assert cli.bundled_weasyprint() is None


def test_bundle_dirs_come_first_on_path(bundle, monkeypatch):
    monkeypatch.setenv("PATH", os.pathsep.join(["/usr/bin", "/opt/old-pandoc"]))
    cli.use_bundle_tools()
    parts = os.environ["PATH"].split(os.pathsep)
    assert parts[:2] == [str(bundle / "pandoc"), str(bundle / "graphviz" / "bin")]
    assert parts[2:] == ["/usr/bin", "/opt/old-pandoc"]


def test_missing_bundle_dir_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("MD2PDF_BUNDLE", str(tmp_path / "gone"))
    with pytest.raises(SystemExit) as exc:
        cli.use_bundle_tools()
    assert "MD2PDF_BUNDLE" in str(exc.value)


def test_bundled_weasyprint_is_used(bundle, monkeypatch):
    monkeypatch.setattr(cli, "weasyprint_version", lambda exe: "67.0")
    assert cli.pinned_weasyprint() == cli.bundled_weasyprint()


def test_damaged_bundle_is_an_error(bundle, monkeypatch):
    # wrong version, then missing: never a venv, never a subprocess
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("ran " + str(a)))
    for reported in ("66.0", None):
        monkeypatch.setattr(cli, "weasyprint_version", lambda exe, r=reported: r)
        with pytest.raises(SystemExit) as exc:
            cli.pinned_weasyprint()
        assert "reinstall" in str(exc.value).lower()


def test_font_face_urls_are_file_uris(tmp_path, monkeypatch):
    root = tmp_path / "md2 pdf é"
    (root / "fonts").mkdir(parents=True)
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf"):
        (root / "fonts" / name).write_bytes(b"")
    monkeypatch.setenv("MD2PDF_BUNDLE", str(root))
    css = cli.bundle_font_css()
    assert css.count("@font-face") == 3
    assert (root / "fonts" / "DejaVuSans-Bold.ttf").as_uri() in css   # percent-encoded
    assert 'font-family: "DejaVu Sans"' in css and 'font-family: "DejaVu Sans Mono"' in css
    assert "font-weight: bold" in css
