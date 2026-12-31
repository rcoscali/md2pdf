"""Emoji: the pandoc shortcodes, and the width an emoji takes."""

import json
import os
import pathlib
import shutil
import sys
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
                         text=True, encoding="utf-8", check=True).stdout
    assert "\U0001F680" in out


def _table_html(tmp_path, markdown):
    lua = tmp_path / "tables.lua"
    lua.write_text(cli.TABLE_FILTER_LUA, encoding="utf-8")
    res = subprocess.run(["pandoc", "-f", "markdown", "-t", "html", f"--lua-filter={lua}"],
                         input=markdown, capture_output=True, text=True,
                         encoding="utf-8", check=False)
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


DINGBATS = "\u2713\u2717\u2605\u2794\u2b05"      # the check, cross, star, arrows


def test_a_dingbat_still_takes_one_column():
    """DejaVu Sans Mono draws the check, the cross and the star at exactly one
    advance -- measured, 0.602 em, the width of its space. They are ordinary
    text in a checklist drawing, and counting them as two shrank every such
    drawing that had never held an emoji at all."""
    for ch in DINGBATS:
        assert cli.box_art_columns(ch) == 1, hex(ord(ch))


def test_a_flag_takes_two_columns():
    """A flag is a pair of regional indicators, which sit below the emoji
    plane proper; each is one column so the pair occupies two."""
    assert cli.box_art_columns("\U0001F1EB\U0001F1F7") == 2


def test_a_modified_emoji_takes_two_columns():
    """A variation selector, a zero-width joiner and a skin-tone modifier are
    code points of their own that occupy no cell. Charged a column each, a
    cell of thumbs-up was declared too wide and its words were cut -- between
    the hand and its swatch."""
    assert cli.box_art_columns("\U0001F44D\U0001F3FD") == 2        # skin tone
    assert cli.box_art_columns("\u270C\uFE0F") == 2                # variation selector
    assert cli.box_art_columns("\U0001F468\u200D\U0001F469\u200D\U0001F467") == 2   # ZWJ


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
    # The pinned engine, the way the product resolves it, rather than whatever
    # the PATH holds: the colour proof reads a CBDT glyph written as an image
    # XObject, which is weasyprint 67's behaviour and not a given elsewhere.
    engine = cli.pinned_weasyprint()
    assert cli.convert(str(md), str(pdf), use_dot=False, use_mermaid=False,
                       pdf_engine=engine)
    data = pdf.read_bytes()
    assert b"/Image" in data, "the emoji was not rendered in colour"
    # The font name sits in a compressed object stream, so the raw bytes do
    # not hold it. Without this the test would pass on the system font too,
    # which is the very thing md2pdf stopped relying on.
    assert b"md2pdf-Emoji" in _inflated(data), \
        "the emoji did not come from md2pdf's own font"


def test_the_drawing_metrics_and_the_svg_agree_on_the_width():
    """box_art_metrics computes the advance, box_art_svg_text multiplies it by
    the columns. Two different counts put the drawing in a viewBox wider than
    its own content, so every glyph came out smaller than intended with a
    blank column of padding."""
    drawing = "+---+\n| \U0001F680 |\n+---+"
    size, advance, _ = cli.box_art_metrics(drawing)
    _, width, _ = cli.box_art_svg_text(drawing, size, advance)
    # What box_art_metrics exists for: the widest line spans the content box.
    assert width == pytest.approx(cli._PAGE_TEXT_WIDTH_PT, rel=1e-6)


@needs_pandoc
def test_an_emoji_in_inline_code_is_measured_too(tmp_path):
    """The code branch ran first, so a pictograph inside backticks kept the
    0.5 em of a 9 pt letter -- in the one cell type that renders widest,
    since `pre, code` carries the emoji family at full size."""
    html = _table_html(tmp_path, _one_cell("`" + "\U0001F680" * 45 + "`"))
    assert "md2pdf-long" in html


@needs_pandoc
def test_flags_are_measured_as_one_emoji_each(tmp_path):
    """The two regional indicators of a flag form a single glyph -- measured,
    Noto Color Emoji advances 1.245 em for one indicator and draws the pair
    as one flag -- so a flag is one emoji wide, not two. Forty of them are
    49.8 em against a 42.6 em page."""
    assert "md2pdf-long" in _table_html(tmp_path, _one_cell("\U0001F1EB\U0001F1F7" * 40))
    assert "md2pdf-long" not in _table_html(tmp_path, _one_cell("\U0001F1EB\U0001F1F7" * 20))


