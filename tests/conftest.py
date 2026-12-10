import pytest


@pytest.fixture(autouse=True)
def _empty_syntax_dir(monkeypatch, tmp_path_factory):
    """The tests never read the syntax directory of whoever runs them."""
    monkeypatch.setenv("MD2PDF_SYNTAX_DIR", str(tmp_path_factory.mktemp("syntax")))
