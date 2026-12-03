"""Per-block options, tree renderings, landscape blocks and --verbose."""

import struct
import zlib

import pytest

from md2pdf import cli
from md2pdf.cli import (
    DotOptions,
    apply_block_directives,
    fold_tree_line,
    parse_block_options,
    parse_tree_lines,
    parse_tree_to_dot,
    preprocess_box_art,
    preprocess_dot_blocks,
    preprocess_tree_blocks,
    preprocess_wide_text,
    split_block_options,
    strip_block_options,
    tree_renderings,
    tree_text_layout,
)

TREE = "project/\n├── src/\n│   ├── main.c\n│   └── utils.c\n└── Makefile"
BOX = "+------+\n| a    |\n+------+\n| b    |\n+------+"


def fake_png(width: int, height: int) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr
            + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr)))


def block(body: str, info: str = "") -> str:
    return f"```{info}\n{body}\n```"


# --- options on the opening line ------------------------------------------------

def test_split_takes_only_md2pdf_words():
    options, rest = split_block_options("tree=text rankdir=LR page=landscape scale=none")
    assert options == {"tree": "text", "page": "landscape", "scale": "none"}
    assert rest == ["rankdir=LR"]


def test_split_leaves_graphviz_page_attribute():
    # graphviz has a `page` attribute of its own, with a size as value
    options, rest = split_block_options("page=8.5,11")
    assert options == {} and rest == ["page=8.5,11"]


def test_split_warns_on_unknown_value(capsys):
    options, rest = split_block_options("tree=picture")
    assert options == {} and rest == []
    assert "tree=picture" in capsys.readouterr().err


def test_dot_block_page_option():
    assert parse_block_options("page=landscape rankdir=LR") == DotOptions(
        attrs={"rankdir": "LR"}, page="landscape")


def test_dot_block_rejects_tree_option(capsys):
    assert parse_block_options("tree=text") == DotOptions()
    assert "not a diagram option" in capsys.readouterr().err


# --- the comment form -------------------------------------------------------------

def test_directive_moves_onto_the_next_block():
    text = "intro\n\n<!-- md2pdf: tree=text scale=none -->\n\n```\nx\n```\n"
    assert apply_block_directives(text) == "intro\n\n\n``` tree=text scale=none\nx\n```\n"


def test_directive_joins_existing_words():
    text = "<!-- md2pdf: page=landscape -->\n```dot rankdir=LR\ndigraph{a}\n```"
    assert apply_block_directives(text) == "```dot rankdir=LR page=landscape\ndigraph{a}\n```"


def test_directive_inside_a_code_block_is_content():
    text = "```\n<!-- md2pdf: tree=text -->\n```\n\n```\nx\n```"
    assert apply_block_directives(text) == text


def test_directive_without_block_is_kept_and_reported(capsys):
    text = "<!-- md2pdf: tree=text -->\n\nA paragraph.\n"
    assert apply_block_directives(text) == text
    assert "not followed by" in capsys.readouterr().err


def test_leftover_options_are_stripped(capsys):
    text = '```python tree=text title="a b"\nprint(1)\n```'
    assert strip_block_options(text) == "```python 'title=a b'\nprint(1)\n```"
    assert "tree=text" in capsys.readouterr().err


def test_strip_leaves_plain_blocks_alone():
    text = "```python\nprint(1)\n```\n\n```mermaid theme=forest\ngraph TD; a-->b\n```"
    assert strip_block_options(text) == text


# --- tree parsing -----------------------------------------------------------------

def test_tree_spacer_lines_are_not_entries():
    lines = parse_tree_lines("root/\n├── a/\n│\n│   \n└── b")
    assert [name for _d, name, _c in lines] == ["root/", "a/", "b"]


def test_tree_comment_is_split_from_the_name():
    lines = parse_tree_lines("root/\n├── docs/     design notes\n└── main.c # entry point")
    assert lines == [(0, "root/", ""), (1, "docs/", "design notes"), (1, "main.c", "entry point")]


def test_tree_directory_with_a_comment_is_a_folder():
    dot = parse_tree_to_dot("root/\n└── docs/     design <notes>")
    assert "docs/<BR/>" in dot and "design &lt;notes&gt;" in dot
    assert dot.count("shape=folder") == 2


# --- tree as text -----------------------------------------------------------------

