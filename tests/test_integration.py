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
