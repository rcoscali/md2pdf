"""The history of a document, read from git.

A revision table typed by hand says what its author remembered. `--history`
says what was committed: the merge requests (or commits) that changed the
sources of the document, grouped by released version, each with the text its
author gave it, its date, its authors and the sections it touched.

The fixture builds a small repository the way a forge does: feature branches
merged with a merge commit whose message carries the request's title and
number, tags on the main line, a rename, and a commit that only moves a
version stamp.
"""
import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from md2pdf import cli

SRC = Path(__file__).resolve().parents[1] / "src"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")

needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None,
                                  reason="pandoc not installed")


class Repo:
    """A git repository with a clock: every commit is one day after the last."""

    def __init__(self, root: Path):
        self.root = root
        self.day = 0
        root.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Ada Author")
        self.git("config", "user.email", "ada@example.org")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "tag.gpgsign", "false")

    def git(self, *args, author: str | None = None) -> str:
        self.day += 1
        stamp = f"2026-01-{min(self.day, 28):02d}T12:00:00+00:00"
        env = dict(os.environ, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp,
                   GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        if author:
            env["GIT_AUTHOR_NAME"] = author
            env["GIT_AUTHOR_EMAIL"] = author.lower().replace(" ", ".") + "@example.org"
        res = subprocess.run(["git", *args], cwd=self.root, env=env,
                             capture_output=True, text=True, check=True)
        return res.stdout.strip()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str, author: str | None = None) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, author=author)
        return self.git("rev-parse", "HEAD")

    def merge_request(self, branch: str, number: int, title: str, changes) -> str:
        """Run `changes` on a branch, then merge it as GitLab does."""
        self.git("switch", "-q", "-c", branch)
        changes()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", branch, "-m",
                 f"Merge branch '{branch}' into 'main'\n\n{title}\n\n"
                 f"See merge request group/project!{number}")
        return self.git("rev-parse", "HEAD")


DOC_V1 = """# Guide

**Version 1.0.0**

## 1. Install

Run the installer.

## 2. Use

Start it.
"""


@pytest.fixture
def repo(tmp_path):
    """main: initial commit, !1 (v1.0.0), a stamp-only commit, !2 with a
    trailer and two authors, !3 on another file, then an unmerged commit."""
    r = Repo(tmp_path / "repo")
    r.write("docs/guide.md", DOC_V1)
    r.write("docs/other.md", "# Other\n\nText.\n")
    r.commit("Add the guide")

    def first():
        r.write("docs/guide.md", DOC_V1.replace("Run the installer.",
                                                "Run the installer as root."))
        r.commit("Say who runs the installer")
    r.merge_request("install-root", 1, "Installer needs root", first)
    r.git("tag", "v1.0.0")

    r.write("docs/guide.md", (r.root / "docs/guide.md").read_text().replace(
        "**Version 1.0.0**", "**Version 1.1.0**"))
    r.commit("Stamp 1.1.0")

    def second():
        text = (r.root / "docs/guide.md").read_text()
        r.write("docs/guide.md", text.replace("Start it.", "Start it with --fast."))
        r.commit("Document --fast\n\nDoc-Change: docs/guide.md: Section 2 documents the --fast option\n"
                 "Doc-Change: docs/other.md: unrelated note")
        text = (r.root / "docs/guide.md").read_text()
        r.write("docs/guide.md", text + "\n## 3. Remove\n\nDelete the directory.\n")
        r.commit("Add removal", author="Bob Builder")
    r.merge_request("fast", 2, "Fast mode", second)

    def third():
        r.write("docs/other.md", "# Other\n\nMore text.\n")
        r.commit("Edit the other document")
    r.merge_request("other", 3, "Other document", third)

    text = (r.root / "docs/guide.md").read_text()
    r.write("docs/guide.md", text.replace("Delete the directory.", "Delete the directory, then log out."))
    r.commit("Tell the reader to log out")
    return r


