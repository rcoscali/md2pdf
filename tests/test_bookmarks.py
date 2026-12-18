"""The PDF outline (the reader's bookmark panel) mirrors the headings.

A bookmark panel is how a long PDF is navigated, so it has to say what the
document says: one entry per heading, at the heading's level, with the
heading's text, and nothing twice. `--check-bookmarks` makes that a property
md2pdf verifies on the file it has just written, and `cli.pdf_outline` is the
dependency-free reader it uses; these tests hold that reader to pypdf.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf import cli

pypdf = pytest.importorskip("pypdf")

SRC = Path(__file__).resolve().parents[1] / "src"

pytestmark = [
    pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed"),
    pytest.mark.integration,
]

DOC = """# Report

## First section

Text.

### A detail

Text.

#### A deeper detail

Text.

## Second section

Text.
"""


def _run(tmp_path, markdown: str, *options, name: str = "doc"):
    md = tmp_path / f"{name}.md"
    md.write_text(markdown, encoding="utf-8")
    out = tmp_path / f"{name}.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900, check=False)
    return res, out


def _outline(tmp_path, markdown: str, *options, name: str = "doc"):
    res, out = _run(tmp_path, markdown, *options, name=name)
    assert res.returncode == 0, res.stderr
    return cli.pdf_outline(str(out))


def _pypdf_outline(path) -> list[tuple[int, str]]:
    reader = pypdf.PdfReader(str(path))
    flat: list[tuple[int, str]] = []

    def walk(items, level):
        for item in items:
            if isinstance(item, list):
                walk(item, level + 1)
            else:
                flat.append((level, item.title))

    walk(reader.outline, 1)
    return flat


# --- the reader ------------------------------------------------------------

def test_the_reader_agrees_with_pypdf(tmp_path):
    """Accents, parentheses, a backslash and a long title: the cases where a
    PDF string is escaped or written in UTF-16."""
    doc = ("# Rapport d'été (v2) \\\\ fin\n\n## Détection — cœur\n\nTexte.\n\n"
           "### " + "Long title " * 12 + "\n\nTexte.\n\n## Plain\n\nText.\n")
    res, out = _run(tmp_path, doc)
    assert res.returncode == 0, res.stderr
    assert cli.pdf_outline(str(out)) == _pypdf_outline(out)


def test_the_reader_returns_nothing_for_a_pdf_without_outline(tmp_path):
    res, out = _run(tmp_path, "Just a paragraph, no heading.\n", "--no-toc", "--no-title")
    assert res.returncode == 0, res.stderr
    assert cli.pdf_outline(str(out)) == []


# --- what the outline holds ------------------------------------------------

def test_one_bookmark_per_heading_at_its_level(tmp_path):
    assert _outline(tmp_path, DOC, "--no-toc") == [
        (1, "Report"),
        (2, "First section"),
        (3, "A detail"),
        (4, "A deeper detail"),
        (2, "Second section"),
    ]


def test_the_title_is_bookmarked_once(tmp_path):
    """The title block and the document's own first heading print the same
    text; the outline used to carry both."""
    titles = [title for _level, title in _outline(tmp_path, DOC, "--no-toc")]
    assert titles.count("Report") == 1


def test_a_frontmatter_title_without_a_heading_keeps_its_bookmark(tmp_path):
    doc = "---\ntitle: Declared title\n---\n\n## Only section\n\nText.\n"
    assert _outline(tmp_path, doc, "--no-toc") == [
        (1, "Declared title"),
        (2, "Only section"),
    ]


def test_the_table_of_contents_has_a_bookmark(tmp_path):
    outline = _outline(tmp_path, DOC)
    assert outline[0] == (1, "Table of contents")
    assert outline[1] == (1, "Report")


def test_no_table_of_contents_no_bookmark_for_it(tmp_path):
    titles = [title for _level, title in _outline(tmp_path, DOC, "--no-toc")]
    assert "Table of contents" not in titles


def test_a_bookmark_carries_the_plain_text_of_its_heading(tmp_path):
    doc = "# Doc\n\n## The `code` and *emphasis* of a [link](https://example.org)\n\nText.\n"
    assert _outline(tmp_path, doc, "--no-toc")[1] == (
        2, "The code and emphasis of a link")


def test_numbered_sections_are_numbered_in_the_outline_too(tmp_path):
    outline = _outline(tmp_path, DOC, "--no-toc", "--number-sections")
    assert (2, "1.1 First section") in outline
    assert (3, "1.1.1 A detail") in outline


# --- --bookmarks-depth -----------------------------------------------------

def test_the_outline_is_deeper_than_the_table_of_contents_by_default(tmp_path):
    """--toc-depth is 3 by default; a bookmark panel collapses, a printed
    table does not, so the outline keeps every level."""
    assert (4, "A deeper detail") in _outline(tmp_path, DOC)


def test_bookmarks_depth_limits_the_outline(tmp_path):
    assert _outline(tmp_path, DOC, "--no-toc", "--bookmarks-depth", "2") == [
        (1, "Report"),
        (2, "First section"),
        (2, "Second section"),
    ]


def test_bookmarks_depth_zero_writes_no_outline(tmp_path):
    assert _outline(tmp_path, DOC, "--bookmarks-depth", "0") == []


# --- --check-bookmarks -----------------------------------------------------

def test_check_bookmarks_accepts_what_md2pdf_writes(tmp_path):
    res, _out = _run(tmp_path, DOC, "--check-bookmarks")
    assert res.returncode == 0, res.stderr


def test_check_bookmarks_accepts_numbered_and_limited_outlines(tmp_path):
    res, _out = _run(tmp_path, DOC, "--check-bookmarks", "--number-sections",
                     "--bookmarks-depth", "3", "--toc-depth", "2")
    assert res.returncode == 0, res.stderr


def test_check_bookmarks_fails_when_a_stylesheet_drops_a_level(tmp_path):
    """A project stylesheet can remove bookmarks; the check is what notices."""
    css = tmp_path / "drop.css"
    css.write_text("h2 { bookmark-level: none; }\n", encoding="utf-8")
    res, _out = _run(tmp_path, DOC, "--check-bookmarks", "--css", str(css))
    assert res.returncode != 0
    assert "bookmark" in res.stderr.lower()
    assert "First section" in res.stderr


def test_check_bookmarks_fails_when_a_stylesheet_renames_one(tmp_path):
    css = tmp_path / "rename.css"
    css.write_text('h3 { bookmark-label: "something else"; }\n', encoding="utf-8")
    res, _out = _run(tmp_path, DOC, "--check-bookmarks", "--css", str(css))
    assert res.returncode != 0
    assert "A detail" in res.stderr


def test_the_check_reads_pandoc_in_utf_8_whatever_the_locale(tmp_path):
    """pandoc writes UTF-8. Read in the locale's encoding, cp1252 on Windows,
    an em dash in a heading became "â€”" and the check failed; in an ASCII
    locale, which this test sets, the conversion stopped on a decoding error.
    On Windows the locale is cp1252 whatever the environment says."""
    md = tmp_path / "dash.md"
    md.write_text("# Guide\n\n## 1.0.0 — 2026-01-14\n\ntext “quoted”\n", encoding="utf-8")
    out = tmp_path / "dash.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC), LC_ALL="C",
               PYTHONCOERCECLOCALE="0", PYTHONUTF8="0")
    res = subprocess.run([sys.executable, "-m", "md2pdf", "--check-bookmarks", str(md), str(out)],
                         capture_output=True, env=env, timeout=900, check=False)
    assert res.returncode == 0, res.stderr.decode("utf-8", "replace")
    assert (2, "1.0.0 — 2026-01-14") in cli.pdf_outline(str(out))
