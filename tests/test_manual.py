"""The manual is built with what it documents.

`docs/manual/build-manual.py` renders the pages of the manual with md2pdf.
It asks for the two things the manual's own *Bookmarks and history* page
describes: an outline that is checked against the headings, and a last
chapter listing the amendments of the manual, read from git.

These tests hold the command, not the PDF: the `docs` workflow builds the
real thing, with the whole history of the repository at hand.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf import cli

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs" / "manual" / "build-manual.py"


@pytest.fixture(scope="module")
def manual():
    spec = importlib.util.spec_from_file_location("build_manual", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _command(manual, tmp_path, **options):
    return manual.pdf_command(tmp_path / "manual.md", tmp_path / "manual.pdf", **options)


def _options(manual, command):
    """The options of a command, without the renderer in front of them."""
    return command[len(manual.renderer()):]


def _value(command, option):
    return command[command.index(option) + 1]


# --- the outline -----------------------------------------------------------

def test_the_outline_of_the_manual_is_checked(manual, tmp_path):
    """manual.css restyles the headings: a rule that dropped a bookmark would
    otherwise go unnoticed until a reader opened the panel."""
    assert "--check-bookmarks" in _command(manual, tmp_path)


# --- the history -----------------------------------------------------------

def test_the_manual_carries_its_history(manual, tmp_path):
    command = _command(manual, tmp_path)
    assert "--history" in command
    assert _value(command, "--history-tags") == "v*"
    assert _value(command, "--history-id") == manual.HISTORY_ID
    assert _value(command, "--history-title") == manual.HISTORY_TITLE


def test_the_history_is_that_of_the_pages_not_of_the_temporary_file(manual, tmp_path):
    """The input is a concatenation written for the build: it has no history."""
    command = _command(manual, tmp_path)
    assert _value(command, "--history-path") == "docs/manual"
    assert (ROOT / "docs" / "manual" / "Home.md").exists()


def test_the_history_can_be_left_out(manual, tmp_path):
    """A shallow clone cannot give it, and must still be able to build."""
    command = _command(manual, tmp_path, history=False)
    assert not [arg for arg in command if arg.startswith("--history")]
    assert "--check-bookmarks" in command


def test_md2pdf_knows_every_option_of_the_build(manual, tmp_path):
    """The command is parsed by the CLI of this tree, as the build runs it."""
    for history in (True, False):
        options = _options(manual, _command(manual, tmp_path, history=history))
        args = cli.build_parser().parse_args(options)
        assert args.check_bookmarks is True
        assert args.history is history
        assert args.number_sections is True


# --- a shallow clone -------------------------------------------------------

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _git(cwd, *args):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
               GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.org",
               GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.org")
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)


@pytest.fixture
def clones(tmp_path):
    """A repository of two commits, and a clone of its last commit alone."""
    full = tmp_path / "full"
    full.mkdir()
    _git(full, "init", "-q", "-b", "main")
    for number in (1, 2):
        (full / "page.md").write_text(f"# Page\n\n{number}\n", encoding="utf-8")
        _git(full, "add", "-A")
        _git(full, "commit", "-q", "-m", f"Change {number}")
    shallow = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "1", full.as_uri(), str(shallow))
    return full, shallow


@needs_git
def test_a_shallow_clone_is_told_apart(manual, clones, monkeypatch):
    full, shallow = clones
    monkeypatch.setattr(manual, "ROOT", full)
    assert manual.shallow_clone() is False
    monkeypatch.setattr(manual, "ROOT", shallow)
    assert manual.shallow_clone() is True


def test_a_tree_that_is_not_a_repository_is_not_shallow(manual, tmp_path, monkeypatch):
    """A source archive has no history at all: md2pdf then warns and renders
    the manual without the chapter, which is not this script's refusal."""
    monkeypatch.setattr(manual, "ROOT", tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert manual.shallow_clone() is False


@needs_git
def test_a_shallow_clone_is_refused_before_anything_is_rendered(
        manual, clones, monkeypatch, capsys):
    """md2pdf would refuse it after the pages are rendered, with a message
    that cannot name this script's way out."""
    _, shallow = clones
    monkeypatch.setattr(manual, "ROOT", shallow)
    monkeypatch.setattr(manual, "document", lambda: "# Manual\n")
    monkeypatch.setattr(sys, "argv", ["build-manual.py"])
    ran = []
    monkeypatch.setattr(manual.subprocess, "run",
                        lambda *args, **kwargs: ran.append(args) or
                        subprocess.CompletedProcess(args, 0, "true\n", ""))
    with pytest.raises(SystemExit) as stopped:
        manual.main()
    message = str(stopped.value)
    assert "shallow" in message and "--no-history" in message and "--unshallow" in message
    assert all(call[0][0] == "git" for call in ran)      # nothing was converted


# --- a release is not an amendment -----------------------------------------

def _quoted_version(manual) -> str:
    """The release the pages tell the reader to install."""
    text = (manual.HERE / "Installation.md").read_text(encoding="utf-8")
    found = re.search(r"md2pdf@v(\d+\.\d+\.\d+)", text)
    assert found, "Installation.md no longer pins a release: revisit VERSION_STAMP"
    return found.group(1)


def test_every_line_a_release_moves_is_a_stamp(manual):
    """A release rewrites the version in the install commands and the package
    names. If one of those lines escaped the pattern, every release would be
    listed as an amendment of the manual."""
    stamp = re.compile(manual.VERSION_STAMP)
    version = _quoted_version(manual)
    moved = [
        (page, line)
        for page in manual.ORDER
        for line in (manual.HERE / f"{page}.md").read_text(encoding="utf-8").splitlines()
        if version in line
    ]
    assert moved
    assert [(page, line) for page, line in moved if not stamp.search(line)] == []


def test_the_build_ignores_those_lines(manual, tmp_path):
    command = _command(manual, tmp_path)
    assert _value(command, "--history-ignore-line") == manual.VERSION_STAMP


@pytest.mark.parametrize("line", [
    "`--syntax-definition` needs md2pdf 1.7.2 or later.",
    "WeasyPrint is pinned to 67.0 in a venv of its own.",
    "| `--bookmarks-depth N` | `6` | Deepest heading level that gets a bookmark |",
    "The history is read from git, at the time of the conversion.",
])
def test_prose_is_not_a_stamp(manual, line):
    """A sentence that names a version is the manual speaking, not a stamp."""
    assert not re.search(manual.VERSION_STAMP, line)


# --- the renderer ----------------------------------------------------------

def test_without_a_venv_the_manual_is_rendered_by_this_tree(manual, tmp_path, monkeypatch):
    """Never by the md2pdf found on PATH: an older release does not know the
    options the build passes, and would not be the version the cover names."""
    monkeypatch.setattr(manual, "ROOT", tmp_path)
    assert manual.renderer() == [sys.executable, "-m", "md2pdf"]
    first = manual.renderer_env()["PYTHONPATH"].split(os.pathsep)[0]
    assert first == str(tmp_path / "src")


def test_the_venv_of_the_tree_is_preferred(manual, tmp_path, monkeypatch):
    pinned = tmp_path / ".venv" / "bin" / "md2pdf"
    pinned.parent.mkdir(parents=True)
    pinned.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(manual, "ROOT", tmp_path)
    assert manual.renderer() == [str(pinned)]