@needs_pandoc
def test_a_modified_emoji_is_not_over_measured(tmp_path):
    """Charging a column to the skin-tone modifier declared a cell too wide
    and cut its words -- between the hand and its swatch, which renders them
    as two glyphs. Twenty-five of them fit: they are 25 em of a 42.6 em page."""
    html = _table_html(tmp_path, _one_cell("\U0001F44D\U0001F3FD" * 25))
    assert "md2pdf-long" not in html


BOX_WITH_EMOJI = "+------+\n| ship \U0001F680 |\n+------+\n"


def test_a_drawing_holding_an_emoji_is_not_drawn_as_an_image():
    """weasyprint cannot render an SVG that holds an emoji: measured, it
    reports "Failed to render SVG image" and drops the picture entirely, so
    the drawing would vanish from the document. An SVG embedded as a data URI
    is its own document, which neither the stylesheet's stack nor its
    @font-face reaches, and an inline @font-face makes the render fail too.

    The text rendering has no such problem -- it is laid out by the host
    stylesheet, which does reach the emoji font -- so a drawing holding one
    takes that path.
    """
    out = cli.preprocess_box_art(f"```text\n{BOX_WITH_EMOJI}```\n", mode="svg",
                                 pdf_engine="weasyprint")
    assert "<img" not in out
    assert 'class="box-art"' in out


def test_the_colour_proof_runs_somewhere_in_ci():
    """The integration test skips unless the pinned font has been fetched, so
    for a while nothing ran it: the `test` job has no font and `packages` ran
    two other files. A proof that never runs proves nothing."""
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "pytest -v -m integration tests/test_emoji.py" in ci
    job = ci.split("  packages:", 1)[1]
    assert job.index("build-packages.sh") < job.index("-m integration")


def test_a_tree_holding_an_emoji_is_not_drawn_as_an_image():
    """Trees take the same SVG path as box art, and weasyprint drops an SVG
    that holds an emoji."""
    tree = "project\n\u251c\u2500\u2500 src \U0001F680\n\u2514\u2500\u2500 tests\n"
    out = cli.preprocess_tree_blocks(f"```text\n{tree}```\n", use_dot=False, dpi=96,
                                     cli_opts=cli.DotOptions(), mode="svg",
                                     pdf_engine="weasyprint")
    assert "<img" not in out


@needs_pandoc
def test_an_emoji_survives_the_math_prepass_under_a_non_utf8_locale(tmp_path):
    """A document holding both a formula and an emoji goes through pandoc's
    JSON AST, which md2pdf reads back and writes out again. subprocess decodes
    that output with the locale's encoding unless told otherwise: on Windows
    that is a code page, and the emoji came back as mojibake and was written
    into the AST that way -- silently. Under an ASCII locale the same call
    raises UnicodeDecodeError instead, which is how this is reproduced here.
    """
    doc = tmp_path / "doc.md"
    doc.write_text("A formula $x^2$ and a rocket \U0001F680 here.\n", encoding="utf-8")
    script = tmp_path / "probe.py"
    script.write_text(
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from md2pdf import cli\n"
        "path = cli.math_ast_path(sys.argv[2], sys.argv[3], 'none')\n"
        "print(path or '', end='')\n", encoding="utf-8")
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C", "PYTHONUTF8": "0",
           "PYTHONCOERCECLOCALE": "0", "PYTHONIOENCODING": "utf-8"}
    res = subprocess.run([sys.executable, "-X", "utf8=0", str(script),
                          str(ROOT / "src"), str(doc), str(tmp_path)],
                         capture_output=True, text=True, env=env, check=False)
    assert res.returncode == 0, res.stderr
    ast_path = res.stdout.strip()
    assert ast_path, f"no AST written: {res.stderr}"
    # json.dump escapes it as a surrogate pair, which pandoc reads back; what
    # matters is that the character itself survived the round trip.
    ast = json.loads(pathlib.Path(ast_path).read_text(encoding="utf-8"))
    assert "\U0001F680" in json.dumps(ast, ensure_ascii=False)
