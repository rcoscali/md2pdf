import shutil
import struct
import subprocess
import zlib

import pytest

from md2pdf import cli
from md2pdf.cli import DotOptions, apply_graph_attrs, parse_block_options


def test_parse_block_options_attrs_engine_auto():
    o = parse_block_options('rankdir=TB engine=neato auto=yes label="My graph"')
    assert o.engine == "neato"
    assert o.auto is True
    assert o.attrs == {"rankdir": "TB", "label": "My graph"}


def test_parse_block_options_empty():
    o = parse_block_options(None)
    assert (o.engine, o.attrs, o.auto) == (None, {}, None)


def test_parse_block_options_auto_no():
    assert parse_block_options("auto=No").auto is False


@pytest.mark.parametrize("tok", ["rankdir", "1x=2", "engine=bogus", "auto=maybe"])
def test_parse_block_options_bad_token_warns_and_skips(tok, capsys):
    o = parse_block_options(f"{tok} nodesep=0.3")
    assert o.attrs == {"nodesep": "0.3"}
    assert o.engine is None and o.auto is None
    assert f"ignoring dot block option '{tok}'" in capsys.readouterr().err


def test_parse_block_options_unbalanced_quote_warns(capsys):
    assert parse_block_options('label="oops').attrs == {}
    assert "ignoring dot block option" in capsys.readouterr().err


def test_merge_block_overrides_cli():
    cli_o = DotOptions(engine="neato", attrs={"rankdir": "LR", "nodesep": "1"}, auto=True)
    m = cli_o.merge(DotOptions(attrs={"rankdir": "TB"}, auto=False))
    assert m.engine == "neato"
    assert m.attrs == {"rankdir": "TB", "nodesep": "1"}
    assert m.auto is False


def test_merge_keeps_cli_when_block_silent():
    cli_o = DotOptions(engine="fdp", attrs={"a": "1"}, auto=True)
    m = cli_o.merge(DotOptions())
    assert (m.engine, m.attrs, m.auto) == ("fdp", {"a": "1"}, True)
    assert m.attrs is not cli_o.attrs


def test_apply_graph_attrs_before_last_brace():
    out = apply_graph_attrs("digraph G { subgraph s { a } b }", {"rankdir": "TB", "label": 'say "hi"'})
    assert out == 'digraph G { subgraph s { a } b \n  rankdir="TB";\n  label="say \\"hi\\"";\n}'


def test_apply_graph_attrs_noop():
    assert apply_graph_attrs("digraph{a}", {}) == "digraph{a}"
    assert apply_graph_attrs("not a graph", {"a": "1"}) == "not a graph"


def fake_png(w, h):
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr))


def test_png_size():
    assert cli.png_size(fake_png(640, 90)) == (640, 90)
    assert cli.png_size(b"GIF89a" + b"\0" * 30) is None
    assert cli.png_size(b"") is None


def test_display_scale():
    w, h = cli.PAGE_CONTENT_PX
    assert cli.display_scale(100, 100) == 1
    assert cli.display_scale(int(w * 2), 10) == pytest.approx(w / int(w * 2))
    assert cli.display_scale(10, int(h * 4)) == pytest.approx(h / int(h * 4))


@pytest.fixture
def fake_render(monkeypatch):
    """render_dot_png returns a fake PNG sized from markers in the source."""
    calls = []

    def render(src, dpi=150, engine="dot"):
        calls.append((src, engine))
        flipped = 'rankdir="TB"' in src or 'rankdir="BT"' in src
        unflat = "UNFLAT" in src
        w, h = {(False, False): (4000, 100), (True, False): (100, 1500),
                (False, True): (1500, 500), (True, True): (300, 1200)}[(flipped, unflat)]
        return fake_png(w, h)

    monkeypatch.setattr(cli, "render_dot_png", render)
    monkeypatch.setattr(cli, "unflatten_source", lambda s: s.replace("{", "{ UNFLAT", 1))
    return calls


LR = "digraph G { rankdir=LR; a -> b }"


def test_layout_without_auto_renders_once(fake_render):
    cli.layout_dot(LR, DotOptions(), 150)
    assert len(fake_render) == 1


def test_layout_auto_picks_best_candidate(fake_render):
    png = cli.layout_dot(LR, DotOptions(auto=True), 150)
    assert cli.png_size(png) == (300, 1200)       # flip + unflatten fits best
    assert len(fake_render) == 4


def test_layout_auto_keeps_forced_rankdir(fake_render):
    png = cli.layout_dot(LR, DotOptions(attrs={"rankdir": "LR"}, auto=True), 150)
    assert cli.png_size(png) == (1500, 500)       # only unflatten tried
    assert all('rankdir="LR"' in src for src, _ in fake_render)


def test_layout_auto_only_for_dot_engine(fake_render):
    png = cli.layout_dot(LR, DotOptions(engine="neato", auto=True), 150)
    assert cli.png_size(png) == (4000, 100)
    assert len(fake_render) == 1


