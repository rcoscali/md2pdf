#!/usr/bin/env python3
"""Build the manual PDF from the wiki pages of docs/manual/.

The pages are the manual and the wiki at once: one source, two renderings.
GitHub reads `[[Page]]` as a wiki link; pandoc does not, so the links are
rewritten to ordinary Markdown links pointing at the heading pandoc gives each
page. The pages are then concatenated in reading order behind a frontmatter
that becomes the cover, and rendered with the house style of manual.css.

The manual is built with what it documents: its outline is checked against
its headings, and its last chapter is its own history, read from git.

    python3 docs/manual/build-manual.py                 # build the PDF
    python3 docs/manual/build-manual.py --no-history    # from a shallow clone
    python3 docs/manual/build-manual.py --print-source  # show what pandoc gets
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from datetime import date as today_date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

# Reading order. Home is the preface: its `# ` title is dropped because the
# frontmatter already carries it, so it is not printed twice.
ORDER = [
    "Home",
    "Installation",
    "Usage",
    "Options",
    "Diagrams",
    "Code-and-math",
    "Report-documents",
    "Bookmarks-and-history",
    "Tables",
    "Cache-and-engine",
    "Packages",
    "Troubleshooting",
    "Publishing",
]

# The history of the manual, its last chapter. Everything under docs/manual/
# makes the manual: the pages, the stylesheet and this script. A commit words
# its change for the manual with a trailer, `Doc-Change: manual: <text>`.
HISTORY_TITLE = "History of this manual"
HISTORY_ID = "manual"
HISTORY_TAGS = "v*"

# A release moves the version in the install commands of Installation.md and
# Packages.md, and nothing else. Each pattern is one of those lines, whole: a
# release that changes nothing else is not an amendment of the manual, while
# any other edit of the same line, or a sentence that names a version, is.
_V = r"\d+\.\d+\.\d+"
_GH = r"https://github\.com/rcoscali/md2pdf"
_APT = r"https://packages\.cohenscali\.net/apt"
VERSION_STAMPS = [
    rf"^(?:uv tool|pipx) install git\+{_GH}@v{_V}$",
    rf"^curl -fsSLO {_GH}/releases/download/v{_V}/md2pdf_{_V}-1_all\.deb$",
    rf"^sudo apt install \./md2pdf_{_V}-1_all\.deb$",
    rf"^sudo dnf install {_GH}/releases/download/v{_V}/md2pdf-{_V}-1\.noarch\.rpm$",
    rf"^Filename: \./md2pdf_{_V}-1_all\.deb$",
    # Until 1.11.0 a sentence of Packages.md quoted the package URL with the
    # version of the day; it now says X.Y.Z. The releases before still moved it.
    rf"^therefore be `{_APT}/md2pdf_{_V}-1_all\.deb`; the$",
    rf"^curl -fsSLO {_APT}/md2pdf_{_V}-1_all\.deb$",
    rf"^curl -fsS {_APT}/Packages \| grep -A4 '\^Version: {_V}-1'$",
    rf"^sha256sum md2pdf_{_V}-1_all\.deb$",
]

WIKI_LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")


def page_title(name: str) -> str:
    """The `# ` heading a page starts with, which becomes its chapter title."""
    text = (HERE / f"{name}.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    raise SystemExit(f"page {name}.md has no '# ' heading")


def anchor(page: str) -> str:
    """pandoc's auto-identifier for the chapter title of a page.

    pandoc lowercases, turns spaces into hyphens, and drops everything that is
    not alphanumeric, a hyphen, an underscore or a period.
    """
    title = page_title(page)
    slug = title.lower().replace(" ", "-")
    return re.sub(r"[^a-z0-9._-]", "", slug)


def convert_links(text: str) -> str:
    """`[[Page]]` and `[[Page|label]]` become links to that chapter.

    Code is left alone: `Publishing.md` shows `[[Page]]` as an example, and a
    fenced block or an inline span holding one must keep it, not turn it into
    a link to a chapter that does not exist.
    """

    def replace(match: re.Match[str]) -> str:
        page, label = match.group(1), match.group(2) or match.group(1)
        return f"[{label}](#{anchor(page)})"

    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        opening = FENCE.match(line)
        if fence is None:
            if opening:
                fence = opening.group(1)[0] * len(opening.group(1))
                out.append(line)
                continue
            out.append(_convert_outside_code(line, replace))
        else:
            if opening and opening.group(1)[0] == fence[0] and len(opening.group(1)) >= len(fence):
                fence = None
            out.append(line)
    return "".join(out)


def _convert_outside_code(line: str, replace) -> str:
    """Convert the wiki links of a line, sparing its inline code spans."""
    parts = re.split(r"(`+[^`]*`+)", line)
    return "".join(
        part if index % 2 else WIKI_LINK.sub(replace, part)
        for index, part in enumerate(parts)
    )


def strip_title(text: str) -> str:
    """Replace the `# ...` title of a page with its chapter title.

    Home's own title repeats the document's, so the preface is titled
    `Introduction` instead: every page is then a numbered chapter, and nothing
    lands in an unnumbered chapter 0.
    """
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith("# "):
            return f"# Introduction\n" + "".join(lines[index + 1:]).lstrip("\n")
    return text


def read_page(name: str) -> str:
    path = HERE / f"{name}.md"
    if not path.exists():
        raise SystemExit(f"missing page: {path}")
    body = path.read_text(encoding="utf-8")
    if name == "Home":
        body = strip_title(body)
    return convert_links(body).strip("\n")


def project_version() -> str:
    text = (ROOT / "src/md2pdf/cli.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("could not read __version__ from src/md2pdf/cli.py")
    return match.group(1)


def frontmatter() -> str:
    today = today_date.today()
    return (
        "---\n"
        'title: "md2pdf manual"\n'
        'subtitle: "Markdown to PDF through pandoc and a pinned WeasyPrint"\n'
        f'author: "md2pdf {project_version()}"\n'
        f'date: "{today.day} {today.strftime("%B %Y")}"\n'
        "lang: en\n"
        # The cover carries the licence of the text: the code is MIT, the prose
        # is not. It is the `abstract` because the title block template has no
        # field of its own for it; manual.css styles it as a cover line.
        "abstract: "
        '"Text and diagrams © Rémi Cohen-Scali, '
        '[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). '
        'The software is MIT."\n'
        "---\n\n"
    )


def document() -> str:
    return frontmatter() + "\n\n".join(read_page(name) for name in ORDER) + "\n"


def renderer() -> list[str]:
    """The md2pdf of this tree: a manual is rendered by the version it describes.

    `uv sync` installs it as `.venv/bin/md2pdf`. Without that venv the module
    is run from `src/`, and never the md2pdf found on PATH: an installed
    release may be older than the options passed below.
    """
    local = ROOT / ".venv" / "bin" / "md2pdf"
    if local.exists():
        return [str(local)]
    return [sys.executable, "-m", "md2pdf"]


def renderer_env() -> dict[str, str]:
    """The environment in which `python -m md2pdf` finds this tree first."""
    env = dict(os.environ)
    inherited = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src")] + ([inherited] if inherited else []))
    return env


def shallow_clone() -> bool:
    """Whether git holds only the end of the history of this tree.

    md2pdf refuses a shallow clone too, but in its own words: main() asks
    first, so that the message names this script's way out, --no-history.
    """
    try:
        answer = subprocess.run(
            ["git", "rev-parse", "--is-shallow-repository"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        ).stdout
    except OSError:
        return False                       # no git: md2pdf will say so
    return answer.strip() == "true"


def own_repository() -> bool:
    """Whether git answers for this tree, and not for one that contains it.

    A source archive unpacked inside another repository would otherwise get
    that repository's history under the title "History of this manual".
    """
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        ).stdout.strip()
    except OSError:
        return False
    return bool(top) and Path(top).resolve() == ROOT.resolve()


def check_history_chapter(pdf: Path) -> None:
    """Fail unless the manual ends with its history, with a release in it.

    md2pdf leaves the section out, with a warning, when git records no change
    or cannot be read; and without the tags every amendment is filed under
    Unreleased. Either way the manual would be published wrong and the build
    would succeed: it is read back here instead.
    """
    sys.path.insert(0, str(ROOT / "src"))
    from md2pdf import cli

    outline = cli.pdf_outline(str(pdf))
    chapters = [i for i, (level, _title) in enumerate(outline) if level == 1]
    last = outline[chapters[-1]][1] if chapters else ""
    if not last.endswith(HISTORY_TITLE):
        raise SystemExit(f"{pdf.name} does not end with '{HISTORY_TITLE}' "
                         f"(its last chapter is '{last}'): see md2pdf's warning above")
    versions = [title for level, title in outline[chapters[-1] + 1:] if level == 2]
    # "14.2 1.10.2 — 2026-12-16": a release and the date of its tag.
    released = re.compile(r" \d+\.\d+\.\d+ — \d{4}-\d{2}-\d{2}$")
    if not any(released.search(title) for title in versions):
        raise SystemExit(f"the history of the manual names no release ({versions}): "
                         "the tags are missing; fetch them with `git fetch --tags`")
    print(f"history: {', '.join(versions)}")


def pdf_command(source: Path, output: Path, history: bool = True) -> list[str]:
    """The conversion, run from the root of the repository."""
    command = [
        *renderer(),
        str(source),
        str(output),
        "--number-sections",
        "--toc-depth", "2",
        "--toc-leaders",
        "--toc-page",
        "--css", str(HERE / "manual.css"),
        # The outline is read back from the PDF and compared with the
        # headings: a rule of manual.css that dropped or renamed a bookmark
        # fails the build instead of reaching a reader.
        "--check-bookmarks",
    ]
    if history:
        command += [
            "--history",
            # The input is a concatenation written for this build and has no
            # history of its own: the document is the directory of its pages.
            "--history-path", HERE.relative_to(ROOT).as_posix(),
            "--history-id", HISTORY_ID,
            "--history-tags", HISTORY_TAGS,
            "--history-title", HISTORY_TITLE,
        ]
        for pattern in VERSION_STAMPS:
            command += ["--history-ignore-line", pattern]
    return command


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the md2pdf manual PDF.")
    parser.add_argument(
        "--print-source",
        action="store_true",
        help="print the concatenated Markdown instead of building the PDF",
    )
    parser.add_argument(
        "--no-history",
        action="store_true",
        help="leave the history chapter out; a shallow clone cannot give it, "
             "and md2pdf refuses a truncated one",
    )
    args = parser.parse_args()

    text = document()
    if args.print_source:
        sys.stdout.write(text)
        return 0

    history = not args.no_history
    if history and not own_repository():
        # A source archive: there is no history to read, and the one of a
        # repository that happens to contain the tree is not the manual's.
        print("not a git clone of md2pdf: the manual is built without its history",
              file=sys.stderr)
        history = False
    if history and shallow_clone():
        raise SystemExit(
            "this clone is shallow: the history of the manual, its last chapter, "
            "cannot be read from it.\n"
            "Fetch the rest with `git fetch --unshallow --tags`, or build without "
            "the chapter: --no-history"
        )
    output = HERE / "md2pdf-manual.pdf"
    # The temporary file lives beside the pages: pandoc resolves a document's
    # relative links from the document's own directory, and the pages link to
    # files of the repository.
    with tempfile.NamedTemporaryFile(
        "w", suffix=".md", dir=HERE, delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(text)
        source = Path(tmp.name)
    try:
        print(f"building {output.relative_to(ROOT)} …", flush=True)
        subprocess.run(
            pdf_command(source, output, history=history),
            cwd=ROOT, env=renderer_env(), check=True,
        )
    finally:
        source.unlink(missing_ok=True)
    if history:
        check_history_chapter(output)
    print(f"wrote {output.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
