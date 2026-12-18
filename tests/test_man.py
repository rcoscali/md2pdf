import gzip
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf.cli import __version__

ROOT = Path(__file__).resolve().parents[1]
MAN = ROOT / "docs" / "man"
needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
# build-man.sh is a bash script.
needs_bash = pytest.mark.skipif(sys.platform == "win32", reason="build-man.sh needs bash")


def _options(text: str) -> set[str]:
    # The help wraps a line after the hyphen of --toc-depth: join it back.
    text = re.sub(r"-\n\s+(?=[a-z])", "-", text)
    return set(re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", text))


def test_the_man_page_documents_every_option():
    # The page is written by hand: an option added to the parser and not to
    # the page would be missing from `man md2pdf` without anything saying so.
    help_text = subprocess.run(
        ["python3", "-m", "md2pdf", "--help"], check=True, capture_output=True, text=True,
        cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
    ).stdout
    page = (MAN / "md2pdf.1.md").read_text(encoding="utf-8").replace("\\--", "--")
    missing = sorted(_options(help_text.split("\nmd2pdf - ")[0]) - _options(page))
    assert not missing, f"md2pdf.1.md does not document {missing}"


def test_the_man_page_names_no_option_that_does_not_exist():
    help_text = subprocess.run(
        ["python3", "-m", "md2pdf", "--help"], check=True, capture_output=True, text=True,
        cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
    ).stdout
    known = _options(help_text)
    for name in ("md2pdf.1.md", "md2pdf.7.md"):
        page = (MAN / name).read_text(encoding="utf-8").replace("\\--", "--")
        unknown = sorted(_options(page) - known)
        assert not unknown, f"{name} names {unknown}, which md2pdf does not have"


@needs_pandoc
@needs_bash
def test_build_man_makes_both_pages(tmp_path):
    subprocess.run([str(ROOT / "packaging" / "build-man.sh"), str(tmp_path)],
                   check=True, capture_output=True, text=True)
    # pandoc 3.7 escapes the hyphens of a roff line (2026\-12\-16), 3.1 does not.
    for section, name in (("1", "convert Markdown to PDF"), ("7", "the Markdown that md2pdf")):
        roff = gzip.decompress((tmp_path / f"md2pdf.{section}.gz").read_bytes()).decode()
        assert re.search(rf'^\.TH "MD2PDF" "{section}" "\d{{4}}\\?-\d\d\\?-\d\d" '
                         rf'"md2pdf {re.escape(__version__)}" "md2pdf manual"', roff, re.MULTILINE)
        assert name in roff


@needs_pandoc
@needs_bash
def test_a_dollar_in_a_page_is_not_read_as_math(tmp_path):
    # `$...$` in the Markdown is TeX to pandoc, and the man writer then breaks
    # the line: the formula markers of the math section are escaped.
    subprocess.run([str(ROOT / "packaging" / "build-man.sh"), str(tmp_path)],
                   check=True, capture_output=True, text=True)
    roff = gzip.decompress((tmp_path / "md2pdf.1.gz").read_bytes()).decode()
    assert ".RS" not in roff.split("Renderer of the")[1].split(".SS Cache")[0]
