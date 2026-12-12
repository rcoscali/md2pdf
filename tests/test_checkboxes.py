"""Task lists (`- [ ]` / `- [x]`) reach pandoc's HTML as real checkboxes, but
md2pdf's trimmed template drops the pandoc stylesheet that draws them.
WeasyPrint's UA sheet then paints a checked box as a plain black square, with
no tick, and forces the input to `display: block`, pushing the label onto the
following line. These tests pin the CSS that draws the box again, the HTML
pandoc feeds it, and the rendered PDF.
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

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
needs_engine = pytest.mark.integration(needs_pandoc)

TASKS = "# Tâches\n\n- [ ] non cochée\n- [x] cochée\n"

# `transform: rotate(45deg)` on the tick, as WeasyPrint writes it into the
# content stream. Nothing else in these documents rotates by 45°.
TICK_MATRIX = b"0.707107 0.707107 -0.707107 0.707107"


def _html(tmp_path, markdown: str) -> str:
    """The HTML pandoc produces with md2pdf's own template, as convert() does."""
    template = tmp_path / "t.html"
    template.write_text(cli.HTML_TEMPLATE, encoding="utf-8")
    res = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "html", "--standalone",
         f"--template={template}", "--metadata", "title=T"],
        input=markdown, capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stderr
    return res.stdout


def _pdf(tmp_path, markdown: str):
    md = tmp_path / "doc.md"
    md.write_text(markdown, encoding="utf-8")
    out = tmp_path / "doc.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900, check=False)
    assert res.returncode == 0, res.stderr
    return pypdf.PdfReader(str(out))


def _ticks(pdf) -> int:
    stream = b"".join(page.get_contents().get_data() for page in pdf.pages)
    return stream.count(TICK_MATRIX)


def _text_x(pdf, needle: str, page: int = 0) -> float:
    """The x of the first run whose text contains *needle*."""
    found = []
    def visit(text, cm, tm, font, size):
        if needle in text and text.strip():
            found.append(tm[4])
    pdf.pages[page].extract_text(visitor_text=visit)
    assert found, f"{needle!r} not found in the page text"
    return round(found[0], 1)


def test_css_draws_a_tick_for_a_checked_box():
    css = cli.CSS_TEMPLATE
    assert 'ul.task-list input[type="checkbox"]' in css
    assert "appearance: none" in css
    assert '[checked]::after' in css and "rotate(45deg)" in css
    # The UA sheet's black square must be cancelled, or it hides the tick.
    assert '[checked]::before' in css and "content: none" in css


def test_css_keeps_the_box_on_the_text_line():
    css = cli.CSS_TEMPLATE
    assert "display: inline-block" in css
    # Pandoc's own gutter: the box hangs left of the label, in the marker column.
    assert "margin: 0 0.5em 0 -1.35em" in css


@needs_pandoc
def test_pandoc_marks_checked_boxes_with_the_checked_attribute(tmp_path):
    html = _html(tmp_path, TASKS)
    assert html.count('type="checkbox"') == 2
    assert html.count('type="checkbox" checked=""') == 1


@needs_engine
def test_a_checked_box_is_drawn_into_the_pdf(tmp_path):
    """The defect: both boxes came out as a solid black square."""
    assert _ticks(_pdf(tmp_path, TASKS)) == 1


@needs_engine
def test_every_checked_box_is_ticked(tmp_path):
    markdown = "# T\n\n- [ ] a\n- [x] b\n- [X] c\n- [ ] d\n- [x] e\n"
    assert _ticks(_pdf(tmp_path, markdown)) == 3


@needs_engine
def test_plain_list_next_to_a_task_list_is_untouched(tmp_path):
    pdf = _pdf(tmp_path, "# T\n\n- plain bullet\n\n- [ ] a task\n")
    assert _ticks(pdf) == 0
    assert "plain bullet" in pdf.pages[0].extract_text()


@needs_engine
def test_task_text_lines_up_with_a_plain_bullet(tmp_path):
    """The box sits in the marker gutter, so a task's text starts where the text
    of a plain bullet starts: the `display: block` of the UA sheet made it
    start further right, and on the next line."""
    pdf = _pdf(tmp_path, "# T\n\n- plain bullet\n\n- [ ] a task\n")
    assert _text_x(pdf, "a task") == _text_x(pdf, "plain bullet")