def _md2pdf(cwd, *args):
    env = dict(os.environ, PYTHONPATH=str(SRC))
    return subprocess.run([sys.executable, "-m", "md2pdf", *args], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=900, check=False)


def _history(repo, **options):
    options.setdefault("tags", "v*")
    return cli.collect_history(["docs/guide.md"], cwd=str(repo.root), **options)


def _amendments(history):
    return [a for version in history["versions"] for a in version["amendments"]]


# --- which amendments ------------------------------------------------------

def test_one_amendment_per_merge_request_that_touched_the_document(repo):
    ids = [a["id"] for a in _amendments(_history(repo))]
    # newest first; !3 changed another file; the stamp-only commit is kept
    # here because no --history-ignore-line says what a stamp is.
    assert ids[1] == "!2"
    assert ids[-2] == "!1"
    assert "!3" not in ids


def test_a_commit_made_on_the_main_line_is_an_amendment_of_its_own(repo):
    newest = _amendments(_history(repo))[0]
    assert newest["kind"] == "commit"
    assert newest["text"] == "Tell the reader to log out"
    assert len(newest["id"]) >= 7 and newest["id"] == newest["sha"][:len(newest["id"])]


def test_the_first_commit_is_part_of_the_history(repo):
    oldest = _amendments(_history(repo))[-1]
    assert oldest["text"] == "Add the guide"


def test_a_change_that_only_moves_an_ignored_line_is_not_an_amendment(repo):
    with_stamp = [a["text"] for a in _amendments(_history(repo))]
    without = [a["text"] for a in _amendments(
        _history(repo, ignore_lines=[r"^\*\*Version "]))]
    assert "Stamp 1.1.0" in with_stamp
    assert "Stamp 1.1.0" not in without
    assert len(without) == len(with_stamp) - 1


def test_unit_commit_lists_every_commit(repo):
    texts = [a["text"] for a in _amendments(_history(repo, unit="commit"))]
    assert "Add removal" in texts
    assert "Say who runs the installer" in texts
    assert not any(t.startswith("Merge branch") for t in texts)


# --- what an amendment says ------------------------------------------------

def test_the_text_is_the_title_of_the_merge_request(repo):
    first = next(a for a in _amendments(_history(repo)) if a["id"] == "!1")
    assert first["text"] == "Installer needs root"
    assert first["title"] == "Installer needs root"
    assert first["kind"] == "merge"


def test_a_trailer_naming_the_document_replaces_the_title(repo):
    second = next(a for a in _amendments(_history(repo)) if a["id"] == "!2")
    assert second["text"] == "Section 2 documents the --fast option"
    assert second["title"] == "Fast mode"


def test_a_trailer_naming_another_document_is_not_used(repo):
    texts = " ".join(a["text"] for a in _amendments(_history(repo)))
    assert "unrelated note" not in texts


def _reworded(tmp_path, message):
    r = Repo(tmp_path / "trailer")
    r.write("a.md", "# A\n\ntext\n")
    r.commit("Start")
    r.write("a.md", "# A\n\nwords\n")
    r.commit(message)
    return _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))[0]["text"]


def test_a_trailer_is_read_when_another_paragraph_of_trailers_follows(tmp_path):
    """A forge that squashes, or a tool that signs its commits, appends its
    trailers after a blank line. git then takes the last paragraph alone for
    the trailers, and the wording would be dropped without a word."""
    assert _reworded(tmp_path, (
        "Change the code\n\n"
        "Doc-Change: a.md: Reworded the introduction\n\n"
        "Co-authored-by: Bob Builder <bob@example.org>")) == "Reworded the introduction"


def test_a_trailer_may_run_over_several_lines(tmp_path):
    assert _reworded(tmp_path, (
        "Change the code\n\n"
        "Doc-Change: a.md: Reworded the introduction,\n"
        "  and the example that follows it\n"
        "Signed-off-by: Ada Author <ada@example.org>")
    ) == "Reworded the introduction, and the example that follows it"


def test_the_key_of_a_trailer_is_read_whatever_its_case(tmp_path):
    """As git reads the key of a trailer."""
    assert _reworded(tmp_path, "Change\n\ndoc-change: a.md: Reworded") == "Reworded"


