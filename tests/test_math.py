import base64
import json
import os
import re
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


def test_mathjax_img_without_an_ex_width_is_none():
    svg = ('<svg style="vertical-align: -0.566ex; min-width: 10.697ex;" '
           'xmlns="http://www.w3.org/2000/svg" width="100%" height="2.262ex" '
           'viewBox="0 -750 4420 1000"></svg>')
    assert cli._mathjax_img(svg, "x \\tag{1}", True) is None


@pytest.mark.parametrize("tex, expected", [
    ("x \\tag{1}", ("x ", "(1)")),
    ("x \\tag*{A}", ("x ", "A")),
    ("x \\tag*{}", ("x ", "")),
    ("x \\tag{\\alpha}", ("x \\tag{\\alpha}", None)),
    ("x \\tag{ 2a }", ("x ", "(2a)")),
    ("x \\tag{1} \\tag{2}", ("x \\tag{1} \\tag{2}", None)),
    ("x \\tag{$a$}", ("x \\tag{$a$}", None)),
    ("x", ("x", None)),
])
def test_split_tag(tex, expected):
    assert cli._split_tag(tex) == expected


def test_render_math_gives_the_engine_the_body_and_inserts_the_tag(monkeypatch):
    seen = []

    def mathjax(items):
        seen.append(items)
        return {item: f'<span class="math display"><img>{item[0]}</span>' for item in items}

    monkeypatch.setattr(cli, "render_mathjax", mathjax)
    tagged, same_body, plain = ("E \\tag{1}", True), ("E \\tag*{A}", True), ("y", False)
    rendered = cli.render_math([tagged, same_body, plain], "mathjax")
    assert seen == [[("E ", True), ("y", False)]]
    assert rendered[tagged] == ('<span class="math display"><img>E <span class="math-tag">(1)'
                                '</span></span>')
    assert '<span class="math-tag">A</span></span>' in rendered[same_body]
    assert rendered[plain] == '<span class="math display"><img>y</span>'


def test_render_math_empty_starred_tag_adds_no_label(monkeypatch):
    monkeypatch.setattr(cli, "render_mathjax", lambda items: {
        item: f'<span class="math display"><img>{item[0]}</span>' for item in items})
    item = ("E \\tag*{}", True)
    assert cli.render_math([item], "mathjax")[item] == '<span class="math display"><img>E </span>'


def test_render_math_tagged_formula_rejected_stays_none(monkeypatch):
    monkeypatch.setattr(cli, "render_mathjax", lambda items: {items[0]: None})
    item = ("E \\tag{1}", True)
    assert cli.render_math([item], "mathjax") == {item: None}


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
    assert seen["env"]["NODE_PATH"] == os.path.join("/data/mathjax", "node_modules")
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


# --- LaTeX ---

needs_latex = pytest.mark.skipif(
    not (shutil.which("latex") and shutil.which("dvisvgm")), reason="latex/dvisvgm not installed")


@pytest.mark.parametrize("tex, balanced", [
    ("\\frac{a}{b}", True), ("\\{ x \\}", True), ("a \\\\ {b}", True),
    ("\\frac{a}{", False), ("}{", False), ("{", False),
])
def test_braces_balanced(tex, balanced):
    assert cli._braces_balanced(tex) is balanced


def test_latex_document_maps_each_formula_to_its_lines():
    source, spans = cli._latex_document([("a", False), ("b\nc", True), ("d % e", False)], "md2pdf-t")
    lines = source.splitlines()
    box = "\\setbox\\mdbox\\hbox{$"
    end = ("$}\\typeout{md2pdf-t:\\the\\wd\\mdbox,\\the\\ht\\mdbox,\\the\\dp\\mdbox}"
           "\\shipout\\hbox{\\raise\\dp\\mdbox\\box\\mdbox}")
    assert spans == [(5, 6), (7, 9), (10, 11)]
    assert lines[4] == box + "a"
    assert lines[5] == end
    assert lines[6:9] == [box + "\\displaystyle b", "c", end]
    assert lines[9] == box + "d % e"
    assert lines[-1] == "\\end{document}"


