"""Emoji: the pandoc shortcodes, and the width an emoji takes."""

import shutil
import subprocess

import pytest

from md2pdf import cli

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


def capture_pandoc(monkeypatch):
    """Record every pandoc command convert() makes, running none of them."""
    seen = {"cmds": []}

    def run(cmd, **kw):
        seen["cmds"].append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(cli, "highlight_css", lambda style: "")
    monkeypatch.setattr(cli, "pandoc_highlight_args", lambda style: [])
    monkeypatch.setattr(cli, "pdf_engine_available", lambda engine: True)
    monkeypatch.setattr(cli.subprocess, "run", run)
    return seen


def convert_md(tmp_path, text):
    md = tmp_path / "doc.md"
    md.write_text(text, encoding="utf-8")
    ok = cli.convert(str(md), str(tmp_path / "doc.pdf"), use_dot=False, use_mermaid=False)
    return ok


def test_the_reader_asks_for_the_emoji_extension(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert_md(tmp_path, "# T\n\nShipped :rocket:\n")
    reader = [cmd[cmd.index("-f") + 1] for cmd in seen["cmds"] if "-f" in cmd]
    assert reader == ["markdown+emoji"]


def test_the_math_pre_pass_asks_for_it_too(monkeypatch, tmp_path):
    """A document with a formula goes through pandoc twice. Without the
    extension on the first call, a shortcode stays literal in every document
    that also holds maths -- a silent inconsistency."""
    seen = capture_pandoc(monkeypatch)
    monkeypatch.setattr(cli, "render_math", lambda items, engine: {})
    convert_md(tmp_path, "# T\n\nSee $x^2$ and :rocket:\n")
    ast_calls = [cmd for cmd in seen["cmds"] if "-t" in cmd and "json" in cmd]
    assert ast_calls, seen["cmds"]
    for cmd in ast_calls:
        assert "markdown+emoji" in cmd, cmd


@needs_pandoc
def test_the_extension_really_produces_the_emoji():
    """What the flag buys, checked against pandoc itself rather than assumed."""
    out = subprocess.run(["pandoc", "-f", "markdown+emoji", "-t", "html"],
                         input="Shipped :rocket:\n", capture_output=True,
                         text=True, check=True).stdout
    assert "\U0001F680" in out
