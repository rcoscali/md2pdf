"""A lone `---` is read by pandoc as the opening of a YAML metadata block,
wherever it sits (`yaml_metadata_block`): the conversion fails, or valid-YAML
content silently disappears from the PDF. md2pdf rewrites such rules as `***`.
"""
from md2pdf.cli import preprocess_horizontal_rules as rules


def test_lone_rule_becomes_a_rule_pandoc_does_not_read_as_yaml():
    assert rules("# Title\n\nprose\n\n---\n\nmore\n") == \
        "# Title\n\nprose\n\n***\n\nmore\n"


def test_leading_frontmatter_is_preserved():
    text = ("---\nname: a-doc\ndescription: a sentence\n---\n\n"
            "# Title\n\nprose\n\n---\n\nmore\n")
    out = rules(text)
    assert out.startswith("---\nname: a-doc")
    assert "\n---\n\n# Title" in out
    assert "\n***\n" in out


def test_dashes_inside_a_fenced_block_are_untouched():
    text = "# T\n\n```yaml\n---\nkey: value\n---\n```\n\nprose\n\n---\n\nend\n"
    out = rules(text)
    assert "```yaml\n---\nkey: value\n---\n```" in out
    assert out.count("***") == 1


def test_setext_heading_underline_is_not_a_rule():
    text = "# T\n\nSubtitle\n---\n\nprose\n"
    assert rules(text) == text


def test_other_rule_forms_are_left_alone():
    text = "# T\n\nprose\n\n***\n\nmore\n\n___\n\nend\n"
    assert rules(text) == text


def test_rule_without_blank_line_before_is_neutralised_too():
    assert "***" in rules("# T\n\n- list\n\n---\nmore\n")