def test_render_latex_without_tools_raises(monkeypatch):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None if name == "dvisvgm" else "/usr/bin/" + name)
    with pytest.raises(cli.MathError, match="'dvisvgm' not found"):
        cli.render_latex([("a", False)])


def fake_tex_tools(monkeypatch, log="", pages=1, sizes=None, size_line="4.30554pt,4.30554pt,0.0pt"):
    """latex writes *log* and one size line per formula (*sizes* of them);
    dvisvgm writes *pages* SVGs. Returns the recorded dvisvgm command."""
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/" + name)
    seen = {}

    def run(cmd, cwd=None, **kw):
        if cmd[0] == "latex":
            with open(f"{cwd}/math.tex", encoding="utf-8") as f:
                source = f.read()
            tag = re.search(r"\\typeout\{(md2pdf-[0-9a-f]+):", source)[1]
            count = source.count("\\typeout{") if sizes is None else sizes
            with open(f"{cwd}/math.log", "w") as f:
                f.write("".join(f"{tag}:{size_line}\n" for _ in range(count)) + log)
            seen["latex"] = kw
            return done(rc=1 if log else 0)
        seen["cmd"] = cmd
        seen["dvisvgm"] = kw
        for n in range(1, pages + 1):
            with open(f"{cwd}/p{n}.svg", "w") as f:
                f.write("<svg version='1.1' xmlns='http://www.w3.org/2000/svg'></svg>")
        return done()

    monkeypatch.setattr(cli.subprocess, "run", run)
    return seen


def test_render_latex_page_count_mismatch_raises(monkeypatch):
    fake_tex_tools(monkeypatch, pages=1)
    with pytest.raises(cli.MathError, match="1 pages for 2 formulas"):
        cli.render_latex([("a", False), ("b", False)])


def test_render_latex_count_error_names_the_first_latex_error(monkeypatch):
    fake_tex_tools(monkeypatch, log="! Emergency stop.\n", pages=0, sizes=0)
    with pytest.raises(cli.MathError, match=r"0 pages for 2 formulas: ! Emergency stop\."):
        cli.render_latex([("a", False), ("b", False)])


def test_render_latex_size_line_mismatch_raises(monkeypatch):
    fake_tex_tools(monkeypatch, pages=1, sizes=0)
    with pytest.raises(cli.MathError, match="1 pages for 1 formulas"):
        cli.render_latex([("a", False)])


def test_render_latex_error_outside_the_formulas_raises(monkeypatch):
    fake_tex_tools(monkeypatch, log="! Undefined control sequence.\nl.2 \\usepackage\n", pages=1)
    with pytest.raises(cli.MathError, match="outside the formulas"):
        cli.render_latex([("a", False)])


def test_render_latex_sizes_in_ex(monkeypatch):
    fake_tex_tools(monkeypatch, pages=1)
    svg = ("<svg width='4.289455pt' height='4.289455pt' viewBox='0 0 4.289455 4.289455' "
           "version='1.1' xmlns='http://www.w3.org/2000/svg'></svg>")
    assert cli.render_latex([("a", False)]) == {
        ("a", False): cli.math_img_html(svg, "a", False, 1.0, 1.0, 0.0)}


def test_render_latex_never_generates_fonts_or_reads_the_terminal(monkeypatch):
    monkeypatch.setenv("TEXMFOUTPUT", "/somewhere")
    seen = fake_tex_tools(monkeypatch, pages=1)
    cli.render_latex([("a", False)])
    assert "--no-mktexmf" in seen["cmd"]
    for tool in ("latex", "dvisvgm"):
        env = seen[tool]["env"]
        assert "TEXMFOUTPUT" not in env
        for key in ("MKTEXTFM", "MKTEXMF", "MKTEXPK", "MKTEXFMT"):
            assert env[key] == "0"
        assert env["openin_any"] == env["openout_any"] == "p"
        assert env["max_print_line"] == "1000"
        assert seen[tool]["stdin"] is subprocess.DEVNULL


