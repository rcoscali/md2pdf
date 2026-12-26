"""--link-base: links to files of a local repository become URLs.

A document links to other files of its repository; once the PDF is read
elsewhere, those relative links are broken. The repositories publish their
PDFs with the same tree as their sources, so a link to an existing file of a
declared repository is rewritten to the published file: the PDF of a Markdown
file, the file itself for anything else. See
docs/superpowers/specs/2026-12-26-link-base-design.md.
"""
import argparse
import html.parser
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from md2pdf import cli

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None,
                                  reason="pandoc not installed")
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")

URL = "https://docs.example.org/repo"


# --- option parsing ----------------------------------------------------------

def test_a_bare_url_means_the_repository_of_the_document():
    assert cli._link_base(URL + "/") == (None, URL)


def test_a_repository_and_its_url(tmp_path):
    assert cli._link_base(f"{tmp_path}={URL}") == (os.path.realpath(tmp_path), URL)


def test_a_relative_repository_is_made_absolute(tmp_path, monkeypatch):
    (tmp_path / "repo").mkdir()
    monkeypatch.chdir(tmp_path)
    assert cli._link_base(f"repo={URL}") == (os.path.realpath(tmp_path / "repo"), URL)


def test_an_equal_sign_in_the_url_is_not_a_repository():
    url = "https://docs.example.org/view?repo=a"
    assert cli._link_base(url) == (None, url)


@pytest.mark.parametrize("value", ["docs.example.org/repo", "", "=https://x.org"])
def test_a_url_without_scheme_is_refused(value):
    with pytest.raises(argparse.ArgumentTypeError):
        cli._link_base(value)


def test_a_missing_repository_is_refused(tmp_path):
    with pytest.raises(argparse.ArgumentTypeError, match="no such directory"):
        cli._link_base(f"{tmp_path / 'missing'}={URL}")


def test_the_option_is_repeatable(tmp_path):
    args = cli.build_parser().parse_args(
        ["--link-base", URL, "--link-base", f"{tmp_path}=https://b.org", "a.md"])
    assert args.link_base == [(None, URL), (os.path.realpath(tmp_path), "https://b.org")]


def test_without_the_option_nothing_is_rewritten():
    assert cli.build_parser().parse_args(["a.md"]).link_base == []


# --- rules of one input ------------------------------------------------------

def _git_init(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


@needs_git
def test_the_implicit_repository_is_the_git_root_of_the_input(tmp_path):
    repo = _git_init(tmp_path / "repo")
    (repo / "docs").mkdir()
    doc = repo / "docs" / "a.md"
    doc.write_text("# A\n")
    assert cli.link_rules(str(doc), [(None, URL)]) == [(os.path.realpath(repo), URL)]


@needs_git
def test_an_input_outside_git_skips_the_implicit_rule(tmp_path, capsys):
    doc = tmp_path / "a.md"
    doc.write_text("# A\n")
    other = tmp_path / "other"
    other.mkdir()
    rules = cli.link_rules(str(doc), [(None, URL), (str(other), "https://b.org")])
    assert rules == [(str(other), "https://b.org")]
    assert "not in a git repository" in capsys.readouterr().err


# --- the filter, through pandoc ----------------------------------------------

class _Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))


def _links(doc: Path, rules) -> list[dict]:
    """The <a> of *doc* converted to HTML by pandoc with the link filter."""
    lua = doc.parent / "links.lua"
    lua.write_text(cli.link_filter_lua(str(doc.parent), rules), encoding="utf-8")
    result = subprocess.run(["pandoc", str(doc), "-t", "html", f"--lua-filter={lua}"],
                            capture_output=True, text=True, cwd=doc.parent, check=True)
    parser = _Links()
    parser.feed(result.stdout)
    return parser.links


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "design").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "design" / "spec.md").write_text("# Spec\n")
    (root / "design" / "bus.png").write_bytes(b"")
    (root / "design" / "my notes.md").write_text("# Notes\n")
    (root / "docs" / "guide.md").write_text("# Guide\n")
    return root