def test_layout_auto_skips_fitting_diagram(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "render_dot_png", lambda s, dpi=150, engine="dot": calls.append(s) or fake_png(200, 200))
    cli.layout_dot(LR, DotOptions(auto=True), 150)
    assert len(calls) == 1


def test_layout_auto_requires_ten_percent_gain(monkeypatch):
    def render(src, dpi=150, engine="dot"):
        return fake_png(1000, 100) if 'rankdir="TB"' in src else fake_png(1050, 100)
    monkeypatch.setattr(cli, "render_dot_png", render)
    monkeypatch.setattr(cli, "unflatten_source", lambda s: None)
    assert cli.png_size(cli.layout_dot(LR, DotOptions(auto=True), 150)) == (1050, 100)


needs_dot = pytest.mark.skipif(shutil.which("dot") is None, reason="graphviz not installed")
CHAIN = "digraph G { rankdir=LR; " + " -> ".join(f"n{i}" for i in range(25)) + "; }"


@needs_dot
def test_real_auto_layout_shrinks_less():
    base = cli.png_size(cli.layout_dot(CHAIN, DotOptions(), 150))
    auto = cli.png_size(cli.layout_dot(CHAIN, DotOptions(auto=True), 150))
    assert cli.display_scale(*auto) > 1.10 * cli.display_scale(*base)


@needs_dot
def test_real_rankdir_override():
    w, h = cli.png_size(cli.layout_dot(CHAIN, DotOptions(attrs={"rankdir": "TB"}), 150))
    assert h > w


@needs_dot
def test_real_default_rendering_unchanged():
    direct = subprocess.run(["dot", "-Gdpi=150", "-Tpng"], input=CHAIN.encode(),
                            capture_output=True, check=True).stdout
    assert cli.layout_dot(CHAIN, DotOptions(), 150) == direct


@needs_dot
def test_real_engine_overrides_graph_layout():
    forced = cli.layout_dot("digraph G { layout=circo; a -> b -> c -> d -> a }",
                            DotOptions(engine="dot"), 150)
    plain = cli.layout_dot("digraph G { a -> b -> c -> d -> a }", DotOptions(), 150)
    assert forced == plain


def test_dot_block_regex_with_and_without_options():
    m = cli.DOT_BLOCK_RE.search("```dot rankdir=TB auto=yes\ndigraph{a}\n```")
    assert m.group(1) == "rankdir=TB auto=yes" and m.group(2) == "digraph{a}"
    m = cli.DOT_BLOCK_RE.search("```dot\ndigraph{a}\n```")
    assert m.group(1) is None and m.group(2) == "digraph{a}"
    assert cli.DOT_BLOCK_RE.search("```dotty\nx\n```") is None


def test_fallback_drops_block_options():
    out = cli.preprocess_dot_blocks("```dot rankdir=TB\ndigraph{a}\n```", False, 150)
    assert out == "```dot\ndigraph{a}\n```"


def test_block_options_override_cli(monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: seen.append(opts) or fake_png(1, 1))
    cli.preprocess_dot_blocks("```dot engine=fdp auto=no\ndigraph{a}\n```", True, 150,
                              DotOptions(engine="neato", attrs={"rankdir": "LR"}, auto=True))
    assert seen == [DotOptions(engine="fdp", attrs={"rankdir": "LR"}, auto=False)]


def test_tree_blocks_use_cli_options(monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "layout_dot", lambda src, opts, dpi: seen.append(opts) or fake_png(1, 1))
    tree = "```\nproject/\n├── src/\n│   ├── main.c\n│   └── utils.c\n└── Makefile\n```"
    out = cli.preprocess_tree_blocks(tree, True, 150, DotOptions(auto=True))
    assert seen == [DotOptions(auto=True)] and "data:image/png;base64," in out


def test_cli_dot_options():
    args = cli.build_parser().parse_args(
        ["--dot-engine", "neato", "--dot-attr", "rankdir=LR", "--dot-attr", "nodesep=0.3",
         "--dot-rankdir", "TB", "--dot-auto-layout", "in.md"])
    assert cli.dot_options_from_args(args) == DotOptions(
        engine="neato", attrs={"rankdir": "TB", "nodesep": "0.3"}, auto=True)


def test_cli_dot_options_default():
    args = cli.build_parser().parse_args(["in.md"])
    assert cli.dot_options_from_args(args) == DotOptions()


@pytest.mark.parametrize("argv", [["--dot-attr", "rankdir"], ["--dot-attr", "=x"],
                                  ["--dot-engine", "bogus"], ["--dot-attr", "engine=neato"],
                                  ["--dot-attr", "auto=yes"], ["--dot-rankdir", "bogus"]])
def test_cli_dot_options_errors(argv):
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(argv + ["in.md"])
    assert exc.value.code == 2
