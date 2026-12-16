"""Options that give a document the look of a printed report.

`--css`, `--number-sections`, `--toc-leaders` and `--toc-page` exist because a
deliverable (a specification, a design note) is expected to carry a project's
own page setup, numbered headings and a table of contents with leaders and page
numbers. Each one is opt-in: none of them changes what md2pdf already produces.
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

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None,
                                 reason="pandoc not installed")
needs_engine = pytest.mark.integration

DOC = """# Report

## First section

Text of the first section.

## Second section

Text of the second section.
"""


def _run(tmp_path, markdown: str, *options, name: str = "doc"):
    md = tmp_path / f"{name}.md"
    md.write_text(markdown, encoding="utf-8")
    out = tmp_path / f"{name}.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900, check=False)
    return res, out


def _pdf(tmp_path, markdown: str, *options, name: str = "doc"):
    res, out = _run(tmp_path, markdown, *options, name=name)
    assert res.returncode == 0, res.stderr
    return pypdf.PdfReader(str(out))


def _text(reader) -> str:
    return "".join(page.extract_text() for page in reader.pages)


# --- --css ---------------------------------------------------------------

@needs_pandoc
@needs_engine
def test_css_overrides_the_built_in_page_setup(tmp_path):
    css = tmp_path / "report.css"
    css.write_text("@page { size: A4 landscape; }\n", encoding="utf-8")
    plain = _pdf(tmp_path, DOC, name="plain").pages[0].mediabox
    styled = _pdf(tmp_path, DOC, "--css", str(css), name="styled").pages[0].mediabox

    # A4 portrait is 210 x 297 mm; the built-in stylesheet sets no size, so
    # WeasyPrint defaults to it.
    assert round(float(plain.width)) == 595 and round(float(plain.height)) == 842
    assert round(float(styled.width)) == 842 and round(float(styled.height)) == 595


@needs_pandoc
@needs_engine
def test_css_is_repeatable_and_the_last_word_wins(tmp_path):
    # Two sheets set the same property; the one named last must win, which is
    # what lets a project add its rules on top of a shared stylesheet.
    red = tmp_path / "red.css"
    red.write_text("@page { size: A4 portrait; }\n", encoding="utf-8")
    wide = tmp_path / "wide.css"
    wide.write_text("@page { size: A4 landscape; }\n", encoding="utf-8")

    both = _pdf(tmp_path, DOC, "--css", str(red), "--css", str(wide)).pages[0].mediabox
    assert round(float(both.width)) == 842  # the second sheet's landscape

    single = _pdf(tmp_path, DOC, "--css", str(red), name="single").pages[0].mediabox
    assert round(float(single.width)) == 595  # the first sheet alone


@needs_pandoc
@needs_engine
def test_missing_stylesheet_warns_and_is_ignored(tmp_path):
    res, _ = _run(tmp_path, DOC, "--css", str(tmp_path / "nope.css"))
    assert res.returncode == 0, res.stderr
    assert "Warning: stylesheet not found" in res.stderr
    assert "nope.css" in res.stderr


@needs_pandoc
@needs_engine
def test_css_path_is_resolved_from_the_caller(tmp_path):
    # pandoc runs in the document's directory: a relative --css must still be
    # found, or every project that passes one would be silently unstyled.
    css = tmp_path / "local.css"
    css.write_text("@page { size: A6; }\n", encoding="utf-8")
    md = tmp_path / "doc.md"
    md.write_text(DOC, encoding="utf-8")
    out = tmp_path / "doc.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run(
        [sys.executable, "-m", "md2pdf", "--css", "local.css", "doc.md", "doc.pdf"],
        capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=900,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    mediabox = pypdf.PdfReader(str(out)).pages[0].mediabox
    assert round(float(mediabox.width)) == 298  # A6 is 105 x 148 mm


# --- --number-sections ---------------------------------------------------

@needs_pandoc
@needs_engine
def test_number_sections_numbers_headings(tmp_path):
    reader = _pdf(tmp_path, DOC, "--no-toc", "--number-sections")
    text = _text(reader)
    assert "1 Report" in text
    assert "1.1 First section" in text
    assert "1.2 Second section" in text


@needs_pandoc
@needs_engine
def test_number_sections_is_off_by_default(tmp_path):
    text = _text(_pdf(tmp_path, DOC, "--no-toc"))
    assert "Report" in text
    assert "1.1 First section" not in text


# --- --toc-leaders -------------------------------------------------------

@needs_pandoc
@needs_engine
def test_toc_leaders_put_a_page_number_on_each_entry(tmp_path):
    plain = _pdf(tmp_path, DOC, "--no-title", name="plain").pages[0].extract_text()
    leadered = _pdf(tmp_path, DOC, "--no-title", "--toc-leaders",
                    name="leadered").pages[0].extract_text()

    # The leader() is drawn, not written: it never reaches the text layer, so
    # the dots in `leadered` are the ones pandoc writes. The page number the
    # target-counter adds is what the option is for.
    assert "First section" in leadered
    assert " 1" not in plain.splitlines()[0]
    assert leadered.count(" 1") >= 3


@needs_pandoc
@needs_engine
def test_toc_leaders_are_off_by_default(tmp_path):
    # Without the option the entry carries no page number after its title.
    first = _pdf(tmp_path, DOC, "--no-title").pages[0].extract_text().splitlines()
    entry = next(line for line in first if line.startswith("First section"))
    assert entry.rstrip() == "First section"


# --- --toc-page ----------------------------------------------------------

@needs_pandoc
@needs_engine
def test_toc_page_starts_the_body_on_a_fresh_page(tmp_path):
    # --no-title puts the table of contents at the top of page 1, which is the
    # position the option is about: it must own that page, not share it.
    reader = _pdf(tmp_path, DOC, "--toc-page", "--no-title")
    first = reader.pages[0].extract_text()
    assert "First section" in first and "Text of the first section" not in first
    assert "Text of the first section" in reader.pages[1].extract_text()


@needs_pandoc
@needs_engine
def test_toc_page_does_not_emit_a_blank_page_ahead_of_the_toc(tmp_path):
    # --no-title leaves the table of contents first in the document; a
    # break-before there would print an empty page 1.
    reader = _pdf(tmp_path, DOC, "--toc-page", "--no-title")
    assert "First section" in reader.pages[0].extract_text()


def test_the_options_are_declared_off_by_default():
    parser = cli.build_parser()
    args = parser.parse_args(["doc.md"])
    assert args.css_files == []
    assert args.number_sections is False
    assert args.toc_leaders is False
    assert args.toc_page is False