def test_a_sentence_that_quotes_the_trailer_is_not_one(tmp_path):
    """Only a line that starts with the key says something."""
    assert _reworded(tmp_path, (
        "Explain the trailer\n\n"
        "A line such as \"Doc-Change: a.md: text\" words an amendment.\n"
        "  Doc-Change: a.md: an indented example")) == "Explain the trailer"


def test_the_document_id_can_be_chosen(repo):
    history = _history(repo, doc_id="docs/other.md")
    second = next(a for a in _amendments(history) if a["id"] == "!2")
    assert second["text"] == "unrelated note"


def test_authors_are_those_of_the_commits_that_touched_the_document(repo):
    second = next(a for a in _amendments(_history(repo)) if a["id"] == "!2")
    assert second["authors"] == ["Ada Author", "Bob Builder"]
    assert second["commits"] == 2


def test_the_date_is_the_day_it_reached_the_main_line(repo):
    first = next(a for a in _amendments(_history(repo)) if a["id"] == "!1")
    merged = repo.git("log", "-1", "--format=%cs", first["sha"])
    assert first["date"] == merged


def test_sections_touched_are_the_headings_above_the_changes(repo):
    second = next(a for a in _amendments(_history(repo)) if a["id"] == "!2")
    assert second["sections"] == ["2. Use", "3. Remove"]
    first = next(a for a in _amendments(_history(repo)) if a["id"] == "!1")
    assert first["sections"] == ["1. Install"]


def test_the_amendment_that_creates_the_document_says_so(repo):
    """Listing every heading of a new file as "touched" says nothing."""
    oldest = _amendments(_history(repo))[-1]
    assert oldest["created"] is True
    assert oldest["sections"] == []
    newer = next(a for a in _amendments(_history(repo)) if a["id"] == "!1")
    assert newer["created"] is False
    text = cli.history_markdown(_history(repo), title="History", level=2)
    row = next(line for line in text.splitlines() if "Add the guide" in line)
    assert "new document" in row


def test_a_page_added_to_a_document_is_named_by_its_title(tmp_path):
    """Every heading of a new file is new: its title says it all."""
    r = Repo(tmp_path / "pages")
    r.write("man/a.md", "# A\n\n## One\n\ntext\n")
    r.commit("Start")
    r.write("man/a.md", "# A\n\n## One\n\nwords\n")
    r.write("man/b.md", "# B\n\n## Two\n\ntext\n\n## Three\n\nmore\n")
    r.commit("Add page B")
    newest = _amendments(cli.collect_history(["man"], cwd=str(r.root)))[0]
    assert newest["created"] is False          # the document was there
    assert newest["sections"] == ["One", "B"]


def test_a_changed_line_that_looks_like_a_diff_header_is_content(tmp_path):
    """A removed "-- flag" reads "--- flag" in a diff, and an added "++ x"
    reads "+++ x": neither is the header of a file."""
    r = Repo(tmp_path / "dashes")
    r.write("a.md", "# A\n\n## One\n\n-- old flag\n\n## Two\n\ntext\n")
    r.commit("Start")
    r.write("a.md", "# A\n\n## One\n\n++ new flag\nmore\n\n## Two\n\ntext\n")
    r.commit("Swap the flag")
    newest = _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))[0]
    assert newest["sections"] == ["One"]


def test_a_line_starting_with_two_signs_does_not_shift_the_next_ones(tmp_path):
    """The lines after it must still be counted where they are."""
    r = Repo(tmp_path / "shift")
    r.write("a.md", "# A\n\n## One\n\nold\n\n## Two\n\ntext\n")
    r.commit("Start")
    r.write("a.md", "# A\n\n## One\n\n++x\n++y\n## Inserted\nnew\n\n## Two\n\ntext\n")
    r.commit("Insert")
    newest = _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))[0]
    assert newest["sections"] == ["One", "Inserted"]


