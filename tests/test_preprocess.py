import base64
import os

import pytest

from md2pdf.cli import (
    _BOX_ART_ASCII,
    BOX_ART_GLYPHS,
    BoxArtFontError,
    _import_fonttools,
    box_art_font_advance,
    box_art_font_shortfalls,
    box_art_font_size,
    box_art_svg_outlines,
    box_art_to_unicode,
    extract_title,
    is_tree_content,
    list_box_art_fonts,
    looks_like_box_art,
    parse_tree_to_dot,
    preprocess_box_art,
    preprocess_dot_blocks,
    preprocess_tree_blocks,
)

TREE = "project/\n├── src/\n│   ├── main.c\n│   └── utils.c\n└── Makefile\n"


def test_tree_detection():
    assert is_tree_content(TREE)
    assert not is_tree_content("plain\ncode\n")


def test_tree_to_dot_has_nodes_and_edges():
    dot = parse_tree_to_dot(TREE)
    assert dot.startswith("digraph tree {") and dot.endswith("}")
    for label in ("project/", "src/", "main.c", "utils.c", "Makefile"):
        assert f'label="{label}"' in dot
    assert "n1 -> n2;" in dot      # project/ -> src/
    assert "n2 -> n3;" in dot      # src/ -> main.c
    assert "n1 -> n5;" in dot      # project/ -> Makefile
    assert "shape=folder" in dot and "shape=box" in dot


def test_extract_title_first_h1_without_markup():
    assert extract_title("intro\n\n# The `real` *title*\n\n# Second\n", "fb") == "The real title"


def test_extract_title_fallback():
    assert extract_title("## only h2\n", "fallback") == "fallback"


def test_extract_title_prefers_the_frontmatter():
    # --no-title promises the PDF properties keep the title: taking the first
    # heading instead would name the document after its first section.
    doc = '---\ntitle: "The real title"\n---\n\n# First section\n'
    assert extract_title(doc, "fb") == "The real title"


def test_extract_title_frontmatter_unquoted_and_with_a_comment():
    assert extract_title("---\ntitle: A title  # not part of it\n---\n", "fb") == "A title"
    assert extract_title("---\ntitle: 'Quoted # kept'\n---\n", "fb") == "Quoted # kept"


def test_extract_title_ignores_a_rule_that_is_not_a_frontmatter():
    # A `---` that is not on line 1 is a horizontal rule, never metadata.
    assert extract_title("intro\n\n---\ntitle: not metadata\n---\n\n# Section\n", "fb") == "Section"


def test_extract_title_frontmatter_without_a_title_falls_back_to_the_heading():
    assert extract_title("---\nauthor: someone\n---\n\n# Section\n", "fb") == "Section"


def test_blocks_without_dot():
    # The dot block stays the code it was; the tree is set as fitted text,
    # so that its long lines are not folded the way a code block folds them.
    dot = "```dot\ndigraph G { A -> B; }\n```\n\n"
    out = preprocess_tree_blocks(preprocess_dot_blocks(dot + "```\n" + TREE + "```\n", False, 150),
                                 False, 150)
    assert out.startswith(dot + '<pre class="tree"') and "├── src/" in out


BOX_ART = "+------+\n| a    |\n+------+\n| b    |\n+------+\n"


def test_box_art_detection():
    assert looks_like_box_art(BOX_ART)
    # One border row is a `+----+` comment banner, not a drawing.
    assert not looks_like_box_art("+------+\n| a    |\n| b    |\n")
    assert not looks_like_box_art("+--+\n+--+\n")


def test_box_art_only_touches_dash_runs_and_arrows():
    assert box_art_to_unicode("A -> B") == "A -> B"       # lone `-` is not a border
    assert box_art_to_unicode("x --> y") == "x \u2500\u2500\u25b6 y"
    assert box_art_to_unicode("x<-- y") == "x\u25c0\u2500\u2500 y"


def test_box_art_draws_corners_and_stems():
    drawn = box_art_to_unicode("+--+\n|  |\n+--+\n  |\n  v")
    assert drawn.split("\n") == ["\u250c\u2500\u2500\u2510", "\u2502  \u2502",
                                 "\u2514\u2500\u2500\u2518", "  \u2502", "  \u25bc"]


def test_box_art_font_shrinks_to_fit():
    assert box_art_font_size("x") == 9.0
    assert box_art_font_size("x" * 200) < 5.0


def test_preprocess_box_art_skips_code_and_plain_banners():
    tagged = f"```c\n{BOX_ART}```\n"
    assert preprocess_box_art(tagged) == tagged
    assert preprocess_box_art(f"```text\n{BOX_ART}```\n").startswith('<pre class="box-art"')
    assert preprocess_box_art(f"```\n{BOX_ART}```\n").startswith('<pre class="box-art"')