def test_render_latex_clamps_a_negative_width(monkeypatch):
    fake_tex_tools(monkeypatch, pages=1, size_line="-20.0pt,4.30554pt,0.0pt")
    html_out = cli.render_latex([("\\hspace{-20pt}", False)])[("\\hspace{-20pt}", False)]
    svg = base64.b64decode(re.search(r"base64,([^\"]+)", html_out)[1]).decode()
    assert "viewBox='0 0 0.000000 " in svg and "width='0.000000pt'" in svg
    assert "width:0.000ex" in html_out


def test_render_latex_turns_every_dvisvgm_special_off(monkeypatch):
    seen = fake_tex_tools(monkeypatch, pages=1)
    cli.render_latex([("a", False)])
    assert "--no-specials" in seen["cmd"]
    assert "--bbox=none" in seen["cmd"]


def test_render_latex_keeps_dvisvgm_cache_and_tmp_in_the_work_dir(monkeypatch):
    seen = fake_tex_tools(monkeypatch, pages=1)
    cli.render_latex([("a", False)])
    assert "--cache=none" in seen["cmd"]
    assert "--tmpdir=." in seen["cmd"]


@needs_latex
def test_render_latex_real_batch(capsys):
    items = [("\\frac{a}{b}", False), ("\\undefinedmacro x", False), ("\\frac{a}{", False),
             ("x % not a comment end", False), ("\\sum_{n=1}^{\\infty} \\frac{1}{n^2}", True)]
    rendered = cli.render_latex(items)
    assert rendered[("\\undefinedmacro x", False)] is None
    assert rendered[("\\frac{a}{", False)] is None
    for item in (items[0], items[3], items[4]):
        assert rendered[item].count('<img class="math" src="data:image/svg+xml;base64,') == 1
    assert "vertical-align:-0.000ex" not in rendered[items[0]]  # a fraction has depth
    assert rendered[items[4]].startswith('<span class="math display">')
    err = capsys.readouterr().err
    assert "Warning: LaTeX rejected formula (LaTeX error), using MathJax: \\undefinedmacro x" in err
    assert "Warning: LaTeX rejected formula (unbalanced braces), using MathJax: \\frac{a}{" in err


@needs_latex
def test_render_latex_cannot_make_metafont_generate_a_font(monkeypatch, tmp_path):
    var = tmp_path / "var"
    var.mkdir()
    monkeypatch.setenv("TEXMFVAR", str(var))
    monkeypatch.setenv("TEXMFCACHE", str(var))
    leftovers = []
    run_tool = cli._run_math_tool

    def spy(cmd, cwd, env=None):
        result = run_tool(cmd, cwd, env)
        leftovers.extend(n for n in os.listdir(cwd) if n.startswith(("zzqevil.", "missfont")))
        return result

    monkeypatch.setattr(cli, "_run_math_tool", spy)
    tex = ("\\immediate\\openout3=zzqevil.mf \\immediate\\write3{beginchar(65,1pt\\#,1pt\\#,0);"
           "endchar;end}\\immediate\\closeout3 \\font\\zz=zzqevil \\zz A")
    cli.render_latex([(tex, False)])
    assert set(leftovers) == {"zzqevil.mf"}  # METAFONT left no log, gf or missfont.log
    assert list(var.rglob("zzqevil*")) == []


@needs_latex
def test_render_latex_postscript_special_cannot_write_files(tmp_path):
    target = tmp_path / "pwned"
    tex = ("x\\special{ps: (" + str(target)
           + ") (w) file dup (owned) writestring closefile}")
    rendered = cli.render_latex([(tex, False)])
    assert not target.exists()
    assert "<img" in rendered[(tex, False)]


# --- Engine chain, convert() and CLI wiring ---

def test_render_math_none_renders_nothing(monkeypatch):
    monkeypatch.setattr(cli, "render_mathjax", lambda items: pytest.fail("MathJax called"))
    assert cli.render_math([("a", False)], "none") == {}


def test_render_math_latex_falls_back_to_mathjax(monkeypatch, capsys):
    def no_latex(items):
        raise cli.MathError("'latex' not found")
    monkeypatch.setattr(cli, "render_latex", no_latex)
    monkeypatch.setattr(cli, "render_mathjax", lambda items: {items[0]: "<img>"})
    assert cli.render_math([("a", False)], "latex") == {("a", False): "<img>"}
    assert ("Warning: LaTeX math rendering unavailable ('latex' not found), using MathJax"
            in capsys.readouterr().err)