def test_removing_only_lines_that_start_with_dashes_is_an_amendment(tmp_path):
    r = Repo(tmp_path / "removal")
    r.write("a.md", "# A\n\n## One\n\n--flag does this\n\n## Two\n\ntext\n")
    r.commit("Start")
    r.write("a.md", "# A\n\n## One\n\n## Two\n\ntext\n")
    r.commit("Drop the flag")
    titles = [a["title"] for a in _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))]
    assert titles == ["Drop the flag", "Start"]


def test_a_long_list_of_sections_is_shortened_in_the_table_only(tmp_path):
    r = Repo(tmp_path / "long")
    body = "".join(f"## S{i}\n\ntext {i}\n\n" for i in range(1, 10))
    r.write("a.md", "# A\n\n" + body)
    r.commit("Start")
    r.write("a.md", "# A\n\n" + body.replace("text", "words"))
    r.commit("Reword everything")
    history = cli.collect_history(["a.md"], cwd=str(r.root))
    newest = _amendments(history)[0]
    assert len(newest["sections"]) == 9
    row = next(line for line in cli.history_markdown(history).splitlines()
               if "Reword everything" in line)
    assert "S1; S2; S3; S4; S5; … (4 more)" in row
    assert "S6" not in row


def test_a_github_pull_request_is_recognised(tmp_path):
    r = Repo(tmp_path / "gh")
    r.write("a.md", "# A\n\none\n")
    r.commit("Start")
    r.git("switch", "-q", "-c", "topic")
    r.write("a.md", "# A\n\ntwo\n")
    r.commit("Change")
    r.git("switch", "-q", "main")
    r.git("merge", "-q", "--no-ff", "topic", "-m",
          "Merge pull request #12 from someone/topic\n\nSay two instead of one")
    r.write("a.md", "# A\n\nthree\n")
    r.commit("Say three (#13)")
    amendments = _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))
    assert [(a["id"], a["text"]) for a in amendments[:2]] == [
        ("#13", "Say three"), ("#12", "Say two instead of one")]


# --- versions --------------------------------------------------------------

def test_amendments_are_grouped_by_the_tag_that_released_them(repo):
    history = _history(repo)
    assert [v["version"] for v in history["versions"]] == ["unreleased", "1.0.0"]
    released = history["versions"][1]
    assert released["tag"] == "v1.0.0"
    assert [a["id"] for a in released["amendments"]][0] == "!1"
    assert "!2" in [a["id"] for a in history["versions"][0]["amendments"]]


def test_a_version_carries_the_date_of_its_tag(repo):
    released = _history(repo)["versions"][1]
    assert released["date"] == repo.git("log", "-1", "--format=%cs", "v1.0.0")


def test_without_a_tag_pattern_there_is_one_group_and_no_version(repo):
    history = _history(repo, tags=None)
    assert len(history["versions"]) == 1
    assert history["versions"][0]["version"] is None


def test_a_version_without_amendment_is_left_out(repo):
    repo.git("tag", "v1.1.0")
    repo.write("docs/other.md", "# Other\n\nAgain.\n")
    repo.commit("Other again")
    repo.git("tag", "v1.2.0")
    versions = [v["version"] for v in _history(repo)["versions"]]
    assert versions == ["1.1.0", "1.0.0"]


# --- paths -----------------------------------------------------------------

def test_a_renamed_file_keeps_its_history(repo):
    repo.git("mv", "docs/guide.md", "docs/manual.md")
    repo.commit("Rename the guide")
    history = cli.collect_history(["docs/manual.md"], cwd=str(repo.root), tags="v*")
    ids = [a["id"] for a in _amendments(history)]
    assert "!1" in ids and "!2" in ids


def test_several_paths_make_one_history(repo):
    history = cli.collect_history(["docs/guide.md", "docs/other.md"],
                                  cwd=str(repo.root), tags="v*")
    assert "!3" in [a["id"] for a in _amendments(history)]


