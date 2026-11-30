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
