import os

import pytest

from md2pdf.cli import is_dir_target, resolve_output


@pytest.mark.parametrize("target, expected", [
    ("out/", True), ("out", True), ("out.pdf", False), ("a/b.pdf", False),
])
def test_is_dir_target(tmp_path, monkeypatch, target, expected):
    monkeypatch.chdir(tmp_path)
    assert is_dir_target(target) is expected


def test_existing_directory_without_slash_is_a_directory(tmp_path):
    d = tmp_path / "out.d"
    d.mkdir()
    assert is_dir_target(str(d))


def test_no_output_writes_beside_input():
    assert resolve_output("docs/spec.md", None) == "docs/spec.pdf"


def test_missing_directory_is_created(tmp_path):
    out = resolve_output("docs/spec.md", str(tmp_path / "new") + os.sep)
    assert out == os.path.join(str(tmp_path / "new") + os.sep, "spec.pdf")
    assert (tmp_path / "new").is_dir()


def test_missing_parent_of_pdf_is_created(tmp_path):
    target = tmp_path / "x" / "y" / "out.pdf"
    assert resolve_output("spec.md", str(target)) == str(target)
    assert target.parent.is_dir()


def test_other_extension_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="must end in '.pdf'"):
        resolve_output("spec.md", str(tmp_path / "out.html"))


def test_file_given_as_directory_is_refused(tmp_path):
    f = tmp_path / "plain"
    f.write_text("")
    with pytest.raises(SystemExit, match="is not a directory"):
        resolve_output("spec.md", str(f) + os.sep)
