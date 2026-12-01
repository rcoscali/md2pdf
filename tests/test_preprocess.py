from md2pdf.cli import (
    box_art_font_size,
    box_art_to_unicode,
    extract_title,
    is_tree_content,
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


def test_blocks_unchanged_without_dot():
    text = "```dot\ndigraph G { A -> B; }\n```\n\n```\n" + TREE + "```\n"
    out = preprocess_tree_blocks(preprocess_dot_blocks(text, False, 150), False, 150)
    assert out == text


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

    assert cli.convert(str(md), str(tmp_path / "b.pdf"), use_box_art=False, **kw)
    assert "box-art" not in seen["md"] and "+------+" in seen["md"]
