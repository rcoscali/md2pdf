import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pypdf = pytest.importorskip("pypdf")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed"),
]

SRC = Path(__file__).resolve().parents[1] / "src"


def _doc() -> str:
    parts = ["# Sample document\n", "See [the last section](#last-section).\n"]
    for i in range(1, 9):
        parts.append(f"## Section {i}\n\n" + ("Lorem ipsum dolor sit amet. " * 60) + "\n")
    parts.append("| a | b |\n|---|---|\n| 1 | 2 |\n")
    parts.append("```dot\ndigraph G { A -> B; }\n```\n")
    parts.append("---\n\n## Last section\n\nEnd.\n")
    return "\n".join(parts)


def test_real_conversion(tmp_path):
    md = tmp_path / "sample.md"
    md.write_text(_doc(), encoding="utf-8")
    out = tmp_path / "out" / "sample.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    reader = pypdf.PdfReader(str(out))
    assert reader.metadata.title == "Sample document"
    assert len(reader.pages) >= 3
    assert "last-section" in reader.named_destinations
    assert "page 2 /" in reader.pages[1].extract_text()
    assert "Section 8" in "".join(p.extract_text() for p in reader.pages)


def test_code_block_lines_are_aligned(tmp_path):
    # Regression: the inline padding of <code> inside <pre> shifted only the
    # first line of every code block to the right.
    md = tmp_path / "code.md"
    md.write_text("# Code\n\n```bash\nalpha one\nbravo two\ncharlie three\n```\n",
                  encoding="utf-8")
    out = tmp_path / "code.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", "--no-page-numbers",
                          str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr

    starts = {}

    def visit(text, cm, tm, font, size):
        word = (text.split() or [""])[0]
        if word in ("alpha", "bravo", "charlie") and word not in starts:
            starts[word] = cm[0] * tm[4] + cm[2] * tm[5] + cm[4]

    for page in pypdf.PdfReader(str(out)).pages:
        page.extract_text(visitor_text=visit)
    assert set(starts) == {"alpha", "bravo", "charlie"}, starts
    assert max(starts.values()) - min(starts.values()) < 0.5, starts


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not installed")
def test_mermaid_block_becomes_an_image(tmp_path):
    from md2pdf.cli import mermaid_browser
    if mermaid_browser() is None:
        pytest.skip("no system Chrome/Chromium")
    md = tmp_path / "flow.md"
    md.write_text("# Flow\n\n```mermaid\ngraph TD\n  Start --> Done\n```\n", encoding="utf-8")
    out = tmp_path / "flow.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    assert "left as code" not in res.stderr, res.stderr
    reader = pypdf.PdfReader(str(out))
    assert sum(len(p.images) for p in reader.pages) == 1
    assert "graph TD" not in "".join(p.extract_text() for p in reader.pages)


@pytest.mark.skipif(shutil.which("java") is None, reason="java not installed")
def test_plantuml_block_becomes_a_vector_image(tmp_path):
    from md2pdf import cli
    try:
        cli.pinned_plantuml()
    except cli.PlantumlError as exc:
        pytest.skip(f"PlantUML jar not available: {exc}")
    md = tmp_path / "seq.md"
    md.write_text("# Seq\n\n```plantuml\nAlice -> Bob: Bonjour\n```\n\n"
                  "```puml\nthis is not PlantUML !!\n```\n", encoding="utf-8")
    out = tmp_path / "seq.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    assert "PlantUML diagram 2 left as code" in res.stderr, res.stderr
    assert "PlantUML diagram 1" not in res.stderr, res.stderr
    reader = pypdf.PdfReader(str(out))
    text = "".join(p.extract_text() for p in reader.pages)
    # Vector: the labels are text of the PDF, and there is no bitmap.
    assert "Bonjour" in text and "Alice" in text
    assert "Alice -> Bob" not in text
    assert "this is not PlantUML" in text
    assert sum(len(p.images) for p in reader.pages) == 0


