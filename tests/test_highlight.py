import json
import shutil
import subprocess

import pytest

from md2pdf import cli
from md2pdf.cli import HighlightError


def done(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


def fake_pandoc(monkeypatch, result):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if isinstance(result, BaseException):
            raise result
        return result
    monkeypatch.setattr(cli.subprocess, "run", run)
    return calls


THEME = {
    "text-color": None,
    "background-color": None,
    "line-number-color": "#aaaaaa",
    "line-number-background-color": None,
    "text-styles": {
        "Keyword": {"text-color": "#007020", "background-color": None,
                    "bold": True, "italic": False, "underline": False},
        "Comment": {"text-color": "#60a0b0", "background-color": None,
                    "bold": False, "italic": True, "underline": False},
        "Alert": {"text-color": "#ff0000", "background-color": "#ffff00",
                  "bold": False, "italic": False, "underline": True},
        "Variable": {"text-color": None, "background-color": None,
                     "bold": False, "italic": False, "underline": False},
        "Normal": {"text-color": "#123456", "background-color": None,
                   "bold": False, "italic": False, "underline": False},
    },
}


# --- highlight_css ---

def test_css_asks_pandoc_for_the_style(monkeypatch):
    calls = fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    cli.highlight_css("tango")
    assert calls == [["pandoc", "--print-highlight-style=tango"]]


def test_css_has_one_rule_per_styled_token(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    assert "code span.kw { color: #007020; font-weight: bold; }" in css
    assert "code span.co { color: #60a0b0; font-style: italic; }" in css
    assert ("code span.al { color: #ff0000; background-color: #ffff00; "
            "text-decoration: underline; }") in css


def test_css_skips_empty_and_unknown_tokens(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    assert "span.va" not in css
    assert "#123456" not in css


def test_css_without_block_colours_keeps_the_default_background(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    assert "pre.sourceCode" not in cli.highlight_css("pygments")


def test_css_dark_style_colours_the_block(monkeypatch):
    dark = dict(THEME, **{"text-color": "#cfcfc2", "background-color": "#232629"})
    fake_pandoc(monkeypatch, done(out=json.dumps(dark)))
    css = cli.highlight_css("breezedark")
    assert "pre.sourceCode { background: #232629; color: #cfcfc2; }" in css


def test_css_emits_no_property_weasyprint_rejects(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    for banned in ("user-select", "overflow", "text-indent", "@media"):
        assert banned not in css


@pytest.mark.parametrize("result, reason", [
    (OSError(2, "No such file"), "pandoc --print-highlight-style failed"),
    (subprocess.TimeoutExpired("pandoc", 30), "pandoc --print-highlight-style failed"),
    (done(rc=1, err="Unknown style"), "Unknown style"),
    (done(out="not json"), "invalid highlight style JSON"),
    (done(out="[1, 2]"), "invalid highlight style JSON"),
])
def test_css_failures_raise_highlight_error(monkeypatch, result, reason):
    fake_pandoc(monkeypatch, result)
    with pytest.raises(HighlightError, match=reason):
        cli.highlight_css("pygments")


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
@pytest.mark.parametrize("style", cli.HIGHLIGHT_STYLES)
def test_css_from_real_pandoc(style):
    css = cli.highlight_css(style)
    assert "code span.kw {" in css


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
def test_css_real_breezedark_background():
    assert "background: #232629;" in cli.highlight_css("breezedark")