def test_a_directory_is_a_path(repo):
    history = cli.collect_history(["docs"], cwd=str(repo.root), tags="v*")
    assert "!3" in [a["id"] for a in _amendments(history)]


def test_a_file_name_with_a_space_is_followed(tmp_path):
    """git ends such a name with a tab in the diff header."""
    r = Repo(tmp_path / "space")
    r.write("my guide.md", "# A\n\n## One\n\ntext\n")
    r.commit("Start")
    r.write("my guide.md", "# A\n\n## One\n\nwords\n")
    r.commit("Reword")
    newest = _amendments(cli.collect_history(["my guide.md"], cwd=str(r.root)))[0]
    assert newest["sections"] == ["One"]


def test_deleting_a_file_of_the_document_is_an_amendment(tmp_path):
    r = Repo(tmp_path / "delete")
    r.write("man/a.md", "# A\n\ntext\n")
    r.write("man/b.md", "# B\n\ntext\n")
    r.commit("Start")
    (r.root / "man/b.md").unlink()
    r.commit("Remove page B")
    titles = [a["title"] for a in _amendments(cli.collect_history(["man"], cwd=str(r.root)))]
    assert titles == ["Remove page B", "Start"]


def test_a_carriage_return_inside_a_changed_line_is_content(tmp_path):
    """Read as text, git's output would break the line in two, and the hunk
    would hold one row more than it says."""
    r = Repo(tmp_path / "cr")
    r.write("a.md", "# A\n\n## One\n\nold\n\n## Two\n\ntext\n")
    r.commit("Start")
    (r.root / "a.md").write_bytes(
        b"# A\n\n## One\n\nold\n\rnew\n## Inserted\nmore\n\n## Two\n\ntext\n")
    r.commit("Insert a section")
    newest = _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))[0]
    assert (newest["title"], newest["sections"]) == ("Insert a section", ["One", "Inserted"])


def test_the_git_configuration_of_the_user_changes_nothing(tmp_path, monkeypatch):
    """Prefixes, quoted names and merged hunks are settings of the person
    who runs md2pdf, not of the document."""
    r = Repo(tmp_path / "config")
    body = "# A\n\n## One\n\na\n\n## Two\n\nb\n\n## Three\n\nc\n"
    # git quotes a name that holds a quote; Windows refuses one in a file name.
    name = "my doc.md" if os.name == "nt" else 'my "doc".md'
    r.write(name, body)
    r.commit("Start")
    r.write(name, body.replace("\na\n", "\nA\n").replace("\nc\n", "\nC\n"))
    r.commit("Edit One and Three")
    config = tmp_path / "gitconfig"
    config.write_text("[diff]\n\tinterHunkContext = 20\n\tsrcPrefix = x/\n"
                      "\tdstPrefix = y/\n\tmnemonicPrefix = true\n\tnoprefix = true\n"
                      "\trelative = true\n[core]\n\tquotePath = true\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    newest = _amendments(cli.collect_history([name], cwd=str(r.root)))[0]
    assert (newest["title"], newest["sections"]) == ("Edit One and Three", ["One", "Three"])


def test_a_new_file_is_named_by_its_top_level_headings(tmp_path):
    """A page with two appendices and no title above them names both."""
    r = Repo(tmp_path / "top")
    r.write("man/a.md", "# A\n\ntext\n")
    r.commit("Start")
    r.write("man/b.md", "## Appendix A\n\n### Detail\n\nx\n\n## Appendix B\n\ny\n")
    r.commit("Add the appendices")
    newest = _amendments(cli.collect_history(["man"], cwd=str(r.root)))[0]
    assert newest["sections"] == ["Appendix A", "Appendix B"]


def test_two_wordings_of_one_commit_keep_their_order(tmp_path):
    r = Repo(tmp_path / "order")
    r.write("a.md", "# A\n\none\n")
    r.commit("Start")
    r.write("a.md", "# A\n\ntwo\n")
    r.commit("Edit\n\nDoc-Change: a.md: First point\nDoc-Change: a.md: Second point")
    newest = _amendments(cli.collect_history(["a.md"], cwd=str(r.root)))[0]
    assert newest["text"] == "First point; Second point"


def test_a_release_is_dated_by_its_tag(tmp_path):
    """An annotated tag made days after its commit dates the release."""
    r = Repo(tmp_path / "tagdate")
    r.write("a.md", "# A\n\none\n")
    r.commit("Start")
    r.git("tag", "-a", "v1.0.0", "-m", "v1.0.0")     # one day later on the fixture's clock
    history = cli.collect_history(["a.md"], cwd=str(r.root), tags="v*")
    released = next(v for v in history["versions"] if v["version"] == "1.0.0")
    commit_day = r.git("log", "-1", "--format=%cs")
    assert released["date"] != commit_day
    assert released["date"] == r.git("for-each-ref", "--format=%(creatordate:short)",
                                      "refs/tags/v1.0.0")


# --- refusals --------------------------------------------------------------

def test_history_path_with_several_inputs_is_refused(repo):
    """--history-path says what ONE document is made of."""
    res = _md2pdf(repo.root, "--history", "--history-path", "docs",
                  "docs/guide.md", "docs/other.md", "out/")
    assert res.returncode != 0
    assert "--history-path" in res.stderr


def test_outside_a_repository_is_an_error(tmp_path):
    (tmp_path / "a.md").write_text("# A\n", encoding="utf-8")
    with pytest.raises(cli.HistoryError, match="not in a git repository"):
        cli.collect_history(["a.md"], cwd=str(tmp_path))


def test_a_shallow_clone_is_refused(repo, tmp_path):
    """A truncated history would be printed as if it were the whole of it."""
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", repo.root.as_uri(), str(shallow)],
                   check=True, capture_output=True)
    with pytest.raises(cli.ShallowHistoryError, match="shallow"):
        cli.collect_history(["docs/guide.md"], cwd=str(shallow))