@pytest.mark.skipif(shutil.which("java") is None, reason="java not installed")
def test_plantuml_through_a_local_server(tmp_path):
    import socket
    import time

    from md2pdf import cli
    try:
        jar = cli.pinned_plantuml()
    except cli.PlantumlError as exc:
        pytest.skip(f"PlantUML jar not available: {exc}")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = subprocess.Popen(
        ["java", "-Djava.awt.headless=true", "-jar", jar, f"-picoweb:{port}:127.0.0.1"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the local PlantUML server did not start")
        md = tmp_path / "seq.md"
        md.write_text("# Seq\n\n```plantuml theme=cerulean\nAlice -> Bob: Bonjour\n```\n\n"
                      "```puml\nthis is not PlantUML !!\n```\n", encoding="utf-8")
        out = tmp_path / "seq.pdf"
        # No java on the PATH of md2pdf: the server does all the rendering.
        env = dict(os.environ, PYTHONPATH=str(SRC), PATH=os.path.dirname(shutil.which("pandoc")),
                   no_proxy="127.0.0.1")
        res = subprocess.run(
            [sys.executable, "-m", "md2pdf", "--plantuml-server",
             f"http://127.0.0.1:{port}/plantuml", str(md), str(out)],
            capture_output=True, text=True, env=env, timeout=900)
    finally:
        server.kill()
        server.wait()
    assert res.returncode == 0, res.stderr
    assert "PlantUML diagram 2 left as code: line 1: Syntax Error" in res.stderr, res.stderr
    assert "diagram 1" not in res.stderr, res.stderr
    text = "".join(p.extract_text() for p in pypdf.PdfReader(str(out)).pages)
    assert "Bonjour" in text and "Alice -> Bob" not in text


PYGMENTS_PREPROCESSOR_FILL = b"0.737255 0.478431 0 rg"  # #bc7a00


def _convert_untagged_c(tmp_path, *options):
    md = tmp_path / "hl.md"
    md.write_text("# Code\n\n```\n#include <stdio.h>\n\nint main(void)\n{\n"
                  "    return 0;\n}\n```\n", encoding="utf-8")
    out = tmp_path / "hl.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    streams = b"".join(p.get_contents().get_data() for p in pypdf.PdfReader(str(out)).pages)
    return res, streams


def test_untagged_code_block_is_highlighted(tmp_path):
    _, streams = _convert_untagged_c(tmp_path)
    assert PYGMENTS_PREPROCESSOR_FILL in streams


def test_no_highlight_leaves_code_uncoloured(tmp_path):
    _, streams = _convert_untagged_c(tmp_path, "--no-highlight")
    assert PYGMENTS_PREPROCESSOR_FILL not in streams


def test_dark_style_converts_without_weasyprint_warnings(tmp_path):
    res, _ = _convert_untagged_c(tmp_path, "--highlight-style", "breezedark")
    assert "WARNING" not in res.stderr.upper(), res.stderr


# A language pandoc does not know: one keyword, coloured as a preprocessor
# directive so that the fill of PYGMENTS_PREPROCESSOR_FILL proves it was read.
TOY_SYNTAX = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE language>
<language name="Toy" section="Other" extensions="*.toy" version="1" kateversion="5.0">
  <highlighting>
    <list name="words"><item>frobnicate</item></list>
    <contexts>
      <context name="Normal" attribute="Normal" lineEndContext="#stay">
        <keyword attribute="Word" context="#stay" String="words"/>
      </context>
    </contexts>
    <itemDatas>
      <itemData name="Normal" defStyleNum="dsNormal"/>
      <itemData name="Word" defStyleNum="dsPreprocessor"/>
    </itemDatas>
  </highlighting>
</language>
"""


def _convert_toy(tmp_path, *options):
    (tmp_path / "docs").mkdir(parents=True)
    md = tmp_path / "docs" / "toy.md"
    md.write_text("# Toy\n\n```toy\nfrobnicate the widget\n```\n", encoding="utf-8")
    (tmp_path / "toy.xml").write_text(TOY_SYNTAX, encoding="utf-8")
    out = tmp_path / "toy.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    # A relative path, from a directory that is not the document's.
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900,
                         cwd=str(tmp_path))
    assert res.returncode == 0, res.stderr
    return b"".join(p.get_contents().get_data() for p in pypdf.PdfReader(str(out)).pages)


def test_syntax_definition_colours_an_unknown_language(tmp_path):
    assert PYGMENTS_PREPROCESSOR_FILL in _convert_toy(
        tmp_path, "--syntax-definition", "toy.xml")


def test_unknown_language_stays_plain_without_its_definition(tmp_path):
    assert PYGMENTS_PREPROCESSOR_FILL not in _convert_toy(tmp_path)


def test_syntax_dir_colours_an_unknown_language(tmp_path, monkeypatch):
    directory = tmp_path / "syntax"
    directory.mkdir()
    (directory / "toy.xml").write_text(TOY_SYNTAX, encoding="utf-8")
    monkeypatch.setenv("MD2PDF_SYNTAX_DIR", str(directory))
    assert PYGMENTS_PREPROCESSOR_FILL in _convert_toy(tmp_path)
    assert PYGMENTS_PREPROCESSOR_FILL not in _convert_toy(
        tmp_path / "off", "--no-syntax-dir")


MATH_DOC = ("# Math\n\nInline $\\frac{a}{b}$ text.\n\n"
            "$$\\sum_{n=1}^{\\infty} \\frac{1}{n^2}$$\n\n"
            "$$E = mc^2 \\tag{1}$$\n")


def _convert_math(tmp_path, *options):
    md = tmp_path / "math.md"
    md.write_text(MATH_DOC, encoding="utf-8")
    out = tmp_path / "math.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", *options, str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    text = "".join(p.extract_text() for p in pypdf.PdfReader(str(out)).pages)
    return res, text


@pytest.mark.skipif(shutil.which("npm") is None, reason="npm not installed")
def test_mathjax_renders_formulas(tmp_path):
    res, text = _convert_math(tmp_path)
    assert "WARNING" not in res.stderr.upper(), res.stderr
    assert "Inline" in text
    assert "\\frac" not in text and "\\sum" not in text and "\\tag" not in text


@pytest.mark.skipif(not (shutil.which("latex") and shutil.which("dvisvgm")),
                    reason="latex/dvisvgm not installed")
def test_latex_renders_formulas(tmp_path):
    res, text = _convert_math(tmp_path, "--math", "latex")
    assert "WARNING" not in res.stderr.upper(), res.stderr
    assert "\\frac" not in text and "\\sum" not in text and "\\tag" not in text


def test_math_none_keeps_the_tex_source(tmp_path):
    res, text = _convert_math(tmp_path, "--math", "none")
    assert "\\frac{a}{b}" in text


def test_block_options_in_a_real_conversion(tmp_path):
    # A landscape block gets a turned page of its own and the document goes
    # back to portrait after it; a wide tree forced to text keeps every line.
    wide = "root/\n├── " + "x" * 100 + "   the-end-of-the-widest-line\n└── last"
    md = tmp_path / "blocks.md"
    md.write_text(
        "# Blocks\n\nBefore.\n\n"
        "<!-- md2pdf: page=landscape -->\n\n```dot\ndigraph G { A -> B; }\n```\n\n"
        "After the diagram.\n\n"
        f"```text tree=text\n{wide}\n```\n",
        encoding="utf-8")
    out = tmp_path / "blocks.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", "--verbose", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    assert "given to the block" in res.stderr and "set as text at" in res.stderr
    reader = pypdf.PdfReader(str(out))
    turned = [float(p.mediabox.width) > float(p.mediabox.height) for p in reader.pages]
    assert turned == [False, True, False]
    last = reader.pages[2].extract_text()
    assert "After the diagram." in last and "the-end-of-the-widest-line" in last


def test_no_line_of_a_drawing_is_folded_or_cut(tmp_path):
    # Every line carries a mark at each end: found on one extracted line, the
    # line was neither folded (marks on two lines) nor cut (end mark missing).
    def rows(tag: str, count: int, columns: int) -> list:
        return [f"S{tag}{i}|" + "-" * (columns - 10) + f"|E{tag}{i}" for i in range(count)]

    plain, wide = rows("p", 3, 85), rows("w", 4, 150)
    tree = ["root/", "├── " + "x" * 120 + "   Et0", "└── last   Et1"]
    box = ["+" + "-" * 158 + "+", "| Sb0" + " " * 150 + "Eb0|", "+" + "-" * 158 + "+",
           "| Sb1" + " " * 150 + "Eb1|", "+" + "-" * 158 + "+"]
    md = tmp_path / "wide.md"
    md.write_text("# Wide\n\n" + "\n\n".join(
        "```text\n" + "\n".join(block) + "\n```" for block in (plain, wide, tree, box)) + "\n",
        encoding="utf-8")
    out = tmp_path / "wide.pdf"
    env = dict(os.environ, PYTHONPATH=str(SRC))
    res = subprocess.run([sys.executable, "-m", "md2pdf", "--no-dot", str(md), str(out)],
                         capture_output=True, text=True, env=env, timeout=900)
    assert res.returncode == 0, res.stderr
    text = "\n".join(p.extract_text() for p in pypdf.PdfReader(str(out)).pages).split("\n")
    for tag, count in (("p", 3), ("w", 4), ("b", 2)):
        for i in range(count):
            hits = [line for line in text if f"S{tag}{i}" in line]
            assert len(hits) == 1 and f"E{tag}{i}" in hits[0], (tag, i, hits)
    assert sum("Et0" in line and "├──" in line for line in text) == 1
    assert sum("Et1" in line for line in text) == 1
