import pytest

from md2pdf import cli


@pytest.fixture(autouse=True)
def _empty_syntax_dir(monkeypatch, tmp_path_factory):
    """The tests never read the syntax directory of whoever runs them."""
    monkeypatch.setenv("MD2PDF_SYNTAX_DIR", str(tmp_path_factory.mktemp("syntax")))


@pytest.fixture(autouse=True)
def _no_render_cache(monkeypatch, tmp_path_factory):
    """The tests never read or write the render cache.

    Without this a hit would silence the very subprocess call a test expects
    (a timeout, an error message), and a test's fake rendering would leak into
    the next one. Tests of the cache itself turn it on explicitly.
    """
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    monkeypatch.setattr(cli, "_cache_ok", [])