@needs_pandoc
def test_history_in_a_shallow_clone_fails_and_writes_nothing(repo, tmp_path):
    """Without the section the PDF would look complete: the history was asked
    for, and a full clone gives it. Outside any repository there is no
    history to fetch, and the document is converted with a warning."""
    shallow = tmp_path / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", repo.root.as_uri(), str(shallow)],
                   check=True, capture_output=True)
    res = _md2pdf(shallow, "--history", "docs/guide.md")
    assert res.returncode != 0
    assert "shallow" in res.stderr
    assert not (shallow / "docs" / "guide.pdf").exists()


# --- extra lines -----------------------------------------------------------

def test_extra_lines_are_attached_to_their_version(repo):
    history = _history(repo, extra={"1.0.0": ["+3 requirements"],
                                    "unreleased": ["1 modified"]})
    by_version = {v["version"]: v["extra"] for v in history["versions"]}
    assert by_version == {"unreleased": ["1 modified"], "1.0.0": ["+3 requirements"]}


# --- rendering -------------------------------------------------------------

def test_the_section_has_one_heading_per_version_and_one_row_per_amendment(repo):
    text = cli.history_markdown(_history(repo, ignore_lines=[r"^\*\*Version "]),
                                title="History", level=2)
    lines = text.splitlines()
    assert "## History" in lines
    assert any(line.startswith("### Unreleased") for line in lines)
    assert any(line.startswith("### 1.0.0") for line in lines)
    row = next(line for line in lines if "!2" in line)
    assert r"Section 2 documents the \-\-fast option" in row     # printed as written
    assert "Ada Author, Bob Builder" in row
    assert "2. Use; 3. Remove" in row


def test_a_pipe_in_a_title_does_not_break_the_table(tmp_path):
    r = Repo(tmp_path / "pipe")
    r.write("a.md", "# A\n\none\n")
    r.commit("Use a | b here")
    text = cli.history_markdown(cli.collect_history(["a.md"], cwd=str(r.root)),
                                title="History", level=2)
    row = next(line for line in text.splitlines() if "Use a" in line)
    assert r"a \| b" in row


