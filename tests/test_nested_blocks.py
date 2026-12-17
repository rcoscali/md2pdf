import shutil

import pytest

from md2pdf.cli import preprocess_dot_blocks, preprocess_nested_blocks


def shout(block: str) -> str:
    """A stand-in for the passes: rewrites the block as one HTML line."""
    body = block.split("\n", 1)[1].rsplit("\n", 1)[0]
    return f"<div>{body.upper()}</div>"


def keep(block: str) -> str:
    return block


def test_a_block_in_a_list_item_keeps_the_indentation_of_its_item():
    text = "1. Step:\n\n   ```dot\n   a -> b\n   ```\n\n2. Next\n"
    assert preprocess_nested_blocks(text, shout) == \
        "1. Step:\n\n   <div>A -> B</div>\n\n2. Next\n"


def test_a_block_in_a_quote_keeps_the_quote_marker():
    text = "> Note:\n>\n> ```dot\n> a -> b\n> ```\n>\n> after\n"
    assert preprocess_nested_blocks(text, shout) == \
        "> Note:\n>\n> <div>A -> B</div>\n>\n> after\n"


def test_a_block_in_a_sub_list_item():
    text = "- one\n  - two\n\n    ```dot\n    x\n    ```\n"
    assert preprocess_nested_blocks(text, shout) == "- one\n  - two\n\n    <div>X</div>\n"


def test_a_list_inside_a_quote():
    text = "> 1. a\n>\n>    ```dot\n>    x\n>    ```\n"
    assert preprocess_nested_blocks(text, shout) == "> 1. a\n>\n>    <div>X</div>\n"


def test_blank_lines_in_the_body_of_a_list_block_are_given_to_the_passes():
    seen = []

    def spy(block):
        seen.append(block)
        return block

    preprocess_nested_blocks("- a\n\n  ```dot\n  x\n\n  y\n  ```\n", spy)
    assert seen == ["```dot\nx\n\ny\n```"]


def test_a_longer_closing_fence_closes_the_block():
    text = "- a\n\n  ```dot\n  x\n  ````\n"
    assert preprocess_nested_blocks(text, shout) == "- a\n\n  <div>X</div>\n"


def test_a_block_the_passes_leave_alone_is_left_as_it_was():
    text = "- a\n\n  ```python\n  print(1)\n  ```\n"
    assert preprocess_nested_blocks(text, keep) == text


def test_top_level_blocks_are_not_touched():
    text = "```dot\na -> b\n```\n"
    assert preprocess_nested_blocks(text, shout) == text


def test_a_fence_inside_a_top_level_block_is_content():
    text = "````markdown\n- a\n\n  ```dot\n  x\n  ```\n````\n"
    assert preprocess_nested_blocks(text, shout) == text


def test_an_indented_fence_that_is_not_in_a_container_is_content():
    text = "Paragraph.\n\n        ```dot\n        x\n        ```\n"
    assert preprocess_nested_blocks(text, shout) == text


def test_an_unterminated_block_is_left_alone():
    text = "- a\n\n  ```dot\n  x\n"
    assert preprocess_nested_blocks(text, shout) == text


def test_several_blocks_are_all_rendered():
    text = "- a\n\n  ```dot\n  one\n  ```\n\n- b\n\n  ```dot\n  two\n  ```\n"
    assert preprocess_nested_blocks(text, shout) == \
        "- a\n\n  <div>ONE</div>\n\n- b\n\n  <div>TWO</div>\n"


@pytest.mark.skipif(not shutil.which("dot"), reason="graphviz not installed")
def test_a_dot_block_in_a_list_becomes_an_image():
    text = "1. Step:\n\n   ```dot\n   digraph { a -> b }\n   ```\n"
    out = preprocess_nested_blocks(
        text, lambda block: preprocess_dot_blocks(block, True, 96))
    assert "```dot" not in out
    assert out.split("\n")[2].startswith('   <div class="dot-diagram"><img src="data:image/png')