def test_tree_text_fits_by_shrinking_the_type():
    wide = "root/\n└── " + "x" * 100
    size, lines = tree_text_layout(wide)
    assert 6.0 <= size < 9.0 and lines == wide.split("\n")


def test_tree_text_never_folds_when_fitted(capsys):
    wide = "root/\n├── name      " + "word " * 60 + "\n└── end"
    size, lines = tree_text_layout(wide)
    assert lines == wide.split("\n")
    assert size < cli.TREE_MIN_TEXT_FONT_PT
    assert max(len(line) for line in lines) * cli._MONO_ADVANCE * size <= cli._PAGE_TEXT_WIDTH_PT
    html = cli.tree_text_html(wide)
    assert html.count("\n") == wide.count("\n")
    err = capsys.readouterr().err
    assert "no line is folded" in err and "page=landscape would give" in err


def test_tree_text_scale_none_keeps_nine_points():
    size, lines = tree_text_layout("root/\n└── " + "x " * 60, scale="none")
    assert size == 9.0 and len(lines) > 2


def test_fold_resumes_under_the_comment_and_keeps_the_rail():
    line = "│   ├── name.c    " + "word " * 20
    rows = fold_tree_line(line, 60)
    assert len(rows) > 1 and all(len(row) <= 60 for row in rows)
    column = line.index("word")
    assert rows[1].startswith("│   │") and rows[1][column:column + 4] == "word"
    assert "".join(rows[1:]).replace("│", "").split() == line.split()[len(rows[0].split()):]


def test_landscape_gives_the_text_more_room():
    wide = "root/\n└── " + "x" * 100
    assert tree_text_layout(wide, page="landscape")[0] > tree_text_layout(wide)[0]


# --- tree modes -------------------------------------------------------------------

def test_tree_mode_text():
    out = preprocess_tree_blocks(block(TREE), True, 150, mode="text")
    assert out.startswith('<pre class="tree"') and "├── src/" in out


def test_tree_block_option_wins_over_the_mode(monkeypatch):
    monkeypatch.setattr(cli, "layout_dot", lambda *a: pytest.fail("no diagram expected"))
    out = preprocess_tree_blocks(block(TREE, "text tree=text"), True, 150, mode="graph")
    assert out.startswith('<pre class="tree"')


def test_tree_mode_none_gives_the_block_back_without_options():
    out = preprocess_tree_blocks(block(TREE, "text tree=none"), True, 150)
    assert out == block(TREE, "text")


def test_tree_mode_svg():
    out = preprocess_tree_blocks(block(TREE, " tree=svg"), True, 150)
    assert 'src="data:image/svg+xml;base64,' in out


def test_tree_svg_becomes_text_for_other_engines():
    out = preprocess_tree_blocks(block(TREE), True, 150, mode="svg", pdf_engine="wkhtmltopdf")
    assert out.startswith('<pre class="tree"')


def test_tree_auto_keeps_a_readable_diagram(monkeypatch, capsys):
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: fake_png(400, 300))
    out = preprocess_tree_blocks(block(TREE), True, 150)
    assert "data:image/png;base64," in out and capsys.readouterr().err == ""


def test_tree_auto_falls_back_to_text_and_ranks_the_renderings(monkeypatch, capsys):
    # 4000 px wide: shrunk to a sixth, the 10 pt labels come out under 3 pt
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: fake_png(4000, 3000))
    out = preprocess_tree_blocks(block(TREE), True, 150)
    assert out.startswith('<pre class="tree"')
    err = capsys.readouterr().err
    assert "kept as text" in err and "best first" in err
    rows = [line.split() for line in err.splitlines()[1:]]
    applied = [row for row in rows if row[0] == "*"]
    assert len(applied) == 1 and applied[0][1] == "tree=text" and "(applied)" in applied[0]
    assert len(rows) == 6
    # the diagrams, unreadable, come last
    assert [row[0] for row in rows[-2:]] == ["tree=graph", "tree=graph"]


def test_tree_graph_mode_draws_an_unreadable_diagram_anyway(monkeypatch, capsys):
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: fake_png(4000, 3000))
    out = preprocess_tree_blocks(block(TREE), True, 150, mode="graph")
    assert "data:image/png;base64," in out and capsys.readouterr().err == ""