def _one(repo, target, rules=None, title=""):
    doc = repo / "docs" / "doc.md"
    title = f' "{title}"' if title else ""
    doc.write_text(f"[x]({target}{title})\n", encoding="utf-8")
    links = _links(doc, rules or [(os.path.realpath(repo), URL)])
    assert len(links) == 1
    return links[0]


@needs_pandoc
def test_a_markdown_file_becomes_its_pdf(repo):
    link = _one(repo, "../design/spec.md")
    assert link["href"] == URL + "/design/spec.pdf"
    assert link["title"] == "spec.md"


@needs_pandoc
def test_a_file_of_the_same_directory(repo):
    assert _one(repo, "guide.md")["href"] == URL + "/docs/guide.pdf"


@needs_pandoc
def test_another_file_keeps_its_extension(repo):
    link = _one(repo, "../design/bus.png")
    assert link["href"] == URL + "/design/bus.png"
    assert link["title"] == "bus.png"


@needs_pandoc
def test_a_fragment_becomes_a_named_destination_of_the_pdf(repo):
    assert _one(repo, "../design/spec.md#bus")["href"] == \
        URL + "/design/spec.pdf#nameddest=bus"


@needs_pandoc
def test_the_fragment_of_another_file_is_kept(repo):
    assert _one(repo, "../design/bus.png#x")["href"] == URL + "/design/bus.png#x"


@needs_pandoc
def test_a_space_is_percent_encoded(repo):
    assert _one(repo, "<../design/my notes.md>")["href"] == \
        URL + "/design/my%20notes.pdf"
    assert _one(repo, "../design/my%20notes.md")["href"] == \
        URL + "/design/my%20notes.pdf"


@needs_pandoc
def test_a_directory_is_rewritten_as_it_is(repo):
    assert _one(repo, "../design")["href"] == URL + "/design"


@needs_pandoc
@pytest.mark.parametrize("target", [
    "../design/missing.md",          # no such file
    "https://example.org/a.md",      # a URL already
    "mailto:someone@example.org",
    "#section",                      # same document
    "/etc/hosts",                    # absolute path
])
def test_untouched(repo, target):
    link = _one(repo, target)
    assert link["href"] == target
    assert "title" not in link


@needs_pandoc
def test_a_file_outside_every_repository_is_untouched(repo, tmp_path):
    (tmp_path / "outside.md").write_text("# Out\n")
    assert _one(repo, "../../outside.md")["href"] == "../../outside.md"


@needs_pandoc
def test_an_existing_title_is_kept(repo):
    assert _one(repo, "../design/spec.md", title="The spec")["title"] == "The spec"


@needs_pandoc
def test_the_longest_root_wins(repo):
    inner = os.path.realpath(repo / "design")
    link = _one(repo, "../design/spec.md",
                rules=[(os.path.realpath(repo), URL), (inner, "https://inner.org")])
    assert link["href"] == "https://inner.org/spec.pdf"


@needs_pandoc
def test_a_reference_link(repo):
    doc = repo / "docs" / "doc.md"
    doc.write_text("[x][spec]\n\n[spec]: ../design/spec.md\n", encoding="utf-8")
    assert _links(doc, [(os.path.realpath(repo), URL)])[0]["href"] == \
        URL + "/design/spec.pdf"


@needs_pandoc
def test_code_is_not_touched(repo):
    doc = repo / "docs" / "doc.md"
    doc.write_text("`[x](guide.md)`\n\n```\n[x](guide.md)\n```\n", encoding="utf-8")
    assert _links(doc, [(os.path.realpath(repo), URL)]) == []


@needs_pandoc
def test_a_quote_in_a_path_does_not_break_the_filter(tmp_path):
    # Windows refuses '"' and '\\' in a file name; what it allows still has to
    # be escaped in the filter's Lua strings.
    name = "it's [été] $x" if os.name == "nt" else 'it\'s "here"\\ [été]'
    root = tmp_path / name
    root.mkdir()
    (root / "a.md").write_text("# A\n")
    doc = root / "doc.md"
    doc.write_text("[x](a.md)\n")
    assert _links(doc, [(os.path.realpath(root), URL)])[0]["href"] == URL + "/a.pdf"