def _rendered_cells(markdown: str) -> list[list[str]]:
    """The cells of the table rows as pandoc reads them, as plain text."""
    html = subprocess.run(["pandoc", "-f", "markdown", "-t", "html"], input=markdown,
                          capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    cells = [re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S) for row in rows]
    return [[_html.unescape(re.sub(r"<[^>]+>", "", cell)).strip() for cell in row]
            for row in cells]


@needs_pandoc
@pytest.mark.parametrize("subject", [
    "Document --fast and --slow",
    "Name the file <id>.md",
    "Match grep 'a\\|b' and *stars* and _under_",
    "Quote `code`, #1 and !2 and [link](x)",
])
def test_a_wording_is_printed_as_written(tmp_path, subject):
    """A cell says its text: "--fast" is not an en dash, "<id>" not a tag,
    and a backslash before a pipe does not split the row."""
    r = Repo(tmp_path / "markdown")
    r.write("a.md", "# A\n\none\n")
    r.commit(subject)
    text = cli.history_markdown(cli.collect_history(["a.md"], cwd=str(r.root)),
                                title="History", level=2)
    body = [row for row in _rendered_cells(text) if row and row[0] != "Date"]
    assert len(body) == 1
    assert len(body[0]) == 5
    assert body[0][1] == subject
    assert body[0][4] == "Ada Author"


def test_no_amendment_no_section(repo):
    history = cli.collect_history(["nothing-here.md"], cwd=str(repo.root))
    assert cli.history_markdown(history, title="History", level=2) == ""


# --- command line ----------------------------------------------------------

def test_history_json_writes_the_data_and_converts_nothing(repo):
    res = _md2pdf(repo.root, "--history-json", "-", "--history-tags", "v*",
                  "docs/guide.md")
    assert res.returncode == 0, res.stderr
    data = json.loads(res.stdout)
    assert data["document"] == "docs/guide.md"
    assert data["versions"][1]["version"] == "1.0.0"
    assert not (repo.root / "docs/guide.pdf").exists()


def test_history_json_needs_no_input_when_paths_are_given(repo):
    out = repo.root / "h.json"
    res = _md2pdf(repo.root, "--history-json", str(out), "--history-path", "docs",
                  "--history-id", "the-docs")
    assert res.returncode == 0, res.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["document"] == "the-docs"
    assert "!3" in [a["id"] for v in data["versions"] for a in v["amendments"]]


def test_history_json_outside_a_repository_fails(tmp_path):
    (tmp_path / "a.md").write_text("# A\n", encoding="utf-8")
    res = _md2pdf(tmp_path, "--history-json", "-", "a.md")
    assert res.returncode != 0
    assert "not in a git repository" in res.stderr


@needs_pandoc
@pytest.mark.integration
def test_history_adds_a_bookmarked_section_to_the_pdf(repo):
    res = _md2pdf(repo.root, "--history", "--history-tags", "v*", "--check-bookmarks",
                  "--history-ignore-line", r"^\*\*Version ", "docs/guide.md")
    assert res.returncode == 0, res.stderr
    outline = cli.pdf_outline(str(repo.root / "docs/guide.pdf"))
    assert (2, "History") in outline
    assert any(level == 3 and title.startswith("1.0.0") for level, title in outline)
    pypdf = pytest.importorskip("pypdf")
    text = "".join(page.extract_text() for page in
                   pypdf.PdfReader(str(repo.root / "docs/guide.pdf")).pages)
    assert "Installer needs root" in text
    # The source is not rewritten.
    assert "History" not in (repo.root / "docs/guide.md").read_text(encoding="utf-8")


@needs_pandoc
@pytest.mark.integration
def test_history_outside_a_repository_warns_and_still_converts(tmp_path):
    (tmp_path / "a.md").write_text("# A\n\nText.\n", encoding="utf-8")
    res = _md2pdf(tmp_path, "--history", "a.md")
    assert res.returncode == 0, res.stderr
    assert "history" in res.stderr.lower()
    assert (tmp_path / "a.pdf").exists()
