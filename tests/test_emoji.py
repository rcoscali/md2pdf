"""Emoji: the pandoc shortcodes, and the width an emoji takes."""

import pathlib
import shutil
import subprocess
import zlib

import pytest

from md2pdf import cli

ROOT = pathlib.Path(__file__).resolve().parents[1]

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


def _table_html(tmp_path, markdown):
    lua = tmp_path / "tables.lua"
    lua.write_text(cli.TABLE_FILTER_LUA, encoding="utf-8")
    res = subprocess.run(["pandoc", "-f", "markdown", "-t", "html", f"--lua-filter={lua}"],
                         input=markdown, capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    return res.stdout


def _one_cell(content):
    return f"| Column |\n|---|\n| {content} |\n"


@needs_pandoc
def test_a_row_of_emoji_is_measured_at_full_width(tmp_path):
    """Fifty emoji overflow an A4 column; the filter has to see that.

    At the 0.65 em every multi-byte character used to get, fifty of them
    measured 32.5 em and fitted inside the 42.6 em of a one-column table, so
    the row ran off the page with nothing to show for it.
    """
    html = _table_html(tmp_path, _one_cell("\U0001F680" * 50))
    assert "md2pdf-long" in html


@needs_pandoc
def test_accented_latin_keeps_the_narrow_width(tmp_path):
    """The same count of ordinary multi-byte characters still fits: the new
    branch is for pictographs, not for every character above ASCII."""
    html = _table_html(tmp_path, _one_cell("é" * 50))
    assert "md2pdf-long" not in html


def test_an_emoji_takes_two_columns_in_a_drawing():
    """box_art_svg_text lays a drawing out on a fixed monospace advance. An
    emoji counted as one column shifts everything to its right."""
    _, plain, _ = cli.box_art_svg_text("abcd", 9.0, 1.0)
    _, with_emoji, _ = cli.box_art_svg_text("\U0001F680bcd", 9.0, 1.0)
    assert with_emoji == plain + 1.0


def test_one_column_rule_for_the_whole_monospace_layout():
    """box_art_svg_text draws the viewBox and widest_line picks the font size.

    Two different counts for the same line would size a drawing for fewer
    columns than it draws, so the rule has to be one rule.
    """
    assert cli.widest_line("\U0001F680bcd") == cli.box_art_columns("\U0001F680bcd") == 5
def test_the_packages_carry_the_emoji_font():
    """Debian ships the emoji font as CBDT bitmaps and Fedora as COLRv1, which
    weasyprint renders in black and white. Recommending the distribution's
    font would therefore give a different PDF per distribution; md2pdf carries
    its own, at the path emoji_font_path looks for."""
    nfpm = (ROOT / "packaging/nfpm.yaml").read_text(encoding="utf-8")
    assert "/usr/share/md2pdf/fonts/NotoColorEmoji.ttf" in nfpm
    assert "LICENSE-noto-emoji" in nfpm
    # Not a dependency on the distribution's font: that is the divergence.
    assert "noto-color-emoji" not in nfpm


def test_the_font_is_fetched_and_verified_at_build_time():
    """11 MB of binary does not go into git, and unverified bytes do not go
    into a package."""
    script = (ROOT / "packaging/build-packages.sh").read_text(encoding="utf-8")
    assert "components.json" in script
    assert "sha256sum" in script or "shasum" in script
    assert "NotoColorEmoji.ttf" in script


def test_the_pinned_font_path_matches_what_the_cli_looks_for():
    """One path, written in two places: the package puts the file where the
    program looks, or the font is shipped and never found."""
    nfpm = (ROOT / "packaging/nfpm.yaml").read_text(encoding="utf-8")
    assert cli.SYSTEM_EMOJI_FONT in nfpm


EMOJI_PDF_MARKER = "/Image"


def test_the_linux_smoke_test_proves_colour():
    """A PDF holding a colour emoji holds an image: weasyprint writes the
    font's CBDT bitmaps as image XObjects. The monochrome rendering writes
    none, so the marker tells the two apart -- and it is readable without
    poppler, which neither container nor the Windows runner has.

    The assertion needs a document with no diagram in it: the existing smoke
    document has a DOT block, whose PNG would satisfy the marker on its own.
    """
    sh = (ROOT / "packaging/smoke-test.sh").read_text(encoding="utf-8")
    assert "emoji.md" in sh
    assert EMOJI_PDF_MARKER in sh
    assert "dot" not in sh.split("emoji.md", 1)[1].split("MD", 1)[0]


def test_the_windows_smoke_test_covers_both_answers():
    """Installed, the PDF has an image; declined, it has none and the
    conversion still succeeds. Absence is a supported state, and a supported
    state that is never tested is one that breaks."""
    ps1 = (ROOT / "packaging/windows/smoke-test.ps1").read_text(encoding="utf-8")
    assert "EMOJIFONT=0" in ps1
    assert "NotoColorEmoji.ttf" in ps1
    assert EMOJI_PDF_MARKER in ps1


def _inflated(data: bytes) -> bytes:
    """The PDF's bytes plus every stream it can inflate."""
    out = [data]
    for piece in data.split(b"stream")[1:]:
        body = piece.split(b"endstream")[0].lstrip(b"\r\n")
        try:
            out.append(zlib.decompress(body))
        except zlib.error:
            continue
    return b"".join(out)


@pytest.mark.integration
@needs_pandoc
def test_a_shortcode_comes_out_as_a_colour_emoji(tmp_path, monkeypatch):
    """The whole feature, end to end: pandoc turns the shortcode into the
    character, and md2pdf's own font renders it in colour.

    Colour is read from the PDF rather than looked at: weasyprint writes a
    CBDT glyph as an image XObject, so an image is the proof. The document
    holds no diagram, whose PNG would satisfy that by itself.
    """
    font = ROOT / "packaging/build/fonts/NotoColorEmoji.ttf"
    if not font.is_file():
        pytest.skip("run packaging/build-packages.sh to fetch the pinned font")
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(font))
    md = tmp_path / "emoji.md"
    md.write_text("# Emoji\n\nShipped :rocket:\n", encoding="utf-8")
    pdf = tmp_path / "emoji.pdf"
    assert cli.convert(str(md), str(pdf), use_dot=False, use_mermaid=False)
    data = pdf.read_bytes()
    assert b"/Image" in data, "the emoji was not rendered in colour"
    # The font name sits in a compressed object stream, so the raw bytes do
    # not hold it. Without this the test would pass on the system font too,
    # which is the very thing md2pdf stopped relying on.
    assert b"md2pdf-Emoji" in _inflated(data), \
        "the emoji did not come from md2pdf's own font"