def test_tree_without_graphviz_is_fitted_text():
    out = preprocess_tree_blocks(block(TREE), False, 150)
    assert out.startswith('<pre class="tree"') and out.count("\n") == TREE.count("\n")
    out = preprocess_tree_blocks(block(TREE, " page=landscape"), False, 150)
    assert out.startswith('<div class="md2pdf-landscape">') and '<pre class="tree"' in out


def test_renderings_are_sorted_by_text_size(monkeypatch):
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: fake_png(4000, 3000))
    wide = "root/\n└── " + "x" * 100
    rows = tree_renderings(wide, parse_tree_to_dot(wide), DotOptions(), 150)
    assert {(r["mode"], r["page"]) for r in rows} == {
        (m, p) for m in ("graph", "text", "svg") for p in ("portrait", "landscape")}
    scores = [min(r["pt"], 9.0) - (0.5 if r.get("folded") else 0) for r in rows]
    assert scores == sorted(scores, reverse=True)
    assert rows[0]["page"] == "landscape" and rows[0]["mode"] in ("text", "svg")


# --- landscape --------------------------------------------------------------------

def test_dot_block_on_a_landscape_page(monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: seen.append(opts) or fake_png(1, 1))
    out = preprocess_dot_blocks(block("digraph{a}", "dot page=landscape"), True, 150)
    assert seen == [DotOptions(page="landscape")]
    assert out.startswith('<div class="md2pdf-landscape">\n\n<div class="dot-diagram">')
    assert out.endswith("</div>\n\n</div>")


def test_landscape_page_is_wider_for_the_scale():
    assert cli.display_scale(900, 600) < 1
    assert cli.display_scale(900, 600, "landscape") == 1


def test_css_leaves_the_landscape_page():
    assert "@page md2pdf-landscape { size: A4 landscape; }" in cli.CSS_TEMPLATE
    assert "break-after: page" in cli.CSS_TEMPLATE


# --- ASCII art --------------------------------------------------------------------

def test_art_option_draws_one_block_as_svg():
    text = block(BOX, "text art=svg") + "\n\n" + block(BOX)
    out = preprocess_box_art(text, mode="text")
    assert out.count("data:image/svg+xml;base64,") == 1 and out.count("<pre class") == 1


def test_art_option_works_when_the_mode_is_none():
    text = block(BOX, "text art=text") + "\n\n" + block(BOX)
    out = preprocess_box_art(text, mode="none")
    assert out.count('<pre class="box-art"') == 1 and out.endswith(block(BOX))


def test_art_none_gives_the_block_back():
    assert preprocess_box_art(block(BOX, "text art=none")) == block(BOX, "text")


def test_art_scale_none_keeps_nine_points(capsys):
    wide = "+" + "-" * 150 + "+\n|" + " " * 150 + "|\n+" + "-" * 150 + "+"
    assert "font-size:9.00pt" in preprocess_box_art(block(wide, "text scale=none"))
    assert "cut on the right" in capsys.readouterr().err
    assert "font-size:9.00pt" not in preprocess_box_art(block(wide))


def test_art_svg_scale_none_is_not_blown_up():
    out = preprocess_box_art(block(BOX, "text art=svg scale=none"))
    assert "width:100%" not in out and "width:" in out
    assert "width:100%" in preprocess_box_art(block(BOX, "text art=svg"))


# --- --verbose --------------------------------------------------------------------

def test_verbose_lists_the_tree_renderings_even_when_the_diagram_is_kept(monkeypatch, capsys):
    monkeypatch.setattr(cli, "VERBOSE", True)
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: fake_png(400, 300))
    preprocess_tree_blocks(block(TREE), True, 150)
    err = capsys.readouterr().err
    assert "drawn as a diagram" in err and "tree=graph" in err and "(applied)" in err


def test_verbose_lists_the_layouts_tried(monkeypatch, capsys):
    monkeypatch.setattr(cli, "VERBOSE", True)
    sizes = iter([(3000, 400), (700, 900)])
    monkeypatch.setattr(cli, "render_dot_png", lambda *a, **k: fake_png(*next(sizes)))
    monkeypatch.setattr(cli, "unflatten_source", lambda src: None)
    cli.layout_dot("digraph { a -> b }", DotOptions(auto=True), 150)
    lines = capsys.readouterr().err.splitlines()
    assert "3000x400 px" in lines[0] and "auto layout tries others" in lines[0]
    assert "largest first" in lines[1]
    assert lines[2].split()[:2] == ["*", "rankdir=LR"] and "(applied)" in lines[2]
    assert lines[3].split()[:2] == ["as", "written"]


