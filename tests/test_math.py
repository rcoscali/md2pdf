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


# --- MathJax ---

MJ_SVG = ('<svg style="vertical-align: -0.798ex;" xmlns="http://www.w3.org/2000/svg" '
          'width="6.889ex" height="2.685ex" viewBox="0 -833.9 3045.1 1186.7">'
          '<rect width="9ex" height="9ex"/></svg>')


def done(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


@pytest.fixture
def data_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture(autouse=True)
def reset_mathjax_cache():
    cli._mathjax_resolved.clear()
    yield
    cli._mathjax_resolved.clear()


def write_mathjax_package(root, version=cli.MATHJAX_VERSION):
    pkg = root / "node_modules" / "mathjax-full" / "package.json"
    pkg.parent.mkdir(parents=True, exist_ok=True)
    pkg.write_text(json.dumps({"name": "mathjax-full", "version": version}))


def test_pinned_mathjax_already_installed_skips_npm(monkeypatch, data_home):
    write_mathjax_package(data_home / "md2pdf" / f"mathjax-{cli.MATHJAX_VERSION}")
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("npm called"))
    assert cli.pinned_mathjax() == cli.mathjax_dir()


def test_pinned_mathjax_installs_the_pinned_package(monkeypatch, data_home, capsys):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        write_mathjax_package(data_home / "md2pdf" / f"mathjax-{cli.MATHJAX_VERSION}")
        return done()

    monkeypatch.setattr(cli.subprocess, "run", run)
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/npm" if name == "npm" else None)
    assert cli.pinned_mathjax() == cli.mathjax_dir()
    assert calls[1] == ["/usr/bin/npm", "install", "--prefix", cli.mathjax_dir(), "--no-audit",
                        "--no-fund", "--loglevel=error", f"mathjax-full@{cli.MATHJAX_VERSION}"]
    assert f"installing mathjax-full {cli.MATHJAX_VERSION}" in capsys.readouterr().err


def test_pinned_mathjax_without_npm_raises_math_error(monkeypatch, data_home):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    with pytest.raises(cli.MathError, match="npm not found"):
        cli.pinned_mathjax()


def test_get_mathjax_tries_the_install_once(monkeypatch):
    attempts = []

    def failing():
        attempts.append(1)
        raise cli.MathError("npm not found")

    monkeypatch.setattr(cli, "pinned_mathjax", failing)
    for _ in range(2):
        with pytest.raises(cli.MathError, match="npm not found"):
            cli.get_mathjax()
    assert len(attempts) == 1


def fake_node(monkeypatch, result):
    """Stub the MathJax install and the node run; record what node got."""
    seen = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, input=kw.get("input"), env=kw.get("env"), timeout=kw.get("timeout"))
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(cli, "get_mathjax", lambda: "/data/mathjax")
    monkeypatch.setattr(cli.subprocess, "run", run)
    return seen


def test_render_mathjax_sends_the_batch_and_sizes_from_the_root_svg(monkeypatch):
    seen = fake_node(monkeypatch, done(out=json.dumps([{"svg": MJ_SVG}])))
    rendered = cli.render_mathjax([("a", False)])
    assert seen["cmd"] == ["node", "-e", cli.MATHJAX_SCRIPT]
    assert json.loads(seen["input"]) == [{"tex": "a", "display": False}]
    assert seen["env"]["NODE_PATH"] == "/data/mathjax/node_modules"
    assert seen["timeout"] == cli.MATH_TIMEOUT
    assert rendered == {("a", False): cli.math_img_html(MJ_SVG, "a", False, 6.889, 2.685, 0.798)}


def test_render_mathjax_without_vertical_align_sits_on_the_baseline(monkeypatch):
    svg = MJ_SVG.replace('style="vertical-align: -0.798ex;" ', "")
    fake_node(monkeypatch, done(out=json.dumps([{"svg": svg}])))
    assert cli.render_mathjax([("a", True)]) == {
        ("a", True): cli.math_img_html(svg, "a", True, 6.889, 2.685, 0.0)}


def test_render_mathjax_rejected_formula_warns_and_stays_source(monkeypatch, capsys):
    fake_node(monkeypatch, done(out=json.dumps(
        [{"svg": MJ_SVG}, {"error": "Undefined control sequence \\foo"}])))
    rendered = cli.render_mathjax([("a", False), ("\\foo x", False)])
    assert rendered[("\\foo x", False)] is None
    assert rendered[("a", False)] is not None
    assert ("Warning: formula left as TeX source (Undefined control sequence \\foo): \\foo x"
            in capsys.readouterr().err)


@pytest.mark.parametrize("result, reason", [
    (done(rc=1, err="Error: Cannot find module 'mathjax-full'\n    at x\n"),
     "MathJax failed: Error: Cannot find module 'mathjax-full'"),
    (done(out="not json"), "MathJax returned unexpected output"),
    (done(out="[]"), "MathJax returned unexpected output"),
    (subprocess.TimeoutExpired(["node"], 120), "MathJax timed out after 120 s"),
    (FileNotFoundError(2, "No such file or directory", "node"), "cannot run node"),
])
def test_render_mathjax_failures_raise_math_error(monkeypatch, result, reason):
    fake_node(monkeypatch, result)
    with pytest.raises(cli.MathError, match=reason.replace("(", r"\(").replace(")", r"\)")):
        cli.render_mathjax([("a", False)])