def test_convert_box_art_round_trip(monkeypatch, tmp_path):
    import subprocess

    from md2pdf import cli

    md = tmp_path / "doc.md"
    md.write_text(f"# T\n\n```text\n{BOX_ART}```\n", encoding="utf-8")
    seen = {}

    def fake_run(cmd, **kw):
        with open(cmd[1], encoding="utf-8") as f:
            seen["md"] = f.read()
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(cli, "highlight_css", lambda style: "")
    monkeypatch.setattr(cli, "pdf_engine_available", lambda engine: True)
    monkeypatch.setattr(cli.subprocess, "run", fake_run)

    kw = {"use_dot": False, "use_mermaid": False, "use_highlight": False}
    assert cli.convert(str(md), str(tmp_path / "a.pdf"), **kw)
    assert '<pre class="box-art"' in seen["md"]

    assert cli.convert(str(md), str(tmp_path / "b.pdf"), ascii_art="none", **kw)
    assert "box-art" not in seen["md"] and "+------+" in seen["md"]


def test_box_art_svg_fills_the_content_width():
    out = preprocess_box_art(f"```text\n{BOX_ART}```\n", mode="svg")
    assert 'class="box-art"' in out and "data:image/svg+xml;base64," in out
    assert "<pre" not in out


def test_box_art_svg_needs_a_scaling_engine():
    md = f"```text\n{BOX_ART}```\n"
    assert "<pre" in preprocess_box_art(md, mode="svg", pdf_engine="wkhtmltopdf")


def test_box_art_svg_text_is_wider_than_the_shrunk_type():
    # 8 columns: filling the width means a font far larger than the 9 pt cap.
    narrow = preprocess_box_art(f"```text\n{BOX_ART}```\n", mode="svg")
    assert "<svg" in base64.b64decode(
        narrow.split("base64,")[1].split('"')[0]).decode()


def test_box_art_font_shortfalls_accepts_a_complete_uniform_font():
    advances = {c: 0.6 for c in BOX_ART_GLYPHS + _BOX_ART_ASCII}
    assert box_art_font_shortfalls(advances) == []


def test_box_art_font_shortfalls_names_missing_drawing_glyphs():
    advances = {c: 0.6 for c in BOX_ART_GLYPHS + _BOX_ART_ASCII}
    del advances["\u25b6"]                       # ▶
    problems = box_art_font_shortfalls(advances)
    assert problems == ["no glyph for \u25b6"]


def test_box_art_font_shortfalls_counts_missing_ascii_apart():
    advances = {c: 0.6 for c in BOX_ART_GLYPHS + _BOX_ART_ASCII if c not in "ab"}
    assert box_art_font_shortfalls(advances) == [
        "no glyph for 2 ASCII characters"]


def test_box_art_font_shortfalls_refuses_an_uneven_advance():
    advances = {c: 0.6 for c in BOX_ART_GLYPHS + _BOX_ART_ASCII}
    advances["\u25b6"] = 1.2                     # the wide-arrow bug
    assert box_art_font_shortfalls(advances) == ["uneven advance (0.600, 1.200)"]


def test_list_box_art_fonts_reports_only_usable_families(tmp_path, capsys):
    dejavu = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    liberation = "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"
    if not (os.path.exists(dejavu) and os.path.exists(liberation)):
        pytest.skip("DejaVu Sans Mono and Liberation Mono are not installed")
    try:
        _import_fonttools()
    except BoxArtFontError:
        pytest.skip("fontTools is not installed")
    # DejaVu qualifies; Liberation Mono has no ▶ or ◀ and must be refused.
    count = list_box_art_fonts([os.path.dirname(dejavu),
                                os.path.dirname(liberation)])
    printed = capsys.readouterr().out
    assert count >= 1
    assert "DejaVu Sans Mono" in printed
    assert "Liberation Mono" not in printed
    assert "md2pdf doc.md doc.pdf --ascii-art svg" in printed


def test_box_art_svg_outlines_come_from_the_given_font(tmp_path):
    font = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
    if not os.path.exists(font):
        pytest.skip("DejaVu Sans Mono is not installed")
    svg, width, height = box_art_svg_outlines(box_art_to_unicode(BOX_ART), font)
    assert "<path" in svg and "<text" not in svg
    # 8 columns of a monospaced font, 5 rows: the aspect ratio is the drawing's.
    assert width == pytest.approx(8 * 1233 / 2048, rel=1e-2)
    assert height == pytest.approx(5 * 1.15, rel=1e-2)
    assert box_art_font_advance(font) == pytest.approx(1233 / 2048, rel=1e-3)