def test_render_math_mathjax_failure_leaves_tex_source(monkeypatch, capsys):
    def no_node(items):
        raise cli.MathError("npm not found")
    monkeypatch.setattr(cli, "render_mathjax", no_node)
    assert cli.render_math([("a", False)], "mathjax") == {}
    assert capsys.readouterr().err.count("Warning: math left as TeX source: npm not found") == 1


def test_render_math_latex_success_skips_mathjax(monkeypatch):
    monkeypatch.setattr(cli, "render_latex", lambda items: {items[0]: "<img L>"})
    monkeypatch.setattr(cli, "render_mathjax", lambda items: pytest.fail("MathJax called"))
    assert cli.render_math([("a", False)], "latex") == {("a", False): "<img L>"}


def test_render_math_latex_retries_rejected_formulas_with_mathjax(monkeypatch):
    a, b = ("a", False), ("b", False)
    seen = []

    def mathjax(items):
        seen.append(items)
        return {b: "<img M>"}

    monkeypatch.setattr(cli, "render_latex", lambda items: {a: "<img L>", b: None})
    monkeypatch.setattr(cli, "render_mathjax", mathjax)
    assert cli.render_math([a, b], "latex") == {a: "<img L>", b: "<img M>"}
    assert seen == [[b]]


def test_render_math_latex_retry_failure_leaves_tex_source(monkeypatch, capsys):
    a = ("a", False)

    def no_node(items):
        raise cli.MathError("npm not found")

    monkeypatch.setattr(cli, "render_latex", lambda items: {a: None})
    monkeypatch.setattr(cli, "render_mathjax", no_node)
    assert cli.render_math([a], "latex") == {a: None}
    assert "Warning: math left as TeX source: npm not found" in capsys.readouterr().err


def capture_math_pandoc(monkeypatch):
    """Run convert() with real pandoc for the JSON step and a recorded final call."""
    real_run = subprocess.run
    seen = {"engines": []}

    def run(cmd, **kw):
        if cmd[0] == "pandoc" and "-t" in cmd:
            seen["json_cmd"] = cmd
            return real_run(cmd, **kw)
        seen["cmd"] = cmd
        if "json" in cmd:
            with open(cmd[1], encoding="utf-8") as f:
                seen["ast"] = json.load(f)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    def fake_render(items, engine):
        seen["engines"].append(engine)
        return {item: f"<img {item[0]}>" for item in items}

    monkeypatch.setattr(cli, "render_math", fake_render)
    monkeypatch.setattr(cli, "highlight_css", lambda style: "")
    monkeypatch.setattr(cli, "pandoc_highlight_args", lambda style: [])
    monkeypatch.setattr(cli, "pdf_engine_available", lambda engine: True)
    monkeypatch.setattr(cli.subprocess, "run", run)
    return seen


def convert_md(tmp_path, text, **kw):
    md = tmp_path / "doc.md"
    md.write_text(text, encoding="utf-8")
    ok = cli.convert(str(md), str(tmp_path / "doc.pdf"), use_dot=False, use_mermaid=False, **kw)
    return ok, md


@needs_pandoc
def test_convert_renders_math_through_the_json_ast(monkeypatch, tmp_path):
    seen = capture_math_pandoc(monkeypatch)
    ok, md = convert_md(tmp_path, "# T\n\nSee $x^2$.\n")
    assert ok
    assert seen["engines"] == ["mathjax"]
    assert seen["json_cmd"][-2:] == ["-t", "json"]
    assert seen["cmd"][2:4] == ["-f", "json"]
    assert seen["cmd"][1].endswith(".json")
    assert '"<img x^2>"' in json.dumps(seen["ast"])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["doc.md"]  # temp files removed


@needs_pandoc
def test_convert_passes_the_chosen_engine(monkeypatch, tmp_path):
    seen = capture_math_pandoc(monkeypatch)
    assert convert_md(tmp_path, "$x$\n", math_engine="latex")[0]
    assert seen["engines"] == ["latex"]


