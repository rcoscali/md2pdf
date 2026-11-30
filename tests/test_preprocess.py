from md2pdf.cli import (extract_title, is_tree_content, parse_tree_to_dot,
                        preprocess_dot_blocks, preprocess_tree_blocks)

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
