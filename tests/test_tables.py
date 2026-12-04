"""Tables with long unbreakable words, and the table-of-contents options."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf import cli

pypdf = pytest.importorskip("pypdf")

SRC = Path(__file__).resolve().parents[1] / "src"

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


def needs_engine(test):
    return pytest.mark.integration(needs_pandoc(test))

LONG_PATH = "/home/user/some/very/long/path/without/any/space/in/it/that/goes/on/and/on/file.txt"
LONG_ID = "FRQ_IDPS_IDSS_KMGR_RTE_0230_FRQ_IDPS_IDSS_KMGR_RTE_0240_FRQ_IDPS_IDSS_KMGR_RTE_0250"


def _html(tmp_path, markdown: str) -> str:
    lua = tmp_path / "tables.lua"
    lua.write_text(cli.TABLE_FILTER_LUA, encoding="utf-8")
    res = subprocess.run(["pandoc", "-f", "markdown", "-t", "html", f"--lua-filter={lua}"],
                         input=markdown, capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    return res.stdout


def _run(tmp_path, markdown: str, *options):
    md = tmp_path / "doc.md"
    md.write_text(markdown, encoding="utf-8")
    out = tmp_path / "doc.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900, check=False)
    assert res.returncode == 0, res.stderr
    return pypdf.PdfReader(str(out))


@needs_pandoc
def test_table_that_fits_is_left_alone(tmp_path):
    html = _html(tmp_path, "| Option | Default |\n|---|---|\n| `--toc-depth N` | 3 |\n")
    assert "md2pdf-long" not in html
    assert "<code>--toc-depth N</code>" in html


@needs_pandoc
def test_long_code_is_cut_after_separators(tmp_path):
    html = _html(tmp_path, f"| A | B |\n|---|---|\n| `{LONG_ID}` | `{LONG_PATH}` |\n")
    assert '<code class="md2pdf-long"><span>' in html
    assert "<span>/home/</span><span>user/</span>" in html
    # Nothing is added to the text itself.
    text = html.replace("<span>", "").replace("</span>", "")
    assert LONG_PATH in text and LONG_ID in text


@needs_pandoc
def test_long_plain_word_is_cut_and_escaped(tmp_path):
    word = "a<b&c" + "x" * 200
    html = _html(tmp_path, f"| A |\n|---|\n| {word} |\n".replace("<", "\\<"))
    assert '<span class="md2pdf-long">' in html
    assert "a&lt;b&amp;" in html
    longest = max(len(p) for p in html.split("<span>"))
    assert longest < 120


@needs_pandoc
def test_short_words_stay_whole_when_a_neighbour_is_long(tmp_path):
    html = _html(tmp_path, f"| Status | Path |\n|---|---|\n| implemented | {LONG_PATH}{LONG_PATH} |\n")
    assert "<td>implemented</td>" in html
    assert "<th>Status</th>" in html


@needs_pandoc
def test_leading_separators_are_not_split_off(tmp_path):
    html = _html(tmp_path, f"| A | B |\n|---|---|\n| `--an-option-with-a-very-long-name-{'x' * 60}` | {LONG_PATH} |\n")
    assert "<span>--an-</span>" in html


@needs_pandoc
def test_equal_dash_widths_are_dropped_and_chosen_ones_kept(tmp_path):
    row = "| a | " + "word " * 30 + "|\n"
    assert "<col " not in _html(tmp_path, "| A | B |\n|---|---|\n" + row)
    assert "<col " in _html(tmp_path, "| A | B |\n|--|--------|\n" + row)


@needs_pandoc
def test_text_outside_tables_is_untouched(tmp_path):
    html = _html(tmp_path, f"A paragraph with `{LONG_PATH}` in it.\n")
    assert "md2pdf-long" not in html


@needs_engine
def test_wide_table_stays_inside_the_page(tmp_path):
    reader = _run(tmp_path,
                  "# Doc\n\n| Option | Default | Description |\n|---|---|---|\n"
                  f"| `--x` | `{LONG_ID}` | `{LONG_PATH}` ENDMARK |\n",
                  "--no-page-numbers")
    rights = []

    def visit(text, cm, tm, font, size):
        if text.strip():
            x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]
            rights.append(x + len(text.strip()) * size * 0.3)

    page = reader.pages[0]
    text = page.extract_text(visitor_text=visit)
    assert "ENDMARK" in text
    # 2 cm margins: nothing may reach the right margin area.
    assert max(rights) < float(page.mediabox.width) - 40, max(rights)


@needs_engine
def test_no_toc_options(tmp_path):
    doc = "# Doc\n\n## Unique heading\n\nText.\n"
    count = lambda *opts: "".join(
        p.extract_text() for p in _run(tmp_path, doc, *opts).pages).count("Unique heading")
    assert count() == 2
    assert count("--no-toc") == 1
    assert count("--toc-depth", "0") == 1
    assert count("--toc-depth", "1") == 1


def test_toc_depth_values():
    import argparse

    assert cli._toc_depth("0") == 0
    assert cli._toc_depth("6") == 6
    for bad in ("7", "-1", "two"):
        with pytest.raises(argparse.ArgumentTypeError):
            cli._toc_depth(bad)


MANY = ("| Req Id | Flexibility | Allocation | Capability | Verification | Status | Comment |\n"
        "|---|---|---|---|---|---|---|\n"
        "| FRQ_IDPS_IDSS_KMGR_PIF_0300 | 0 | PCU_DMZ_Front,PCU_DMZ_Back,PCU_BC_VM,CDC_FVM "
        "| probe-interface | tools/ruletest/tests/test_group_contribution.py | implemented "
        "| `idss_probe_abi.h:IDSS_ACTION_GROUP_CONTRIBUTE` |\n")


@needs_pandoc
def test_headers_are_kept_whole_while_body_cells_can_absorb(tmp_path):
    html = _html(tmp_path, MANY)
    head = html[html.index("<thead>"):html.index("</thead>")]
    assert "md2pdf-long" not in head
    assert "md2pdf-long" in html[html.index("<tbody>"):]
    assert ">0</td>" in html


@needs_pandoc
def test_headers_are_cut_as_a_last_resort(tmp_path):
    names = [f"VeryLongHeaderName{i}" for i in range(8)]
    md = ("| " + " | ".join(names) + " |\n|" + "---|" * 8 + "\n| "
          + " | ".join(["x"] * 8) + " |\n")
    html = _html(tmp_path, md)
    assert "md2pdf-long" in html[html.index("<thead>"):html.index("</thead>")]


@pytest.mark.integration
@needs_pandoc
def test_no_title_drops_the_title_block_only(tmp_path):
    doc = "# Unique title\n\n## Section\n\nText.\n"

    def text(*opts):
        reader = _run(tmp_path, doc, "--no-toc", *opts)
        assert reader.metadata.title == "Unique title"
        return "".join(p.extract_text() for p in reader.pages)

    # Printed twice by default: the title block, then the heading itself.
    assert text().count("Unique title") == 2
    assert text("--no-title").count("Unique title") == 1
