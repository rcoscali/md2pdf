import base64
import json
import shutil
import subprocess

import pytest

from md2pdf import cli

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


def pandoc_ast(markdown):
    out = subprocess.run(["pandoc", "-f", "markdown", "-t", "json"], input=markdown,
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def pandoc_html(ast):
    return subprocess.run(["pandoc", "-f", "json", "-t", "html"], input=json.dumps(ast),
                          capture_output=True, text=True, check=True).stdout


DOC = ("Inline $a^2$ and $a^2$ again.\n\n$$\\int f$$\n\n- item $\\beta$\n\n"
       "| x |\n|---|\n| $\\gamma$ |\n\nNote[^1].\n\n[^1]: With $\\delta$.\n\n"
       "`$code$` and a price of 5 $.\n")


@needs_pandoc
def test_collect_math_finds_each_formula_once_in_document_order():
    assert cli.collect_math(pandoc_ast(DOC)) == [
        ("a^2", False), ("\\int f", True), ("\\beta", False),
        ("\\gamma", False), ("\\delta", False),
    ]


@needs_pandoc
def test_collect_math_without_formulas():
    assert cli.collect_math(pandoc_ast("No math, 5 $ only.\n")) == []


@needs_pandoc
def test_replace_math_uses_the_rendering_or_the_tex_source():
    ast = pandoc_ast("x $a$ y $$b<c$$ z $d$\n")
    html = pandoc_html(cli.replace_math(ast, {("a", False): "<img A>", ("b<c", True): None}))
    assert "<img A>" in html
    assert '<span class="math display"><code class="math-source">b&lt;c</code></span>' in html
    assert '<code class="math-source">d</code>' in html
    assert "math inline" not in html


def test_math_source_html_escapes_and_strips():
    assert cli.math_source_html(" a<b & c \n", False) == '<code class="math-source">a&lt;b &amp; c</code>'


def test_math_img_html_embeds_the_svg_sized_in_ex():
    snippet = cli.math_img_html("<svg/>", "a<b", False, 6.5, 2.25, 0.75)
    data = base64.b64encode(b"<svg/>").decode("ascii")
    assert snippet == (f'<img class="math" src="data:image/svg+xml;base64,{data}" alt="a&lt;b" '
                       'style="width:6.500ex;height:2.250ex;vertical-align:-0.750ex">')


def test_math_img_html_wraps_display_formulas():
    snippet = cli.math_img_html("<svg/>", "x", True, 1, 1, 0)
    assert snippet.startswith('<span class="math display"><img class="math" ')
    assert snippet.endswith("></span>")


def test_warn_bad_formula(capsys):
    cli._warn_bad_formula("  \\frac{a}{  \n", "unbalanced braces")
    assert capsys.readouterr().err == "Warning: formula left as TeX source (unbalanced braces): \\frac{a}{\n"