# --- end to end --------------------------------------------------------------

@pytest.mark.integration
def test_the_pdf_links_to_the_published_file(repo, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    doc = repo / "docs" / "doc.md"
    doc.write_text("# Doc\n\nSee [the spec](../design/spec.md#bus).\n", encoding="utf-8")
    pdf = tmp_path / "doc.pdf"
    subprocess.run([*cli_command(), "--link-base", f"{repo}={URL}", str(doc), str(pdf)],
                   check=True, capture_output=True)
    uris = [annot.get_object()["/A"]["/URI"]
            for page in pypdf.PdfReader(pdf).pages
            for annot in page.get("/Annots", [])
            if "/A" in annot.get_object()]
    assert URL + "/design/spec.pdf#nameddest=bus" in uris


def cli_command():
    import sys
    return [sys.executable, "-m", "md2pdf"]


# --- in a git repository, only what git tracks is published ------------------

def _tracked_repo(tmp_path, *tracked):
    """The `repo` tree in a git repository where only *tracked* are added."""
    root = _git_init(tmp_path / "git")
    (root / "design").mkdir()
    (root / "docs").mkdir()
    for name in ("design/spec.md", "design/spec.pdf", "design/bus.png",
                 "design/draft.md", "docs/doc.md"):
        (root / name).write_text("x\n")
    if tracked:
        subprocess.run(["git", "-C", str(root), "add", *tracked], check=True)
    return root


def _tracked_one(root, target):
    doc = root / "docs" / "doc.md"
    doc.write_text(f"[x]({target})\n", encoding="utf-8")
    links = _links(doc, [(os.path.realpath(root), URL)])
    assert len(links) == 1
    return links[0]


@needs_git
@needs_pandoc
def test_a_tracked_pdf_is_the_target(tmp_path):
    root = _tracked_repo(tmp_path, "design/spec.md", "design/spec.pdf")
    assert _tracked_one(root, "../design/spec.md#bus")["href"] == \
        URL + "/design/spec.pdf#nameddest=bus"


@needs_git
@needs_pandoc
def test_without_a_tracked_pdf_the_markdown_file_is_the_target(tmp_path):
    root = _tracked_repo(tmp_path, "design/spec.md")
    link = _tracked_one(root, "../design/spec.md#bus")
    assert link["href"] == URL + "/design/spec.md#bus"
    assert link["title"] == "spec.md"


@needs_git
@needs_pandoc
def test_an_untracked_markdown_file_is_untouched(tmp_path):
    root = _tracked_repo(tmp_path, "design/spec.md")
    link = _tracked_one(root, "../design/draft.md")
    assert link["href"] == "../design/draft.md"
    assert "title" not in link


@needs_git
@needs_pandoc
def test_an_untracked_file_is_untouched(tmp_path):
    root = _tracked_repo(tmp_path, "design/spec.md")
    assert _tracked_one(root, "../design/bus.png")["href"] == "../design/bus.png"


@needs_git
@needs_pandoc
def test_a_tracked_file_is_rewritten(tmp_path):
    root = _tracked_repo(tmp_path, "design/bus.png")
    assert _tracked_one(root, "../design/bus.png")["href"] == URL + "/design/bus.png"


@needs_git
@needs_pandoc
def test_a_directory_holding_tracked_files_is_rewritten(tmp_path):
    root = _tracked_repo(tmp_path, "design/bus.png")
    assert _tracked_one(root, "../design")["href"] == URL + "/design"
    (root / "empty").mkdir()
    assert _tracked_one(root, "../empty")["href"] == "../empty"


@needs_git
@needs_pandoc
def test_a_repository_given_as_a_sub_directory_of_git(tmp_path):
    root = _tracked_repo(tmp_path, "design/spec.md")
    doc = root / "docs" / "doc.md"
    doc.write_text("[x](../design/spec.md)\n", encoding="utf-8")
    links = _links(doc, [(os.path.realpath(root / "design"), URL)])
    assert links[0]["href"] == URL + "/spec.md"