def test_quiet_by_default(monkeypatch, capsys):
    sizes = iter([(3000, 400), (700, 900)])
    monkeypatch.setattr(cli, "render_dot_png", lambda *a, **k: fake_png(*next(sizes)))
    monkeypatch.setattr(cli, "unflatten_source", lambda src: None)
    cli.layout_dot("digraph { a -> b }", DotOptions(auto=True), 150)
    assert capsys.readouterr().err == ""


def test_cli_options():
    args = cli.build_parser().parse_args(["--tree", "text", "-v", "in.md"])
    assert args.tree == "text" and args.verbose
    args = cli.build_parser().parse_args(["in.md"])
    assert args.tree == "auto" and not args.verbose


def test_verbose_reports_forced_tree_modes_and_guessed_languages(monkeypatch, capsys):
    monkeypatch.setattr(cli, "VERBOSE", True)
    preprocess_tree_blocks(block(TREE, "text tree=text"), True, 150)
    cli.preprocess_code_languages("```\n#include <stdio.h>\nint main(void) { return 0; }\n```")
    apply_block_directives("<!-- md2pdf: tree=none -->\n```\nx\n```")
    err = capsys.readouterr().err
    assert "set as text at 9.0 pt (tree=text asked by the block)" in err
    assert "highlighted as c" in err
    assert "comment at line 1 given to the block at line 2" in err


# --- text blocks with lines too long ------------------------------------------------

def drawing(columns: int, rows: int = 4) -> str:
    return "\n".join("|" + "-" * (columns - 2) + "|" for _ in range(rows))


def test_a_block_that_fits_is_left_alone():
    text = block(drawing(cli._CODE_BLOCK_COLUMNS), "text")
    assert preprocess_wide_text(text) == text


def test_a_block_one_column_too_wide_is_fitted_without_shrinking():
    out = preprocess_wide_text(block(drawing(cli._CODE_BLOCK_COLUMNS + 1), "text"))
    assert out.startswith('<pre class="fitted-text"') and "font-size:9.00pt" in out


def test_a_wide_drawing_keeps_its_lines(capsys):
    art = drawing(150)
    out = preprocess_wide_text(block(art))
    assert out.count("\n") == art.count("\n") and "white-space:pre;" in out
    size = float(out.split("font-size:")[1].split("pt")[0])
    assert 150 * cli._MONO_ADVANCE * size <= cli.fitted_text_width_pt()
    assert "no line is folded" in capsys.readouterr().err


def test_long_prose_lines_are_left_to_fold():
    text = block("\n".join("word " * 60 for _ in range(4)), "text")
    assert preprocess_wide_text(text) == text


def test_readable_wide_text_is_fitted_even_if_not_a_drawing():
    out = preprocess_wide_text(block("\n".join("word " * 20 for _ in range(4)), "text"))
    assert out.startswith('<pre class="fitted-text"')


def test_untagged_code_is_left_to_the_highlighter():
    code = "#include <stdio.h>\nint main(void) { return " + "0 + " * 30 + "0; }"
    assert preprocess_wide_text(block(code)) == block(code)


def test_tagged_code_is_never_fitted():
    text = block("x = " + "1 + " * 40 + "1", "python")
    assert preprocess_wide_text(text) == text


def test_scale_none_leaves_a_wide_drawing_to_fold():
    assert preprocess_wide_text(block(drawing(150), "text scale=none")) == block(drawing(150), "text")


def test_wide_drawing_on_a_landscape_page_is_set_larger():
    portrait = preprocess_wide_text(block(drawing(150), "text"))
    turned = preprocess_wide_text(block(drawing(150), "text page=landscape"))
    size = lambda out: float(out.split("font-size:")[1].split("pt")[0])  # noqa: E731
    assert turned.startswith('<div class="md2pdf-landscape">') and size(turned) > size(portrait)


def test_fitted_size_is_rounded_down():
    # 97 columns: 8.036... must not become 8.04 and overflow the box
    size = cli.fitted_font_size(97)
    assert f"{size:.2f}" == "8.03" and size == round(size, 2)
    assert 97 * cli._MONO_ADVANCE * size <= cli.fitted_text_width_pt()


def test_box_art_text_has_its_own_padding():
    out = preprocess_box_art(block(BOX))
    assert "padding:6pt" in out and "white-space:pre;" in out