@needs_pandoc
def test_convert_without_dollar_keeps_a_single_pandoc_call(monkeypatch, tmp_path):
    seen = capture_math_pandoc(monkeypatch)
    assert convert_md(tmp_path, "# T\n\nNo math.\n")[0]
    assert "json_cmd" not in seen and seen["engines"] == []
    assert seen["cmd"][1].endswith(".md") and "json" not in seen["cmd"]


@needs_pandoc
def test_convert_with_dollar_but_no_formula_converts_the_markdown(monkeypatch, tmp_path):
    seen = capture_math_pandoc(monkeypatch)
    assert convert_md(tmp_path, "A price of 5 $.\n")[0]
    assert seen["engines"] == []
    assert seen["cmd"][1].endswith(".md")


def test_math_ast_path_failure_warns_and_returns_none(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "pandoc: boom\n"))
    assert cli.math_ast_path(str(tmp_path / "x.md"), str(tmp_path), "mathjax") is None
    assert "Warning: math formulas not rendered: pandoc: boom" in capsys.readouterr().err


def test_math_ast_path_prints_pandoc_warnings(monkeypatch, tmp_path, capsys):
    ast = json.dumps({"pandoc-api-version": [1, 23], "meta": {}, "blocks": [
        {"t": "Para", "c": [{"t": "Math", "c": [{"t": "InlineMath"}, "x"]}]}]})
    monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, 0, ast, "[WARNING] Duplicate link reference\n"))
    monkeypatch.setattr(cli, "render_math", lambda items, engine: {})
    path = cli.math_ast_path(str(tmp_path / "x.md"), str(tmp_path), "mathjax")
    assert path is not None
    assert "[WARNING] Duplicate link reference" in capsys.readouterr().err


def test_math_ast_path_stays_silent_when_there_is_no_formula(monkeypatch, tmp_path, capsys):
    ast = json.dumps({"pandoc-api-version": [1, 23], "meta": {}, "blocks": []})
    monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(
        cmd, 0, ast, "[WARNING] Duplicate link reference\n"))
    assert cli.math_ast_path(str(tmp_path / "x.md"), str(tmp_path), "mathjax") is None
    assert capsys.readouterr().err == ""


def test_math_ast_path_removes_a_partial_file(monkeypatch, tmp_path, capsys):
    ast = json.dumps({"pandoc-api-version": [1, 23], "meta": {}, "blocks": [
        {"t": "Para", "c": [{"t": "Math", "c": [{"t": "InlineMath"}, "x"]}]}]})
    monkeypatch.setattr(cli.subprocess, "run",
                        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, ast, ""))
    monkeypatch.setattr(cli, "render_math", lambda items, engine: {})

    def full_disk(obj, f):
        f.write("{")
        raise OSError("disk full")

    monkeypatch.setattr(cli.json, "dump", full_disk)
    assert cli.math_ast_path(str(tmp_path / "x.md"), str(tmp_path), "mathjax") is None
    assert list(tmp_path.iterdir()) == []
    assert "Warning: math formulas not rendered: disk full" in capsys.readouterr().err


def test_parser_math_default_and_choices(capsys):
    assert cli.build_parser().parse_args(["in.md"]).math == "mathjax"
    assert cli.build_parser().parse_args(["--math", "latex", "in.md"]).math == "latex"
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--math", "katex", "in.md"])
    assert "invalid choice" in capsys.readouterr().err


def test_main_passes_the_math_engine(monkeypatch, tmp_path):
    md = tmp_path / "doc.md"
    md.write_text("# T\n", encoding="utf-8")
    seen = {}

    def fake_convert(input_path, pdf, **kw):
        seen.update(kw)
        return True

    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "convert", fake_convert)
    monkeypatch.setattr(cli.sys, "argv", ["md2pdf", "--pdf-engine", "wkhtmltopdf",
                                          "--math", "none", str(md), str(tmp_path / "o.pdf")])
    cli.main()  # returns normally on success
    assert seen["math_engine"] == "none"
