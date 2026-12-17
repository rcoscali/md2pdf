#!/usr/bin/env python3
"""Build the manual PDF from the wiki pages of docs/manual/.

The pages are the manual and the wiki at once: one source, two renderings.
GitHub reads `[[Page]]` as a wiki link; pandoc does not, so the links are
rewritten to ordinary Markdown links pointing at the heading pandoc gives each
page. The pages are then concatenated in reading order behind a frontmatter
that becomes the cover, and rendered with the house style of manual.css.

    python3 docs/manual/build-manual.py                 # build the PDF
    python3 docs/manual/build-manual.py --print-source  # show what pandoc gets
"""

import argparse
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


def pdf_command(source: Path, output: Path) -> list[str]:
    """The renderer, the pinned CLI when the venv has one."""
    local = ROOT / ".venv" / "bin" / "md2pdf"
    engine = str(local) if local.exists() else "md2pdf"
    return [
        engine,
        str(source),
        str(output),
        "--number-sections",
        "--toc-depth", "2",
        "--toc-leaders",
        "--toc-page",
        "--css", str(HERE / "manual.css"),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the md2pdf manual PDF.")
    parser.add_argument(
        "--print-source",
        action="store_true",
        help="print the concatenated Markdown instead of building the PDF",
    )
    args = parser.parse_args()

    text = document()
    if args.print_source:
        sys.stdout.write(text)
        return 0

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
        subprocess.run(pdf_command(source, output), cwd=ROOT, check=True)
    finally:
        source.unlink(missing_ok=True)
    print(f"wrote {output.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
