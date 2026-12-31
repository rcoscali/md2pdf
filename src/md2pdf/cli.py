#!/usr/bin/env python3
"""
md2pdf - Convert Markdown to PDF via pandoc, rendering embedded DOT, Mermaid and PlantUML
diagrams and ASCII trees as images, and adding a linked table of contents.

Usage: md2pdf [OPTIONS] input.md [output.pdf|output_dir]
       md2pdf [OPTIONS] input1.md input2.md ... output_dir

If the output argument is a directory -- an existing one, or a path ending
with '/' or without any extension -- the PDF is written to
<output_dir>/<input basename>.pdf and the derived path is printed. A missing
directory (or a missing parent of an explicit '.pdf') is created. Without an
output argument, the PDF is written beside the input. Any other extension
than '.pdf' is refused.

With several inputs, the last argument MUST be such a directory: each input
gives <output_dir>/<its basename>.pdf. Two inputs sharing a basename are
refused before anything is converted, since one PDF would overwrite the
other. A failed conversion does not stop the others; the exit status is 1
if any of them failed, and the failures are listed at the end.

Embedded DOT diagrams are detected as fenced code blocks with the 'dot' language tag:

    ```dot
    digraph G { A -> B; }
    ```

Layout can be tuned per block with KEY=VALUE words on the opening line
(```dot rankdir=TB engine=neato auto=yes), or for every diagram with
--dot-engine, --dot-attr KEY=VALUE, --dot-rankdir and --dot-auto-layout.
Block options win over the command line, which wins over the graph source.

Mermaid diagrams are fenced code blocks tagged 'mermaid'. They are rendered
with a pinned mermaid-cli (MERMAID_CLI_VERSION) that md2pdf installs with npm
in ${XDG_DATA_HOME:-~/.local/share}/md2pdf/mermaid-cli-<version>/ on first
use; a system Chrome/Chromium is used when found. ```mermaid theme=forest
sets a block's theme, --mermaid-theme every block's; --no-mermaid keeps them
as code, as does any failure (with a warning).

PlantUML diagrams are fenced code blocks tagged 'plantuml' or 'puml', with or
without @startuml/@enduml. They are rendered as vector images by a pinned
PlantUML jar (PLANTUML_VERSION, the MIT build) that md2pdf downloads to
${XDG_DATA_HOME:-~/.local/share}/md2pdf/ on first use and checks against a
pinned SHA-256; `java` is required. PlantUML runs with its SANDBOX profile: a
diagram cannot read files or fetch URLs. ```plantuml theme=cerulean sets a
block's theme, --plantuml-theme every block's; scale= and page= work as for
the other blocks; --plantuml-jar uses another jar, --no-plantuml keeps the
blocks as code, as does any failure (with a warning). --plantuml-server URL
renders them with a PlantUML server instead (no Java, no jar): the source of
every diagram is then sent to that server, and to no other; a token goes in
MD2PDF_PLANTUML_SERVER_HEADER as 'Name: value'.

Code blocks are syntax-highlighted by pandoc. A fenced block without a
language tag gets one guessed from strong clues (diff, xml, html, cmake,
makefile, bash, cpp, c, javascript), or stays plain. --highlight-style picks
one of pandoc's styles (HIGHLIGHT_STYLES); --no-highlight turns both off.
--syntax-definition FILE, repeatable, gives pandoc a KDE syntax definition
(XML) so that it colours a language it does not know; md2pdf carries none.
Every *.xml of ${XDG_DATA_HOME:-~/.local/share}/md2pdf/syntax/
(%LOCALAPPDATA%\\md2pdf\\syntax\\ on Windows; MD2PDF_SYNTAX_DIR names another
directory) is given the same way, without an option; --no-syntax-dir ignores
the directory.

Math formulas ($…$ and $$…$$) are rendered as images: --math mathjax (the
default) uses a pinned MathJax (MATHJAX_VERSION) installed with npm in
${XDG_DATA_HOME:-~/.local/share}/md2pdf/mathjax-<version>/ on first use;
--math latex uses latex and dvisvgm (shell escape and all dvisvgm specials
off) and falls back to MathJax, as a whole or per formula; --math none keeps
the TeX source. A formula that cannot be rendered stays as TeX source, with a
warning.

Fenced code blocks containing an ASCII directory/hierarchy tree (lines with ├── or └──;
│ alone does not count) are automatically detected and converted to a Graphviz
tree diagram:

    ```
    project/
    ├── src/
    │   ├── main.c
    │   └── utils.c
    └── Makefile
    ```

If graphviz `dot` is available, each diagram is rendered to PNG and embedded as
a base64 data-URI in the markdown before the pandoc conversion.

A tree whose diagram would be too small to read (labels under 6 pt once it is
shrunk to the page), or that cannot be drawn (--no-dot), is kept as text
instead, in a type small enough for its widest line: no line is folded;
the note printed then ranks every rendering, the one applied marked. --tree
auto|graph|text|svg|none chooses for every tree.

One block can be rendered its own way with words after its language tag, or
with a comment on the line before it:

    <!-- md2pdf: tree=text page=landscape -->

tree=auto|graph|text|svg|none for a tree, art=text|svg|none for ASCII box art,
scale=fit|none (fit never folds a line; none keeps 9 pt type: long tree lines
are folded, a drawing is not enlarged), page=landscape for a diagram, a tree or a drawing that needs
turned pages of its own.

A text block (untagged, or tagged text, txt, plain, ascii or art) with lines
too long for the page is set in a smaller type rather than folded, when the
type stays at 6 pt or more or when the block is a drawing.

Diagrams and formulas are cached on disk: the image drawn for a block is read
back by the next conversion of a document that holds the same block, which
roughly halves the time a rebuild takes. The cache lives in
${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache/ (%LOCALAPPDATA%\\md2pdf\\cache\\
on Windows), one sub-directory per kind, and an entry is swept once it has not
been written for 8 hours, by a sweep that runs in the background at the start
of a conversion. MD2PDF_CACHE=0 turns the cache off, MD2PDF_CACHE_DIR moves it,
MD2PDF_CACHE_MAX_AGE sets how long an entry lasts (900, 90s, 45m, 8h, 7d; 0
keeps them for ever); --no-cache, --cache-dir and --cache-max-age do the same
for one run, and the environment wins over them.

--verbose lists on stderr what was tried for each block, best first, and each
step of the conversion.

Pages are numbered "page N / total" in the bottom-right margin, with the
document title repeated as a running head; the title/TOC page carries neither.
Pass --no-page-numbers to drop both. Note that this relies on CSS @page margin
boxes, which weasyprint supports and wkhtmltopdf does not.

PDF generation goes through pandoc, with weasyprint as the default --pdf-engine:
weasyprint resolves same-document `[text](#anchor)` links and manual `<a id="...">`
anchors into real PDF named destinations (/Dest), so internal navigation and the
generated table of contents (--toc) actually work when opened in a PDF viewer.
--no-toc, or --toc-depth 0, leaves the table of contents out; --no-title
leaves out the title printed above it (the PDF properties keep it).
For a deliverable, --toc-leaders draws the table of contents with dotted leaders
and a page number per entry, --toc-page gives it pages of its own, and
--number-sections numbers the headings; --css FILE adds a project stylesheet
after the built-in one (repeatable). All four are off by default.
--link-base [REPO=]URL rewrites a relative link to an existing file of REPO
(by default the input's git repository) to URL/<its path in REPO>, a .md file
becoming its .pdf and its anchor a #nameddest=, for repositories that publish
their PDFs with the tree of their sources.
wkhtmltopdf, by contrast, turns those same links into external file:// URIs
pointing at a temporary HTML file that no longer exists once conversion is done
-- broken as soon as the PDF is opened. Pass --pdf-engine=wkhtmltopdf to opt into
that anyway (a warning is printed).

The default engine is a PINNED weasyprint (WEASYPRINT_VERSION below), installed
in a venv of its own the first time md2pdf needs it:
${XDG_DATA_HOME:-~/.local/share}/md2pdf/weasyprint-<version>/
(MD2PDF_VENV overrides the location). It is created with `uv` when available,
with `python3 -m venv` + pip otherwise, and needs network access (through the
usual proxy variables) only that once. The weasyprint found on the PATH is
never used for the default: two versions lay out the same table differently,
and 61.1 pushed a whole wide table off the page
where 67.0 fits it. To use another weasyprint anyway, pass its path:
--pdf-engine=/usr/bin/weasyprint.
"""

__version__ = "1.13.0"

import argparse
import base64
import concurrent.futures
import errno
import glob
import hashlib
import difflib
import html
import html.parser
import json
import logging
import os
import pathlib
import re
import secrets
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

WINDOWS = os.name == "nt"


def _lock_file(handle) -> None:
    """Take an exclusive lock on an open file, held until it is closed."""
    if fcntl is not None:
        fcntl.flock(handle, fcntl.LOCK_EX)
        return
    # msvcrt locks a byte range and gives up after ten tries of one second:
    # keep asking, a first-use installation takes longer than that.
    handle.seek(0)
    while True:
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            return
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EDEADLK):
                raise


def data_home() -> str:
    """Where md2pdf keeps what it installs on first use."""
    explicit = os.environ.get("XDG_DATA_HOME")
    if explicit:
        return explicit
    if WINDOWS and os.environ.get("LOCALAPPDATA"):
        return os.environ["LOCALAPPDATA"]
    return os.path.expanduser("~/.local/share")


def bundle_dir() -> str | None:
    """The directory of the self-contained package (MD2PDF_BUNDLE), if any."""
    explicit = os.environ.get("MD2PDF_BUNDLE")
    return os.path.abspath(explicit) if explicit else None


def _bundle_exe(name: str) -> str:
    """File name of a program of the bundle."""
    return name + ".exe" if WINDOWS else name


def use_bundle_tools() -> None:
    """Put the pandoc and graphviz of the bundle first on the PATH.

    pandoc itself finds programs there; md2pdf runs those of the bundle by
    their full path (bundle_tool), as Windows looks in the current directory
    before the PATH.
    """
    bundle = bundle_dir()
    if bundle is None:
        return
    if not os.path.isdir(bundle):
        sys.exit(f"Error: MD2PDF_BUNDLE is set to {bundle}, which is not a directory.")
    if not os.path.isfile(os.path.join(bundle, "pandoc", _bundle_exe("pandoc"))):
        sys.exit(f"Error: the md2pdf installation in {bundle} is damaged "
                 f"({_bundle_exe('pandoc')} is missing); reinstall md2pdf.")
    tools = [os.path.join(bundle, "pandoc"), os.path.join(bundle, "graphviz", "bin")]
    # An empty entry would mean the current directory.
    current = os.environ.get("PATH")
    os.environ["PATH"] = os.pathsep.join(tools + ([current] if current else []))


def bundle_tool(name: str) -> str:
    """Full path of the bundle's pandoc or graphviz program *name*, else *name*."""
    bundle = bundle_dir()
    if bundle is None:
        return name
    for directory in (os.path.join(bundle, "pandoc"), os.path.join(bundle, "graphviz", "bin")):
        path = os.path.join(directory, _bundle_exe(name))
        if os.path.isfile(path):
            return path
    return name


def bundled_weasyprint() -> str | None:
    """The weasyprint of the bundle, or None without a bundle."""
    bundle = bundle_dir()
    if bundle is None:
        return None
    return os.path.join(bundle, "weasyprint", _bundle_exe("weasyprint"))


# The colour emoji font md2pdf carries. Asking the machine for one gives a
# different document on each platform: Debian ships Noto Color Emoji as CBDT
# bitmaps, which weasyprint writes into the PDF as images, while Fedora ships
# Noto-COLRv1.ttf and Windows has Segoe UI Emoji -- COLR fonts, whose layers
# weasyprint does not compose, so it draws only their monochrome base. Pinning
# one font and shipping it is what makes the PDF the same everywhere.
# The reader pandoc is asked for. `emoji` turns `:rocket:` into the character;
# naming the format also pins what had been pandoc's default. The extension
# has existed since pandoc 2.0, and an older pandoc would exit 23 with "The
# extension emoji is not supported for markdown" -- a loud failure, not a
# silent one.
PANDOC_READER = "markdown+emoji"
EMOJI_FONT_FAMILY = "md2pdf Emoji"
EMOJI_FONT_FILE = "NotoColorEmoji.ttf"
# Where the deb and the rpm put it. Not the system font path: md2pdf's copy
# must not compete with the distribution's own.
SYSTEM_EMOJI_FONT = "/usr/share/md2pdf/fonts/" + EMOJI_FONT_FILE


def emoji_font_path() -> str | None:
    """The emoji font to render with, or None when there is none.

    None is a supported state, not an error: the Windows installer lets the
    user decline the font, the file can be deleted from the zip, and a pip
    install or a source checkout never had it. Without it no @font-face is
    emitted, the family does not resolve, and the stack falls through to
    whatever the machine provides -- which is what md2pdf did before.
    """
    bundle = bundle_dir()
    if bundle:
        path = os.path.join(bundle, "fonts", EMOJI_FONT_FILE)
        if os.path.isfile(path):
            return path
    if os.path.isfile(SYSTEM_EMOJI_FONT):
        return SYSTEM_EMOJI_FONT
    return None


def emoji_font_css() -> str:
    """The @font-face rule for the emoji font, or "" when there is none."""
    path = emoji_font_path()
    if not path:
        return ""
    return (f'@font-face {{ font-family: "{EMOJI_FONT_FAMILY}"; '
            f'src: url("{pathlib.Path(path).as_uri()}"); }}\n')


def bundle_font_css() -> str:
    """@font-face rules for the fonts of the bundle ("" without bundle or fonts)."""
    bundle = bundle_dir()
    fonts = os.path.join(bundle, "fonts") if bundle else ""
    if not os.path.isdir(fonts):
        return ""
    rules = []
    for name in sorted(os.listdir(fonts)):
        if not name.startswith("DejaVuSans") or not name.endswith(".ttf"):
            continue
        family = "DejaVu Sans Mono" if name.startswith("DejaVuSansMono") else "DejaVu Sans"
        weight = "bold" if "Bold" in name else "normal"
        style = "italic" if "Oblique" in name else "normal"
        uri = pathlib.Path(fonts, name).as_uri()
        rules.append(
            f'@font-face {{ font-family: "{family}"; font-weight: {weight}; '
            f'font-style: {style}; src: url("{uri}"); }}\n'
        )
    return "".join(rules)


def _venv_script(venv: str, name: str) -> str:
    """Path of a program of a virtual environment."""
    if WINDOWS:
        return os.path.join(venv, "Scripts", name + ".exe")
    return os.path.join(venv, "bin", name)

from dataclasses import dataclass, field

DOT_BLOCK_RE = re.compile(
    r"^```dot(?:[ \t]+([^\n]*?))?[ \t]*\n(.*?)\n```",
    re.MULTILINE | re.DOTALL,
)

# Matches any fenced code block (with or without a language tag)
FENCED_BLOCK_RE = re.compile(
    r"^```(\w*)[ \t]*\n(.*?)\n```",
    re.MULTILINE | re.DOTALL,
)

# Same, but also accepts words after the language tag (block options).
FENCED_INFO_RE = re.compile(
    r"^```(\w*)(?:[ \t]+([^\n]*?))?[ \t]*\n(.*?)\n```",
    re.MULTILINE | re.DOTALL,
)

DOT_ENGINES = ("dot", "neato", "fdp", "sfdp", "circo", "twopi", "osage")
_DOT_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_AUTO_VALUES = {"yes": True, "true": True, "1": True, "no": False, "false": False, "0": False}


@dataclass
class DotOptions:
    """Layout options for one diagram; None means "not set"."""

    engine: str | None = None
    attrs: dict[str, str] = field(default_factory=dict)
    auto: bool | None = None
    page: str | None = None

    def merge(self, other: "DotOptions") -> "DotOptions":
        return DotOptions(
            engine=other.engine if other.engine is not None else self.engine,
            attrs={**self.attrs, **other.attrs},
            auto=other.auto if other.auto is not None else self.auto,
            page=other.page if other.page is not None else self.page,
        )


# Set by --verbose: every layout that was tried is listed on stderr.
VERBOSE = False


def _verbose(message: str) -> None:
    if VERBOSE:
        print(message, file=sys.stderr)


def _warn_block_option(token: str, why: str) -> None:
    print(f"Warning: ignoring dot block option '{token}': {why}", file=sys.stderr)


# --- Block options shared by trees, ASCII art and diagrams --------------------
#
# Words after the language tag of a fenced block, or in a
# `<!-- md2pdf: ... -->` comment on the line before it, choose how that one
# block is rendered. They are md2pdf's own, never graph attributes.
TREE_MODES = ("auto", "graph", "text", "svg", "none")
TREE_DEFAULT_MODE = "auto"
SCALE_MODES = ("fit", "none")
PAGE_ORIENTATIONS = ("portrait", "landscape")
_BLOCK_OPTION_VALUES = {
    "tree": TREE_MODES,
    "art": ("text", "svg", "none"),
    "scale": SCALE_MODES,
    "page": PAGE_ORIENTATIONS,
}


def split_block_options(info: str | None) -> tuple[dict[str, str], list[str]]:
    """Take md2pdf's own KEY=VALUE words out of a block's info string.

    Returns the options found and the remaining words. `page=` is ours only
    with an orientation as value: graphviz has a `page` attribute of its own.
    A known key with an unknown value is dropped with a warning.
    """
    options: dict[str, str] = {}
    rest: list[str] = []
    if not info:
        return options, rest
    try:
        tokens = shlex.split(info)
    except ValueError:
        return options, info.split()
    for tok in tokens:
        key, sep, value = tok.partition("=")
        allowed = _BLOCK_OPTION_VALUES.get(key) if sep else None
        if allowed is None or (key == "page" and value.lower() not in allowed):
            rest.append(tok)
        elif value.lower() in allowed:
            options[key] = value.lower()
        else:
            print(f"Warning: ignoring block option '{tok}': choose from "
                  + ", ".join(allowed), file=sys.stderr)
    return options, rest


_DIRECTIVE_RE = re.compile(r"^[ \t]*<!--\s*md2pdf:\s*(.*?)\s*-->[ \t]*$")
_FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")


def _fence_scan(lines: list[str]):
    """Yield (index, kind) for each line: 'open', 'close', 'code' or 'text'."""
    marker = None
    for i, line in enumerate(lines):
        m = _FENCE_RE.match(line)
        if marker is None:
            if m:
                marker = m.group(1)
                yield i, "open"
            else:
                yield i, "text"
        elif m and m.group(1)[0] == marker[0] and len(m.group(1)) >= len(marker) \
                and not m.group(2).strip():
            marker = None
            yield i, "close"
        else:
            yield i, "code"


def _top_level_openers(text: str) -> set[int]:
    """Character offsets of the lines that open a block.

    A block opened inside another block is content, not a block: CommonMark
    says a closing fence is at least as long as the one that opened it, so the
    lines between the two fences of a ````markdown example are text even when
    they look like a fence of their own. The `FENCED_*_RE` patterns below
    cannot see that, since they match from any opening fence, so every match
    is checked against these offsets before it is treated as a block.
    """
    lines = text.split("\n")
    offsets: set[int] = set()
    position = 0
    for i, kind in _fence_scan(lines):
        if kind == "open":
            offsets.add(position)
        position += len(lines[i]) + 1
    return offsets


def _top_level_matches(pattern: re.Pattern, text: str) -> list[re.Match]:
    """Matches of *pattern* whose opening fence is not inside another block."""
    openers = _top_level_openers(text)
    return [m for m in pattern.finditer(text) if m.start() in openers]


def _sub_top_level(pattern: re.Pattern, repl, text: str) -> str:
    """`pattern.sub(repl, text)`, applied only to blocks and never to content.

    *repl* is called once per block that really opens one, in document order,
    so a caller that pairs it with a queue of replacements stays in step.
    """
    openers = _top_level_openers(text)
    return pattern.sub(lambda m: repl(m) if m.start() in openers else m.group(0), text)


_QUOTE_MARK = r"[ ]{0,3}>[ ]?"
_NESTED_OPEN_RE = re.compile(
    rf"^(?P<quote>(?:{_QUOTE_MARK})*)(?P<indent>[ ]*)(?P<fence>`{{3,}}|~{{3,}})(?P<info>.*)$")
_LIST_ITEM_RE = re.compile(r"[ ]*(?:[-*+]|\d{1,9}[.)])[ \t]")


def _in_list_item(lines: list[str], index: int, quote: str, indent: int) -> bool:
    """Whether the line at *index*, indented by *indent*, belongs to a list item.

    It does when the closest earlier line that is less indented, in the same
    quote, is a list item: an indented fence under a paragraph is part of an
    indented code block, not a block of its own.
    """
    for j in range(index - 1, -1, -1):
        line = lines[j]
        if not line.strip():
            continue
        if quote:
            m = re.match(rf"^(?:{_QUOTE_MARK}){{{quote.count('>')}}}", line)
            if not m:
                return False
            line = line[m.end():]
            if not line.strip():
                continue
        if len(line) - len(line.lstrip(" ")) < indent:
            return bool(_LIST_ITEM_RE.match(line))
    return False


def preprocess_nested_blocks(text: str, render) -> str:
    """Render the fenced blocks inside list items and block quotes.

    The passes that turn a block into an image look for a fence at the start
    of a line. A block in a list item or after a `> ` has its fence indented
    or prefixed, so it was never seen. Each such block is taken out of its
    container, given to *render* as a block of its own, and the result is put
    back behind the container's prefix. *render* maps the text of a block to
    the text that replaces it; a block it returns unchanged is left as it was.
    """
    lines = text.split("\n")
    kinds = dict(_fence_scan(lines))
    out: list[str] = []
    i = 0
    while i < len(lines):
        m = _NESTED_OPEN_RE.match(lines[i]) if kinds[i] == "text" else None
        prefix = (m.group("quote") + m.group("indent")) if m else ""
        if not m or not prefix or (
                not m.group("quote") and not _in_list_item(lines, i, "", len(prefix))):
            out.append(lines[i])
            i += 1
            continue
        if m.group("quote") and m.group("indent") and not _in_list_item(
                lines, i, m.group("quote"), len(m.group("indent"))):
            out.append(lines[i])
            i += 1
            continue
        quote, indent, fence = m.group("quote"), m.group("indent"), m.group("fence")
        if fence[0] == "`" and "`" in m.group("info"):      # inline code, not a fence
            out.append(lines[i])
            i += 1
            continue
        depth = quote.count(">")
        quote_re = re.compile(rf"^(?:{_QUOTE_MARK}){{{depth}}}") if depth else None
        body: list[str] = []
        end = None
        for j in range(i + 1, len(lines)):
            line = lines[j]
            if quote_re:
                qm = quote_re.match(line)
                if not qm:
                    break
                line = line[qm.end():]
            elif not line.strip():
                body.append("")
                continue
            stripped = line[len(indent):] if line.startswith(indent) else line.lstrip(" ")
            close = re.match(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$", stripped)
            if close and close.group(1)[0] == fence[0] and len(close.group(1)) >= len(fence):
                end = j
                break
            body.append(stripped)
        if end is None:
            out.append(lines[i])
            i += 1
            continue
        block = "\n".join([fence + m.group("info")] + body + [fence])
        rendered = render(block)
        if rendered == block:
            out.extend(lines[i:end + 1])
        else:
            for row in rendered.rstrip("\n").split("\n"):
                out.append((prefix + row) if row.strip() else prefix.rstrip())
        i = end + 1
    return "\n".join(out)


def apply_block_directives(text: str) -> str:
    """Move `<!-- md2pdf: KEY=VALUE ... -->` onto the fenced block that follows.

    The comment form does the same as words after the language tag, and is
    invisible where the Markdown is shown as is. Only blank lines may separate
    it from the block. A comment inside a code block is left alone.
    """
    if "md2pdf:" not in text:
        return text
    lines = text.split("\n")
    kinds = dict(_fence_scan(lines))
    drop = set()
    for i, line in enumerate(lines):
        m = _DIRECTIVE_RE.match(line) if kinds[i] == "text" else None
        if not m:
            continue
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j < len(lines) and kinds[j] == "open" and lines[j].startswith("```") \
                and not lines[j].startswith("````"):
            _verbose(f"Block options from the comment at line {i + 1} given to the "
                     f"block at line {j + 1}: {m.group(1)}")
            lines[j] = lines[j].rstrip() + " " + m.group(1)
            drop.add(i)
        else:
            print("Warning: 'md2pdf:' comment not followed by a ``` block, "
                  f"ignored: {line.strip()}", file=sys.stderr)
    return "\n".join(line for i, line in enumerate(lines) if i not in drop)


def strip_block_options(text: str) -> str:
    """Drop md2pdf's words from the blocks no pass consumed, before pandoc."""
    lines = text.split("\n")
    for i, kind in _fence_scan(lines):
        if kind != "open" or not lines[i].startswith("```") or " " not in lines[i].strip():
            continue
        m = re.match(r"^(```+\w*)[ \t]+(.*)$", lines[i])
        if not m:
            continue
        options, rest = split_block_options(m.group(2))
        if options:
            print("Warning: block option(s) "
                  + " ".join(f"{k}={v}" for k, v in options.items())
                  + " ignored: the block is neither a diagram, a tree nor ASCII art",
                  file=sys.stderr)
            lines[i] = " ".join([m.group(1)] + [shlex.quote(r) for r in rest])
    return "\n".join(lines)


def parse_block_options(info: str | None) -> DotOptions:
    """Parse the words after ```dot on a block's opening line."""
    opts = DotOptions()
    if not info:
        return opts
    try:
        tokens = shlex.split(info)
    except ValueError as exc:
        _warn_block_option(info, str(exc))
        return opts
    for tok in tokens:
        key, sep, value = tok.partition("=")
        if key == "page" and value.lower() in PAGE_ORIENTATIONS:
            opts.page = value.lower()
        elif key in ("tree", "art", "scale"):
            _warn_block_option(tok, "not a diagram option")
        elif not sep:
            _warn_block_option(tok, "expected KEY=VALUE")
        elif not _DOT_KEY_RE.match(key):
            _warn_block_option(tok, "invalid key")
        elif key == "engine":
            if value in DOT_ENGINES:
                opts.engine = value
            else:
                _warn_block_option(tok, "unknown engine, choose from " + ", ".join(DOT_ENGINES))
        elif key == "auto":
            if value.lower() in _AUTO_VALUES:
                opts.auto = _AUTO_VALUES[value.lower()]
            else:
                _warn_block_option(tok, "expected yes or no")
        else:
            opts.attrs[key] = value
    return opts


def apply_graph_attrs(dot_source: str, attrs: dict[str, str]) -> str:
    """Force graph attributes: the last assignment in a graph wins, so append
    them just before the final closing brace."""
    end = dot_source.rfind("}")
    if not attrs or end < 0:
        return dot_source
    escaped = {k: v.replace('"', '\\"') for k, v in attrs.items()}
    lines = "".join(f'  {k}="{v}";\n' for k, v in escaped.items())
    return dot_source[:end] + "\n" + lines + dot_source[end:]


_IMG_TAG_RE = re.compile(r"<img\b([^>]*)>", re.IGNORECASE)
_SRC_ATTR_RE = re.compile(r'\bsrc=["\']([^"\']+)["\']', re.IGNORECASE)

CSS_TEMPLATE = """\
body {
  font-family: DejaVu Sans, "md2pdf Emoji", Helvetica, Arial, sans-serif;
  font-size: 11pt;
  line-height: 1.5;
  color: #222;
}
h1 { font-size: 20pt; border-bottom: 1px solid #ccc; padding-bottom: 4px; }
h2 { font-size: 16pt; border-bottom: 1px solid #eee; }
h3 { font-size: 13pt; }
pre, code {
  font-family: DejaVu Sans Mono, "md2pdf Emoji", Courier, monospace;
  font-size: 9pt;
  background: #f4f4f4;
  padding: 2px 4px;
  border-radius: 3px;
}
pre code { padding: 0; background: none; border-radius: 0; }
pre { padding: 8px; white-space: pre-wrap; word-wrap: break-word; }
blockquote {
  border-left: 3px solid #aaa;
  margin-left: 0;
  padding-left: 12px;
  color: #555;
}
table { border-collapse: collapse; width: 100%; }
th, td { border: 1px solid #ccc; padding: 4px 8px; word-wrap: break-word; }
/* A long word of a table cell is cut into pieces by TABLE_FILTER_LUA; the line
   may break between two inline-blocks, which adds no character to the text. */
.md2pdf-long > span { display: inline-block; }
a .md2pdf-long > span { text-decoration: underline; }
del .md2pdf-long > span { text-decoration: line-through; }
/* A table row never splits across two pages: otherwise weasyprint cuts the
   row and its cells end up orphaned at the top of the next page. */
tr { break-inside: avoid; page-break-inside: avoid; }
thead { display: table-header-group; }
th { background: #eee; }
img { max-width: 100%; height: auto; }
.dot-diagram { text-align: center; margin: 16px 0; }
.dot-diagram img { max-height: 257mm; }
/* A block asked for with page=landscape gets pages of its own, turned. */
/* break-after is needed: weasyprint does not leave a named page by itself. */
.md2pdf-landscape { page: md2pdf-landscape; break-before: page; break-after: page; }
.md2pdf-landscape .dot-diagram img { max-height: 170mm; }
span.math.display { display: block; position: relative; text-align: center; margin: 0.6em 0; }
span.math-tag { position: absolute; right: 0; top: 50%; transform: translateY(-50%); }
code.math-source { white-space: pre-wrap; }
nav#TOC, nav[role="doc-toc"] {
  border: 1px solid #ddd;
  background: #fafafa;
  padding: 12px 20px;
  margin-bottom: 24px;
}
nav#TOC > p, nav[role="doc-toc"] > p { font-weight: bold; margin-top: 0; }
nav#TOC ul, nav[role="doc-toc"] ul { list-style: none; padding-left: 0; margin: 0.1em 0; }
nav#TOC ul ul, nav[role="doc-toc"] ul ul { padding-left: 1.2em; }
nav#TOC a, nav[role="doc-toc"] a { text-decoration: none; color: #1a5fb4; }
/* The number --number-sections puts in front of each entry is inline text
   followed by a space, so it needs no rule; only its weight is set apart. */
span.header-section-number, span.toc-section-number { font-weight: bold; }
a { color: #1a5fb4; }
/* Task lists (`- [ ]` / `- [x]`): pandoc emits a real `<input type="checkbox">`,
   and the pandoc stylesheet that rules such a box is dropped with the rest of
   $styles.html()$ (see HTML_TEMPLATE). WeasyPrint's UA sheet then paints a
   checked box as a black square with no tick, and forces the input to
   display:block, which pushes the label onto the next line. Draw both states
   from the same box so they stay a pair, hang it in the marker gutter (as
   pandoc's own stylesheet does) and keep it on the text line. */
ul.task-list, ul.contains-task-list { list-style: none; }
ul.task-list input[type="checkbox"], ul.contains-task-list input[type="checkbox"] {
  appearance: none; -webkit-appearance: none;
  display: inline-block; box-sizing: border-box;
  width: 0.85em; height: 0.85em; margin: 0 0.5em 0 -1.35em;
  border: 1px solid #555; border-radius: 2px; background: #fff;
  vertical-align: -0.12em; position: relative;
}
/* Cancel the UA sheet's `[checked]::before { background: black }`. */
ul.task-list input[type="checkbox"][checked]::before,
ul.contains-task-list input[type="checkbox"][checked]::before {
  content: none; display: none; background: none; height: auto;
}
/* The tick: one rotated corner drawn with two borders. */
ul.task-list input[type="checkbox"][checked]::after,
ul.contains-task-list input[type="checkbox"][checked]::after {
  content: ""; position: absolute;
  left: 0.26em; top: 0.07em; width: 0.17em; height: 0.36em;
  border: solid #111; border-width: 0 0.13em 0.13em 0;
  transform: rotate(45deg);
}
@page { margin: 2cm; }
@page md2pdf-landscape { size: A4 landscape; }
"""

# Page numbering lives in a separate constant so --no-page-numbers can simply
# drop it. WeasyPrint resolves counter(page)/counter(pages) inside @page margin
# boxes; wkhtmltopdf ignores them entirely (it has its own --footer-* options),
# so the footer silently disappears on that engine -- warned about in convert().
PAGE_NUMBER_CSS = """\

/* --- page numbering ------------------------------------------------------ */
@page {
  @bottom-right {
    content: "page " counter(page) " / " counter(pages);
    font-family: DejaVu Sans, "md2pdf Emoji", Helvetica, Arial, sans-serif;
    font-size: 9pt;
    color: #666;
  }
}
/* The running head repeats the document title, set from the first <h1>. */
h1 { string-set: doctitle content(); }
@page {
  @top-left {
    content: string(doctitle);
    font-family: DejaVu Sans, "md2pdf Emoji", Helvetica, Arial, sans-serif;
    font-size: 8pt;
    color: #999;
  }
}
/* Title/TOC page: no running head, no folio. */
@page :first {
  @top-left { content: none; }
  @bottom-right { content: none; }
}
"""

# The table of contents md2pdf prints from --toc is a flat list of coloured
# links: it says what the document holds but not where, so the reader still has
# to page through to find a section. This constant turns it into the table of
# contents of a printed report -- a dotted leader running to a right-aligned
# page number. The two rules that matter:
#
#   * `display: block` on the link, so the leader reaches the right edge of the
#     entry's box instead of stopping after the text;
#   * `target-counter(attr(href), page)`, which WeasyPrint resolves against the
#     heading the link points at, so the number is right without a second pass.
#
# Kept out of CSS_TEMPLATE so --toc-leaders off (the default) leaves the output
# of every existing document byte-for-byte unchanged.
TOC_LEADERS_CSS = """\

/* --- table of contents: leaders and page numbers ------------------------- */
nav#TOC ul, nav[role="doc-toc"] ul { padding-left: 0; margin: 0.1em 0; }
nav#TOC ul ul, nav[role="doc-toc"] ul ul { padding-left: 1.4em; }
nav#TOC li, nav[role="doc-toc"] li { margin: 0.15em 0; }
nav#TOC li > a, nav[role="doc-toc"] li > a { display: block; }
nav#TOC a::after, nav[role="doc-toc"] a::after {
  content: leader(".") target-counter(attr(href), page);
}
"""

# Give the table of contents pages of its own, as a report does, so that the
# body starts on a fresh page. `break-before` is skipped on the first element of
# the document: WeasyPrint would otherwise emit a blank page in front of a
# document whose table of contents is all there is.
TOC_PAGE_CSS = """\

/* --- table of contents on its own pages ---------------------------------- */
nav#TOC, nav[role="doc-toc"] { break-before: page; break-after: page; }
body > nav#TOC:first-child, body > nav[role="doc-toc"]:first-child { break-before: auto; }
"""

# A table whose cells hold long unbreakable words (a path, a URL, an
# identifier, inline code) cannot shrink below the width of those words: the
# table grows past the right margin and its last columns are cut off. This
# pandoc Lua filter runs on every table:
#
#   * it estimates, per column, the width of the widest word, and compares the
#     sum with what a portrait page holds. A table that fits is left alone;
#   * otherwise it looks for the widest word width every column can afford
#     (columns of short words keep them whole) and cuts the words above it
#     into pieces no wider than that: after each separator (`/`, `_`, `.`...)
#     and, for a piece still too wide, wherever needed. Header cells are
#     preserved: the words of the other cells are cut first, down to the
#     smallest piece, and header words only when that is not enough. A piece is an
#     inline-block: the line may break between two of them, and nothing is
#     added to the text, so copying a path out of the PDF gives the path;
#   * it drops the column widths pandoc derives from the dashes of the
#     separator line when they are all equal, i.e. when the author did not
#     choose them: the columns are then sized from their content.
#
# Widths are in em of the body font, estimated per character class for DejaVu
# Sans; TABLE_WIDTH_EM is the text width of an A4 portrait page (170 mm at
# 11 pt), TABLE_COLUMN_EM the padding and border of one column.
TABLE_WIDTH_EM = 43.8
TABLE_COLUMN_EM = 1.2
TABLE_MIN_PIECE_EM = 2.0
TABLE_FILTER_LUA = r"""
local WIDTH = %(width)s
local COLUMN = %(column)s
local MIN_PIECE = %(min_piece)s
local CODE_CHAR = 0.5      -- 9pt monospace, in em of the 11pt body
local CODE_EXTRA = 0.6     -- padding of an inline code
local HEAD_FACTOR = 1.12   -- header cells are bold
local HEAD_TOLERANCE = 1.05
local ESCAPES = {['&'] = '&amp;', ['<'] = '&lt;', ['>'] = '&gt;', ['"'] = '&quot;'}
local SEPARATORS = '/\\_.,:;=&?#|+-'
local THIN = "ilj.,:;'|!"
local NARROW = "tfrIJ/\\()[]{}-"

-- Advance of a character in em, rounded up from the DejaVu Sans metrics.
-- A pictograph advances about one em, where the 0.65 below is an accented
-- Latin letter: using that for an emoji let a row overflow the page with
-- nothing in the markup to show for it. The pieces of one emoji are charged
-- once -- a variation selector, a skin-tone modifier and a zero-width joiner
-- advance nothing, and the base a joiner pulls in belongs to the glyph
-- already measured. Over-measuring is not harmless either: a cell declared
-- too wide gets its words cut, and a cut between a hand and its skin tone
-- draws them as two glyphs.
-- Measured on the fonts md2pdf ships: Noto Color Emoji advances 1.245 em for
-- U+1F680 and for a lone regional indicator, and DejaVu Sans 0.838 em for
-- U+2713 and 0.896 for U+2605. The two indicators of a flag form one glyph,
-- so a flag is one emoji wide and each indicator is charged half.
local EMOJI_EM = 1.25
local DINGBAT_EM = 0.85
local FLAG_HALF_EM = 0.62
local CODE_EMOJI = 1.02     -- an emoji in 9pt code, in em of the 11pt body

local function code_point(ch)
  if #ch < 2 then return nil end
  return utf8.codepoint(ch)
end

local function zero_width(cp)
  return cp == 0xFE0E or cp == 0xFE0F or cp == 0x200D
      or (cp >= 0x1F3FB and cp <= 0x1F3FF)
end

local function char_width(ch, code)
  if code then return CODE_CHAR end
  if #ch > 1 then return 0.65 end
  if THIN:find(ch, 1, true) then return 0.3 end
  if NARROW:find(ch, 1, true) then return 0.42 end
  if ch == 'm' or ch == 'w' or ch == 'M' or ch == 'W' or ch == '@' then return 0.97 end
  if ch == '_' then return 0.5 end
  if ch:match('%%u') then return 0.72 end
  if ch:match('%%l') then return 0.61 end
  return 0.66
end

-- The em each character of `list` advances, the pieces of one emoji counted
-- once. Returned as an array so that a caller never has to measure a
-- character without its neighbours.
local function char_widths(list, code)
  local out = {}
  local joined = false
  for i, ch in ipairs(list) do
    local cp = code_point(ch)
    if cp and cp == 0x200D then
      out[i], joined = 0, true
    elseif joined then
      out[i], joined = 0, false
    elseif cp and zero_width(cp) then
      out[i] = 0
    elseif cp and cp >= 0x1F300 then
      out[i] = code and CODE_EMOJI or EMOJI_EM
    elseif cp and cp >= 0x1F1E6 and cp <= 0x1F1FF then
      out[i] = code and CODE_EMOJI / 2 or FLAG_HALF_EM
    elseif cp and ((cp >= 0x2600 and cp <= 0x27BF) or (cp >= 0x2B00 and cp <= 0x2BFF)) then
      out[i] = code and CODE_CHAR or DINGBAT_EM
    else
      out[i] = char_width(ch, code)
    end
  end
  return out
end


local function chars(s)
  local out = {}
  for _, cp in utf8.codes(s) do out[#out + 1] = utf8.char(cp) end
  return out
end

local function word_width(s, code)
  local w = code and CODE_EXTRA or 0
  for _, each in ipairs(char_widths(chars(s), code)) do w = w + each end
  return w
end

-- Cut a word into pieces no wider than cap, preferably after separators.
local function pieces(s, code, cap)
  local out, cur, cur_w, only_seps = {}, '', 0, true
  local list = chars(s)
  local widths = char_widths(list, code)
  for i, ch in ipairs(list) do
    local w = widths[i]
    -- Never cut where the next character advances nothing: it belongs to this
    -- glyph, and a cut between a hand and its skin tone draws two glyphs.
    local glued = widths[i + 1] == 0
    if cur ~= '' and cur_w + w > cap and not glued then
      out[#out + 1] = cur
      cur, cur_w, only_seps = '', 0, true
    end
    cur, cur_w = cur .. ch, cur_w + w
    local is_sep = SEPARATORS:find(ch, 1, true) ~= nil
    if not is_sep then only_seps = false end
    local nxt = list[i + 1]
    if is_sep and not only_seps and nxt and not SEPARATORS:find(nxt, 1, true) then
      out[#out + 1] = cur
      cur, cur_w, only_seps = '', 0, true
    end
  end
  if cur ~= '' then out[#out + 1] = cur end
  return out
end

local function html(s, code, cap)
  local spans = {}
  for _, piece in ipairs(pieces(s, code, cap)) do
    spans[#spans + 1] = '<span>' .. piece:gsub('[&<>"]', ESCAPES) .. '</span>'
  end
  return table.concat(spans)
end

-- Every cell of the table with its column (row spans are not followed).
local function each_cell(tbl, fn)
  local function rows(list, head)
    for _, row in ipairs(list) do
      local col = 1
      for _, cell in ipairs(row.cells) do
        fn(cell, col, head)
        col = col + cell.col_span
      end
    end
  end
  rows(tbl.head.rows, true)
  for _, body in ipairs(tbl.bodies) do
    rows(body.head, true)
    rows(body.body, false)
  end
  rows(tbl.foot.rows, false)
end

function Table(tbl)
  local columns = #tbl.colspecs

  local first, chosen = nil, false
  for _, spec in ipairs(tbl.colspecs) do
    local width = spec[2]
    if width then
      if first == nil then first = width end
      if math.abs(width - first) > 1e-6 then chosen = true end
    end
  end
  if not chosen then
    for i, spec in ipairs(tbl.colspecs) do
      tbl.colspecs[i] = {spec[1], nil}
    end
  end

  -- Widest word of each column, in its header cells and in the others.
  local head_w, body_w = {}, {}
  for i = 1, columns do head_w[i], body_w[i] = 0, 0 end
  each_cell(tbl, function(cell, col, head)
    if col > columns then return end
    local widest = head and head_w or body_w
    local factor = head and HEAD_FACTOR or 1
    local function see(text, code)
      local w = word_width(text, code) * factor
      if w > widest[col] then widest[col] = w end
    end
    pandoc.Div(cell.contents):walk({
      Str = function(el) see(el.text, false) end,
      Code = function(el) see(el.text, true) end,
    })
  end)

  -- Width the table needs when header words are cut at head_cap and the
  -- other words at body_cap: a column is as wide as its widest piece.
  local room = WIDTH - columns * COLUMN
  local function needed(head_cap, body_cap)
    local sum = 0
    for i = 1, columns do
      sum = sum + math.max(math.min(head_w[i], head_cap), math.min(body_w[i], body_cap))
    end
    return sum
  end
  local head_cap, body_cap = 0, 0
  for i = 1, columns do
    head_cap = math.max(head_cap, head_w[i])
    body_cap = math.max(body_cap, body_w[i])
  end
  if needed(head_cap, body_cap) <= room then return tbl end
  -- Ordinary cells first: the headers are cut only when that is not enough.
  while body_cap > MIN_PIECE and needed(head_cap, body_cap) > room do
    body_cap = body_cap - 0.25
  end
  -- The character widths are rounded up: a table estimated a little too wide
  -- still fits, and its headers are better left whole.
  while head_cap > MIN_PIECE and needed(head_cap, body_cap) > room * HEAD_TOLERANCE do
    head_cap = head_cap - 0.25
  end

  each_cell(tbl, function(cell, col, head)
    local limit
    if head then
      limit = head_cap / HEAD_FACTOR
    else
      -- A word no wider than the header of its column costs nothing.
      limit = math.max(body_cap, math.min(head_w[col] or 0, head_cap))
    end
    cell.contents = pandoc.Div(cell.contents):walk({
      Str = function(el)
        if word_width(el.text, false) > limit then
          return pandoc.RawInline('html',
            '<span class="md2pdf-long">' .. html(el.text, false, limit) .. '</span>')
        end
      end,
      Code = function(el)
        if word_width(el.text, true) > limit then
          local classes = {'md2pdf-long'}
          for _, c in ipairs(el.classes) do classes[#classes + 1] = c end
          return pandoc.RawInline('html',
            '<code class="' .. table.concat(classes, ' ') .. '">'
            .. html(el.text, true, limit - CODE_EXTRA) .. '</code>')
        end
      end,
    }).content
  end)
  return tbl
end
""" % {"width": TABLE_WIDTH_EM, "column": TABLE_COLUMN_EM, "min_piece": TABLE_MIN_PIECE_EM}

# --link-base: a relative link to an existing file of a declared repository
# becomes the URL the file is published at, the repository's tree kept. A
# Markdown file is published as its PDF, so `spec.md#bus` becomes
# `URL/spec.pdf#nameddest=bus` (the open parameter Acrobat, pdf.js and Chrome
# read; WeasyPrint makes a named destination of every id). Any other link --
# a URL, an absolute path, an anchor, a missing file, a file of no declared
# repository -- is left as written. Working on pandoc's AST keeps code blocks
# out of reach. In a git repository, only what git tracks is published: a
# Markdown file links to its PDF when the PDF is tracked, to itself when only
# the Markdown file is, and keeps its link when neither is; any other file is
# rewritten only if tracked. Outside git, a file present on disk is enough.
# The rules are filled in by link_filter_lua(); paths are '/'-separated, a
# Windows drive letter in lower case.
LINK_FILTER_LUA = r"""
local DOC_DIR = @DOC_DIR@
local RULES = @RULES@
local VERBOSE = @VERBOSE@
local WINDOWS = @WINDOWS@

local function decode(s)
  return (s:gsub('%%(%x%x)', function(h) return string.char(tonumber(h, 16)) end))
end

-- Everything but RFC 3986's pchar is escaped in a path segment.
local function encode_segment(s)
  return (s:gsub("[^%w%-%._~!%$&'%(%)%*%+,;=:@]", function(c)
    return string.format('%%%02X', c:byte())
  end))
end

-- An absolute path with '.' and '..' resolved.
local function normalize(path)
  if WINDOWS then path = path:gsub('\\', '/') end
  local lead = path:sub(1, 1) == '/' and '/' or ''
  local parts = {}
  for seg in path:gmatch('[^/]+') do
    if seg == '..' then
      if #parts > 0 and not (#parts == 1 and parts[1]:match('^%a:$')) then
        table.remove(parts)
      end
    elseif seg ~= '.' then
      table.insert(parts, seg)
    end
  end
  if parts[1] and parts[1]:match('^%a:$') then parts[1] = parts[1]:lower() end
  return lead .. table.concat(parts, '/')
end

-- Whether *path* names an entry of its directory: a file or a directory.
local listed = {}
local function exists(path)
  local parent, name = path:match('^(.*)/([^/]+)$')
  if not parent then return false end
  if parent == '' or parent:match('^%a:$') then parent = parent .. '/' end
  if listed[parent] == nil then
    local ok, entries = pcall(pandoc.system.list_directory, parent)
    listed[parent] = {}
    if ok then
      for _, entry in ipairs(entries) do listed[parent][entry] = true end
    end
  end
  return listed[parent][name] == true
end

function Link(el)
  local target = el.target
  if target == '' or target:match('^[#/\\]') or target:match('^%a[%w+.-]*:') then
    return nil
  end
  local path, rest = target:match('^([^?#]*)(.*)$')
  local query, fragment = rest:match('^(%?[^#]*)(.*)$')
  if not query then query, fragment = '', rest end
  local file = normalize(DOC_DIR .. '/' .. decode(path))
  if not exists(file) then return nil end
  local rule
  for _, candidate in ipairs(RULES) do
    local root = candidate.root
    if file:sub(1, #root + 1) == root .. '/' and (not rule or #root > #rule.root) then
      rule = candidate
    end
  end
  if not rule then return nil end
  local relative = file:sub(#rule.root + 2)
  local tracked = rule.tracked
  local markdown = false
  for _, ext in ipairs({'.md', '.markdown'}) do
    if relative:lower():sub(-#ext) == ext then
      local pdf = relative:sub(1, -#ext - 1) .. '.pdf'
      if not tracked or tracked[pdf] then
        relative, markdown = pdf, true
      end
      break
    end
  end
  if tracked and not markdown and not tracked[relative] then return nil end
  local segments = {}
  for seg in relative:gmatch('[^/]+') do table.insert(segments, encode_segment(seg)) end
  local url = rule.url .. '/' .. table.concat(segments, '/') .. query
  if fragment ~= '' then
    url = url .. (markdown and '#nameddest=' .. fragment:sub(2) or fragment)
  end
  if el.title == '' then el.title = file:match('[^/]*$') end
  if VERBOSE then io.stderr:write('Link: ' .. target .. ' -> ' .. url .. '\n') end
  el.target = url
  return el
end
"""


def _lua_string(text: str) -> str:
    """*text* as a Lua string literal; any byte but a plain one is escaped."""
    plain = set(b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/._-:~ ")
    return '"' + "".join(chr(b) if b in plain else f"\\{b:03d}"
                         for b in text.encode("utf-8")) + '"'


def _filter_path(path: str) -> str:
    """*path* as the link filter compares it: '/'-separated, drive in lower case."""
    if WINDOWS:
        path = path.replace("\\", "/")
        if re.match(r"[A-Za-z]:", path):
            path = path[0].lower() + path[1:]
    return path if path == "/" else path.rstrip("/")


def tracked_files(root: str) -> set[str] | None:
    """The paths, relative to *root*, that git tracks under it, with every
    directory holding one; None when *root* is not in a git work tree.

    Tracked means in the index: a file added but not yet committed counts.
    """
    try:
        if _git(root, "rev-parse", "--is-inside-work-tree",
                check=False).strip() != "true":
            return None
        listing = _git(root, "ls-files", "-z", check=False)
    except HistoryError:
        return None
    paths = set()
    for path in filter(None, listing.split("\0")):
        paths.add(path)
        while "/" in path:
            path = path.rsplit("/", 1)[0]
            paths.add(path)
    return paths


def _lua_rule(root: str, url: str) -> str:
    tracked = tracked_files(root)
    entries = "" if tracked is None else ", tracked = {" + ", ".join(
        f"[{_lua_string(path)}] = true" for path in sorted(tracked)) + "}"
    return f"{{root = {_lua_string(_filter_path(root))}, url = {_lua_string(url)}{entries}}}"


def link_filter_lua(doc_dir: str, rules) -> str:
    """The link filter for a document of *doc_dir*, given (root, url) *rules*."""
    table = "{" + ", ".join(_lua_rule(root, url) for root, url in rules) + "}"
    return (LINK_FILTER_LUA
            .replace("@DOC_DIR@", _lua_string(_filter_path(os.path.realpath(doc_dir))))
            .replace("@RULES@", table)
            .replace("@VERBOSE@", "true" if VERBOSE else "false")
            .replace("@WINDOWS@", "true" if WINDOWS else "false"))


# Pandoc's built-in HTML template unconditionally embeds its own default
# stylesheet (via $styles.html()$) alongside our --css. That default
# stylesheet uses modern CSS (gap, user-select, overflow-x on flex columns)
# that WeasyPrint doesn't support, producing harmless but noisy "unknown
# property" warnings on every run. Since CSS_TEMPLATE above already covers
# all the styling we need, use a trimmed copy of pandoc's html5 template
# with the $styles.html()$ block removed instead of suppressing warnings.
HTML_TEMPLATE = """\
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml" lang="$lang$" xml:lang="$lang$"$if(dir)$ dir="$dir$"$endif$>
<head>
  <meta charset="utf-8" />
  <meta name="generator" content="pandoc" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes" />
$for(author-meta)$
  <meta name="author" content="$author-meta$" />
$endfor$
$if(date-meta)$
  <meta name="dcterms.date" content="$date-meta$" />
$endif$
$if(keywords)$
  <meta name="keywords" content="$for(keywords)$$keywords$$sep$, $endfor$" />
$endif$
$if(description-meta)$
  <meta name="description" content="$description-meta$" />
$endif$
  <title>$if(title-prefix)$$title-prefix$ – $endif$$pagetitle$</title>
$for(css)$
  <link rel="stylesheet" href="$css$" />
$endfor$
$for(header-includes)$
  $header-includes$
$endfor$
$if(math)$
$if(mathjax)$
  <script src="https://polyfill.io/v3/polyfill.min.js?features=es6"></script>
$endif$
  $math$
$endif$
</head>
<body>
$for(include-before)$
$include-before$
$endfor$
$if(md2pdf-title-block)$
<header id="title-block-header">
<h1 class="title">$title$</h1>
$if(subtitle)$
<p class="subtitle">$subtitle$</p>
$endif$
$for(author)$
<p class="author">$author$</p>
$endfor$
$if(date)$
<p class="date">$date$</p>
$endif$
$if(abstract)$
<div class="abstract">
<div class="abstract-title">$abstract-title$</div>
$abstract$
</div>
$endif$
</header>
$endif$
$if(toc)$
<nav id="$idprefix$TOC" role="doc-toc">
$if(toc-title)$
<h2 id="$idprefix$toc-title">$toc-title$</h2>
$endif$
$table-of-contents$
</nav>
$endif$
$body$
$for(include-after)$
$include-after$
$endfor$
</body>
</html>
"""


def is_tree_content(text: str) -> bool:
    """Return True if the text looks like an ASCII directory/hierarchy tree."""
    return any("├──" in line or "└──" in line for line in text.split("\n"))


# A name and the comment that follows it on a tree line: two spaces or more,
# or a `#`, separate them ("docs/   design notes", "main.c # entry point").
_TREE_COMMENT_RE = re.compile(r"\s{2,}#?\s*|\s+#\s+")
_TREE_BRANCHES = ("├── ", "└── ", "├─ ", "└─ ")
# Font size of the node labels below, used to tell whether a rendered tree
# can still be read once it is shrunk to the page.
TREE_NODE_FONT_PT = 10
TREE_MIN_GRAPH_FONT_PT = 6.0
# Text form: a tree fitted under this size is reported, with the ways out.
TREE_MIN_TEXT_FONT_PT = 6.0


def parse_tree_lines(text: str) -> list[tuple[int, str, str]]:
    """The entries of an ASCII tree as (depth, name, comment).

    Lines that only continue the drawing (a lone `│`) are spacing, not entries.
    """
    entries = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        remaining = line
        depth = 0

        # Consume indentation units: "│   " or "    " (4 chars each)
        while remaining.startswith("│   ") or remaining.startswith("    "):
            remaining = remaining[4:]
            depth += 1

        # Consume branch indicator (├── or └──, possibly single-dash variant)
        for branch in _TREE_BRANCHES:
            if remaining.startswith(branch):
                remaining = remaining[len(branch):]
                depth += 1
                break

        label = remaining.strip()
        if not label or not label.strip("│ \t"):
            continue
        parts = _TREE_COMMENT_RE.split(label, maxsplit=1)
        name = parts[0].strip()
        comment = parts[1].strip() if len(parts) > 1 else ""
        entries.append((depth, name or label, comment if name else ""))
    return entries


def _tree_dot_label(name: str, comment: str) -> str:
    if not comment:
        escaped = name.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return (f"<{html.escape(name)}<BR/>"
            f'<FONT POINT-SIZE="8" COLOR="#555555">{html.escape(comment)}</FONT>>')


def parse_tree_to_dot(text: str) -> str:
    """Convert an ASCII directory/hierarchy tree to a Graphviz DOT source string."""
    nodes: list[tuple[str, str, str, bool]] = []   # (id, name, comment, is_dir)
    edges: list[tuple[str, str]] = []
    stack: list[tuple[int, str]] = []               # (depth, node_id)

    for depth, name, comment in parse_tree_lines(text):
        node_id = f"n{len(nodes) + 1}"
        nodes.append((node_id, name, comment, name.endswith("/")))

        while stack and stack[-1][0] >= depth:
            stack.pop()
        if stack:
            edges.append((stack[-1][1], node_id))
        stack.append((depth, node_id))

    if not nodes:
        return ""

    dot_lines = [
        "digraph tree {",
        '  rankdir=TB;',
        f'  node [fontname="DejaVu Sans", fontsize={TREE_NODE_FONT_PT}];',
        '  edge [arrowsize=0.6, color="#555555"];',
    ]
    for nid, name, comment, is_dir in nodes:
        label = _tree_dot_label(name, comment)
        if is_dir:
            dot_lines.append(
                f'  {nid} [label={label}, shape=folder,'
                ' style=filled, fillcolor="#cce5ff", color="#336699"];'
            )
        else:
            dot_lines.append(
                f'  {nid} [label={label}, shape=box,'
                ' style=filled, fillcolor="#f5f5f5", color="#888888"];'
            )
    for src, dst in edges:
        dot_lines.append(f"  {src} -> {dst};")
    dot_lines.append("}")
    return "\n".join(dot_lines)


def dot_available():
    return shutil.which(bundle_tool("dot")) is not None


# --- Rendering cache ----------------------------------------------------------
#
# Diagrams and formulas are the expensive part of a conversion, and the same
# ones come back: a document rebuilt after a prose edit has the same diagrams
# in it. Each rendered image is kept on disk, keyed by everything that can
# change what the renderer draws -- the source, the options, and the version of
# the renderer -- so a stale entry can never be read as a fresh one.
#
# On disk rather than in memory: a conversion is one short-lived process, so
# only a cache that outlives it is worth writing.

CACHE_ENV = "MD2PDF_CACHE"
CACHE_DIR_ENV = "MD2PDF_CACHE_DIR"
CACHE_AGE_ENV = "MD2PDF_CACHE_MAX_AGE"
DOT_VERSION_TIMEOUT = 10
# Bumped when _mathjax_img changes what it emits: a cached snippet is
# only reusable while the HTML around it is the same.
MATHJAX_SVG_VERSION = "1"
# An entry nobody reused for this long is swept: a cache is a convenience, not
# an archive, and 8 h covers a working day of rebuilding the same document.
CACHE_MAX_AGE = 8 * 3600
_OFF = ("0", "off", "no", "false", "none", "disabled")
_cache_ok: list = []  # [True/False, the setting that decided it]
_cache_age: list = []  # [float], the useful life of an entry, in seconds
_cache_swept: list = []  # [True], the sweep runs once per process


def _cache_setting() -> str:
    """The value MD2PDF_CACHE holds, lowercased, or '' when it holds nothing."""
    return os.environ.get(CACHE_ENV, "").strip().lower()


def cache_enabled() -> bool:
    """False when MD2PDF_CACHE is 0/off/no/false, true otherwise."""
    if not _cache_ok:
        value = _cache_setting()
        _cache_ok.append(value not in _OFF)
    return _cache_ok[0]


def cache_forced() -> bool:
    """True when the environment said what to do, rather than leaving it to us.

    --cache and --no-cache must not override a MD2PDF_CACHE that the user, or
    the installer of a package, set on purpose: they fill in the default.
    """
    return _cache_setting() != ""


def parse_age(text: str, what: str = "a cache age") -> float:
    """Seconds in a duration written as 900, 90s, 45m, 8h or 7d.

    A bare number is a number of seconds, the unit every other md2pdf option
    uses (--dpi, --toc-depth). 0 means "no limit": nothing is ever swept.
    """
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smhdw]?)\s*", text or "", re.IGNORECASE)
    if not match:
        raise ValueError(f"not {what}: {text!r} (use 900, 90s, 45m, 8h or 7d)")
    number, unit = float(match.group(1)), match.group(2).lower()
    return number * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[unit]


def cache_max_age() -> float:
    """How long an entry stays useful, in seconds (0: for ever).

    An empty MD2PDF_CACHE_MAX_AGE is unset, not a mistake: an installer that
    has nothing to say about the age leaves the variable empty.
    """
    if not _cache_age:
        value = os.environ.get(CACHE_AGE_ENV, "").strip()
        if not value:
            _cache_age.append(float(CACHE_MAX_AGE))
            return _cache_age[0]
        try:
            _cache_age.append(parse_age(value))
        except ValueError as exc:
            # A typo in an environment variable must not fail a conversion.
            print(f"Warning: {CACHE_AGE_ENV}: {exc}; using "
                  f"{format_age(CACHE_MAX_AGE)}.", file=sys.stderr)
            _cache_age.append(float(CACHE_MAX_AGE))
    return _cache_age[0]


def format_age(seconds: float) -> str:
    """A duration the way the environment variable was written, when it can be."""
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds and seconds % size == 0:
            return f"{int(seconds // size)}{unit}"
    return f"{int(seconds)}s"


def cache_dir() -> str:
    return os.environ.get(CACHE_DIR_ENV) or os.path.join(data_home(), "md2pdf", "cache")


def cache_key(kind: str, parts: list) -> str:
    """A file name that changes whenever anything that affects a render does."""
    digest = hashlib.sha256()
    for part in [kind, *parts]:
        digest.update(str(part).encode("utf-8", "replace"))
        digest.update(b"\0")  # no argument can bleed into the next one
    return digest.hexdigest()


# --- Lazy sweep ---------------------------------------------------------------
#
# The cache is swept in the background, once per process, while the conversion
# it belongs to goes on: a run that hits the cache misses nothing by also
# deleting what it will not read again. It has to be cheap, so it walks the
# directories and stats the files it finds -- no index file to keep in step.

def _sweep_cache(directory: str, limit: float) -> int:
    """Delete the entries of *directory* older than *limit* seconds."""
    removed = 0
    now = time.time()
    try:
        kinds = os.listdir(directory)
    except OSError:
        return 0  # nothing cached, or no right to read it
    for kind in kinds:
        kind_dir = os.path.join(directory, kind)
        try:
            names = os.listdir(kind_dir)
        except OSError:
            continue  # not a directory, or it vanished under us
        for name in names:
            path = os.path.join(kind_dir, name)
            try:
                # The mtime of an entry is when it was last written -- that is,
                # when it was last rendered. Reuse does not touch it: an entry
                # read again today is already useful today.
                if now - os.stat(path).st_mtime > limit:
                    os.unlink(path)
                    removed += 1
            except OSError:
                continue
    return removed


def cache_sweep_start() -> "concurrent.futures.Future | None":
    """Sweep the cache in the background, once per process.

    Returns the future, so a caller may wait for it (the tests do); a
    conversion never does, the sweep is finished by then anyway, and a failed
    or partial sweep is not an error: the next run tries again.
    """
    if not cache_enabled() or _cache_swept:
        return None
    _cache_swept.append(True)
    limit = cache_max_age()
    if limit <= 0:
        return None  # 0 asks for entries that never expire
    directory = cache_dir()
    try:
        return concurrent.futures.ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="md2pdf-cache-sweep",
        ).submit(_sweep_cache, directory, limit)
    except RuntimeError:
        return None  # no thread to spare: the entries stay one more run


def cache_get(kind: str, parts: list) -> bytes | None:
    if not cache_enabled():
        return None
    path = os.path.join(cache_dir(), kind, cache_key(kind, parts))
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def cache_put(kind: str, parts: list, payload: bytes) -> None:
    if not cache_enabled():
        return
    directory = os.path.join(cache_dir(), kind)
    path = os.path.join(directory, cache_key(kind, parts))
    tmp = None
    try:
        os.makedirs(directory, exist_ok=True)
        # Written aside then renamed: a concurrent run must never read a
        # half-written file.
        with tempfile.NamedTemporaryFile("wb", dir=directory, delete=False) as f:
            tmp = f.name
            f.write(payload)
        os.replace(tmp, path)
    except OSError:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def cache_stats_reset() -> None:
    """Forget what this process recorded about hits and misses (see -v)."""
    _cache_stats.clear()


_cache_stats: dict[str, list] = {}  # kind -> [hits, misses]


def _cache_count(kind: str, hit: bool) -> None:
    counts = _cache_stats.setdefault(kind, [0, 0])
    counts[0 if hit else 1] += 1


def cache_report() -> str:
    """One line per kind that went through the cache, for --verbose."""
    if not _cache_stats:
        return ""
    parts = []
    for kind in sorted(_cache_stats):
        hits, misses = _cache_stats[kind]
        if hits:
            parts.append(f"{kind} {hits} reused/{misses} rendered")
    return ", ".join(parts)


def cache_settings() -> str:
    """Where the cache is and how long it keeps an entry, for --verbose."""
    if not cache_enabled():
        return "off"
    age = cache_max_age()
    return f"{cache_dir()} ({'no expiry' if age <= 0 else format_age(age)})"


def cached_png(kind: str, parts: list, render) -> bytes | None:
    """Return the cached image, or render it, cache it and return it."""
    cached = cache_get(kind, parts)
    if cached is not None:
        _cache_count(kind, True)
        return cached
    payload = render()
    if payload:
        _cache_count(kind, False)
        cache_put(kind, parts, payload)
    return payload


def cached_text(kind: str, parts: list, render) -> str | None:
    """Same, for a rendering kept as text (PlantUML's SVG)."""
    cached = cache_get(kind, parts)
    if cached is not None:
        _cache_count(kind, True)
        return cached.decode("utf-8", "replace")
    payload = render()
    if payload:
        _cache_count(kind, False)
        cache_put(kind, parts, payload.encode("utf-8"))
    return payload




# A4 with `@page { margin: 2cm }` leaves 170 x 257 mm; WeasyPrint shows one
# PNG pixel as one CSS pixel (1/96 in), before `max-width: 100%` shrinks it.
PAGE_CONTENT_PX = (170 / 25.4 * 96, 257 / 25.4 * 96)
PAGE_CONTENT_PT = (170 / 25.4 * 72, 257 / 25.4 * 72)
AUTO_MIN_GAIN = 1.10
_FLIPPED_RANKDIR = {"TB": "LR", "LR": "TB", "BT": "RL", "RL": "BT"}
_RANKDIR_RE = re.compile(r'\brankdir\s*=\s*"?(\w+)', re.IGNORECASE)


def png_size(data: bytes) -> tuple[int, int] | None:
    """Width and height from a PNG's IHDR chunk."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def page_content_px(page: str | None = None) -> tuple[float, float]:
    """Width and height of the content box, turned for a landscape block."""
    width, height = PAGE_CONTENT_PX
    return (height, width) if page == "landscape" else (width, height)


def page_content_pt(page: str | None = None) -> tuple[float, float]:
    width, height = PAGE_CONTENT_PT
    return (height, width) if page == "landscape" else (width, height)


def display_scale(width: int, height: int, page: str | None = None) -> float:
    """Factor the PDF will shrink an image of this size by to fit the page."""
    box = page_content_px(page)
    return min(1.0, box[0] / width, box[1] / height)


def on_page(block_html: str, page: str | None) -> str:
    """Put a rendered block on landscape pages of its own when asked to."""
    if page != "landscape":
        return block_html
    return f'<div class="md2pdf-landscape">\n\n{block_html}\n\n</div>'


_dot_version: list = []  # [str], read once per process


def dot_version() -> str:
    """The layout engine's version, part of the cache key: it draws differently."""
    if not _dot_version:
        try:
            out = subprocess.run([bundle_tool("dot"), "-V"], capture_output=True,
                                 text=True, encoding="utf-8", timeout=DOT_VERSION_TIMEOUT)
            found = re.search(r"version\s+(\S+)", (out.stdout or "") + (out.stderr or ""))
            _dot_version.append(found[1] if found else "unknown")
        except (OSError, subprocess.SubprocessError):
            _dot_version.append("unknown")
    return _dot_version[0]


def render_dot_png(dot_source: str, dpi: int = 150, engine: str = "dot") -> bytes | None:
    """Render a DOT diagram to PNG bytes with the given layout engine."""
    if not cache_enabled():
        return _render_dot_png_uncached(dot_source, dpi, engine)
    # dot_version() is another process, so it is only asked when the answer
    # is going to be used.
    return cached_png(
        "dot", [dot_version(), engine, dpi, dot_source],
        lambda: _render_dot_png_uncached(dot_source, dpi, engine),
    )


def _render_dot_png_uncached(dot_source: str, dpi: int, engine: str) -> bytes | None:
    try:
        result = subprocess.run(
            [bundle_tool("dot"), f"-K{engine}", f"-Gdpi={dpi}", "-Tpng"],
            input=dot_source.encode(),
            capture_output=True,
            timeout=30,
        )
        if result.returncode != 0:
            print(
                f"Warning: dot rendering failed:\n{result.stderr.decode().strip()}",
                file=sys.stderr,
            )
            return None
        return result.stdout
    except Exception as exc:
        print(f"Warning: dot execution error: {exc}", file=sys.stderr)
        return None


def png_datauri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def render_dot_to_png_datauri(dot_source: str, dpi: int = 150, engine: str = "dot") -> str | None:
    """Render a DOT diagram to a base64-encoded PNG data URI."""
    png = render_dot_png(dot_source, dpi, engine)
    return png_datauri(png) if png else None


def unflatten_source(dot_source: str) -> str | None:
    """Stagger wide fan-outs with graphviz `unflatten`; None if unavailable."""
    unflatten = bundle_tool("unflatten")
    if shutil.which(unflatten) is None:
        return None
    try:
        result = subprocess.run(
            [unflatten, "-l", "3", "-f", "-c", "4"],
            input=dot_source.encode(), capture_output=True, timeout=30,
        )
    except Exception:
        return None
    if result.returncode != 0 or not result.stdout:
        return None
    return result.stdout.decode()


def _flipped_rankdir(dot_source: str) -> str:
    found = _RANKDIR_RE.findall(dot_source)
    return _FLIPPED_RANKDIR.get(found[-1].upper() if found else "TB", "LR")


def layout_dot(dot_source: str, opts: DotOptions, dpi: int) -> bytes | None:
    """Render with the forced options; in auto mode, when the diagram has to
    be shrunk to fit the page, also try a flipped rankdir and `unflatten`, and
    keep the candidate shown largest if it gains at least AUTO_MIN_GAIN."""
    engine = opts.engine or "dot"
    # A layout= set in the graph beats -K, so force it when an engine is chosen.
    forced = {**opts.attrs, "layout": opts.engine} if opts.engine else opts.attrs
    base = render_dot_png(apply_graph_attrs(dot_source, forced), dpi, engine)
    size = png_size(base) if base else None
    if VERBOSE and size:
        scale = display_scale(*size, opts.page)
        why = ("fits the page" if scale >= 1 else
               "auto layout is off" if not opts.auto else
               "auto layout only re-lays out with the dot engine" if engine != "dot" else
               "auto layout tries others")
        _verbose(f"Diagram laid out with {engine}"
                 + ("".join(f", {k}={v}" for k, v in forced.items()))
                 + (f", {opts.page} page" if opts.page else "")
                 + f": {size[0]}x{size[1]} px, shown at {scale * 100:.0f}% ({why})")
    if not opts.auto or size is None:
        return base
    base_scale = display_scale(*size, opts.page)
    if base_scale >= 1 or engine != "dot":
        return base

    flip = None if "rankdir" in opts.attrs else {"rankdir": _flipped_rankdir(dot_source)}
    unflat = unflatten_source(dot_source)
    candidates = []
    if flip:
        candidates.append((dot_source, flip))
    if unflat:
        candidates.append((unflat, {}))
    if flip and unflat:
        candidates.append((unflat, flip))

    best, best_scale, best_name = base, base_scale, "as written"
    tried = [("as written", base_scale)]
    for src, extra in candidates:
        png = render_dot_png(apply_graph_attrs(src, {**extra, **forced}), dpi, engine)
        size = png_size(png) if png else None
        name = " + ".join((["unflatten"] if src is not dot_source else [])
                          + [f"{k}={v}" for k, v in extra.items()])
        tried.append((name, display_scale(*size, opts.page) if size else None))
        if size and display_scale(*size, opts.page) > best_scale:
            best, best_scale, best_name = png, display_scale(*size, opts.page), name
    if best_scale < AUTO_MIN_GAIN * base_scale:
        best, best_name = base, "as written"
    if VERBOSE:
        tried.sort(key=lambda t: -(t[1] or 0))
        _verbose("Diagram layouts tried, largest first (shown at this fraction "
                 "of its size; a layout must gain "
                 f"{round((AUTO_MIN_GAIN - 1) * 100)}% to replace the written one):")
        for name, scale in tried:
            shown = "failed" if scale is None else f"{scale * 100:5.1f}%"
            _verbose(f"  {'*' if name == best_name else ' '} {name:<32} {shown}"
                     + ("   (applied)" if name == best_name else ""))
    return best


def preprocess_dot_blocks(text: str, use_dot: bool, dpi: int,
                          cli_opts: DotOptions | None = None) -> str:
    """Replace ```dot ... ``` blocks with rendered images or a fallback code block."""
    cli_opts = cli_opts or DotOptions()

    def replace(m: re.Match) -> str:
        info, dot_src = m.group(1), m.group(2)
        if use_dot:
            opts = cli_opts.merge(parse_block_options(info))
            png = layout_dot(dot_src, opts, dpi)
            if png:
                return on_page(
                    f'<div class="dot-diagram"><img src="{png_datauri(png)}" alt="DOT diagram"/></div>',
                    opts.page)
        # Fallback: keep as a fenced code block (block options dropped)
        return f"```dot\n{dot_src}\n```"

    return _sub_top_level(DOT_BLOCK_RE, replace, text)


# --- Text that must not be folded ----------------------------------------------
#
# A drawing made of characters keeps its shape only if every line stays on one
# line. The blocks below are set in a <pre> whose padding is fixed here, so the
# width left for the text is known, and in a type small enough for the widest
# line. The size is rounded down: rounded up, the widest line would exceed the
# box by a hair and lose its last character.
_FITTED_PADDING_PT = 6.0
# Columns that fit an ordinary code block at its 9 pt type; beyond, pandoc's
# <pre> folds the line.
_CODE_BLOCK_COLUMNS = 84


def fitted_text_width_pt(page: str | None = None) -> float:
    """Width left for the text of a fitted <pre> on the page."""
    return page_content_pt(page)[0] - 2 * _FITTED_PADDING_PT - 0.5


def fitted_font_size(columns: int, page: str | None = None) -> float:
    """Largest size, at most 9 pt, at which `columns` characters fit a line."""
    if columns <= 0:
        return _BOX_ART_MAX_FONT_PT
    size = min(_BOX_ART_MAX_FONT_PT, fitted_text_width_pt(page) / (_MONO_ADVANCE * columns))
    return int(size * 100) / 100


# Code points that occupy no cell of their own: the two variation selectors,
# the zero-width joiner and the five skin-tone modifiers. Each belongs to the
# glyph before it.
_ZERO_WIDTH = frozenset({0xFE0E, 0xFE0F}) | frozenset(range(0x1F3FB, 0x1F400))
_ZWJ = 0x200D
_EMOJI_PRESENTATION = 0x1F300


def has_pictograph(text: str) -> bool:
    """Whether the text holds an emoji, which some renderings cannot take."""
    return any(ord(ch) >= _EMOJI_PRESENTATION or ord(ch) in _ZERO_WIDTH
               or 0x1F1E6 <= ord(ch) <= 0x1F1FF for ch in text)


def box_art_columns(line: str) -> int:
    """The columns a line of a drawing occupies on the monospace grid.

    This models cells, not ink: a drawing is laid out on a fixed advance, so
    what matters is how many of them each glyph covers. An emoji covers two.
    A dingbat does NOT -- DejaVu Sans Mono draws U+2713 check, U+2717 cross
    and U+2605 star at 0.602 em, exactly its space -- and counting those two
    shrank every checklist drawing that had never held an emoji.

    The pieces of one emoji count once. A variation selector, a skin-tone
    modifier and a zero-width joiner occupy no cell, and the base a joiner
    pulls in belongs to the glyph already counted, so a family sequence is
    two columns and not six. A character that asks for its emoji form with
    U+FE0F gets the two columns that form occupies.
    """
    chars = list(line)
    cols = 0
    joined = False
    for i, ch in enumerate(chars):
        cp = ord(ch)
        if cp == _ZWJ:                      # the next base joins this glyph
            joined = True
            continue
        if joined:
            joined = False
            continue
        if cp in _ZERO_WIDTH:
            continue
        if cp >= _EMOJI_PRESENTATION:
            cols += 2
        elif i + 1 < len(chars) and ord(chars[i + 1]) == 0xFE0F:
            cols += 2                       # asked for its emoji form
        else:
            cols += 1
    return cols


def widest_line(text: str) -> int:
    return max((box_art_columns(line) for line in text.split("\n")), default=0)


def fitted_pre(text: str, size: float, css_class: str, extra_style: str = "") -> str:
    return (f'<pre class="{css_class}" style="font-size:{size:.2f}pt;'
            f'padding:{_FITTED_PADDING_PT:g}pt;white-space:pre;overflow:hidden;{extra_style}">'
            f'{html.escape(text, quote=False)}</pre>')


def note_small_fit(what: str, columns: int, size: float, page: str | None,
                   otherwise: str) -> None:
    """Say that a block had to be set very small to keep its lines whole."""
    if size >= TREE_MIN_TEXT_FONT_PT:
        return
    turned = fitted_font_size(columns, "landscape")
    print(f"Note: {what} {columns} columns wide is set at {size:.1f} pt so that "
          "no line is folded"
          + (f"; page=landscape would give {turned:.1f} pt" if page != "landscape" else "")
          + f"; {otherwise}", file=sys.stderr)


def _tree_fold_indent(line: str) -> int:
    """Column where the folded rest of a tree line resumes.

    Under the comment when the line has one, so a description stays a block of
    its own; otherwise a little after where the name starts.
    """
    body = line
    start = 0
    while body.startswith("│   ") or body.startswith("    "):
        body, start = body[4:], start + 4
    for branch in _TREE_BRANCHES:
        if body.startswith(branch):
            body, start = body[len(branch):], start + len(branch)
            break
    m = _TREE_COMMENT_RE.search(body)
    return start + m.end() if m and body[:m.start()].strip() else start + 4


def _tree_rail(line: str, indent: int) -> str:
    """Left part of a continuation row: the vertical rails of `line`, kept so
    the drawing is not broken by a folded line, then spaces up to `indent`."""
    rail = []
    for ch in line[:indent]:
        rail.append("│" if ch in "│├" else " ")
    return "".join(rail).ljust(indent)


def fold_tree_line(line: str, max_cols: int) -> list[str]:
    """Fold one tree line at `max_cols`, breaking at spaces where it can."""
    if len(line) <= max_cols:
        return [line]
    indent = _tree_fold_indent(line)
    if indent > max_cols * 2 // 3:      # no room left beside a deep comment
        indent = min(len(line) - len(line.lstrip("│├└─ ")) + 4, max_cols // 2)
    rail = _tree_rail(line, indent)
    rows, rest = [], line
    while len(rest) > max_cols:
        cut = rest.rfind(" ", indent + 1, max_cols + 1)
        if cut <= indent:
            cut = max_cols
        rows.append(rest[:cut].rstrip())
        rest = rail + rest[cut:].lstrip()
    rows.append(rest)
    return rows


def tree_text_layout(content: str, scale: str = "fit",
                     page: str | None = None) -> tuple[float, list[str]]:
    """Font size and lines of a tree kept as text.

    `fit` shrinks the type until the widest line fits and never folds: the
    tree has as many lines on the page as in the source. `none` keeps 9 pt
    and folds long lines, the rest aligned under the comment.
    """
    lines = content.rstrip("\n").split("\n")
    if scale == "fit":
        return fitted_font_size(widest_line(content), page), lines
    size = _BOX_ART_MAX_FONT_PT
    max_cols = max(20, int(fitted_text_width_pt(page) / (_MONO_ADVANCE * size)))
    return size, [row for line in lines for row in fold_tree_line(line, max_cols)]


def tree_text_html(content: str, scale: str = "fit", page: str | None = None) -> str:
    size, lines = tree_text_layout(content, scale, page)
    note_small_fit("a directory tree", widest_line(content), size, page,
                   "scale=none keeps 9 pt and folds the long lines")
    return fitted_pre("\n".join(lines), size, "tree", "line-height:1.25")


def tree_svg_html(content: str, scale: str, page: str | None,
                  font_path: str | None) -> str:
    """A tree as one vector image, like `--ascii-art svg` does for box art."""
    svg, width, height = box_art_svg(content.rstrip("\n"), font_path)
    return (f'<img class="box-art" src="{box_art_svg_data_uri(svg)}" '
            f'alt="Directory tree" style="{box_art_svg_style(content, width, height, scale, page)}">')


_TREE_RANK_CAP_PT = 9.0       # type larger than the body's code gains nothing
_TREE_RANK_ORDER = ("graph", "text", "svg")


def tree_renderings(content: str, dot_src: str | None, cli_opts: DotOptions,
                    dpi: int, known: dict | None = None) -> list[dict]:
    """Every way a tree can be rendered, best first.

    Each is judged by the size its text ends up at on the page, in points,
    capped at 9 pt; a folded text loses half a point. Ties go to the diagram,
    then the text, then the image, and to the portrait page. `known` holds
    sizes already measured, as {(mode, page): pt}.
    """
    known = known or {}
    lines = content.rstrip("\n").split("\n")
    cols = max((box_art_columns(line) for line in lines), default=0) or 1
    rows = []
    for page in ("portrait", "landscape"):
        box = page_content_pt(page)
        if dot_src:
            pt = known.get(("graph", page))
            if pt is None:
                png = layout_dot(dot_src, cli_opts.merge(DotOptions(page=page)), dpi)
                size = png_size(png) if png else None
                pt = TREE_NODE_FONT_PT * dpi / 96 * display_scale(*size, page) if size else None
            if pt is not None:
                rows.append({"mode": "graph", "page": page, "pt": pt, "detail": "diagram"})
        size, laid = tree_text_layout(content, "fit", page)
        folded = len(laid) - len(lines)
        rows.append({"mode": "text", "page": page, "pt": size, "folded": folded,
                     "detail": f"text, {folded} line(s) folded" if folded else "text"})
        width = _PAGE_TEXT_WIDTH_PT + box[0] - PAGE_CONTENT_PT[0]
        size = width / (_MONO_ADVANCE * cols)
        height = len(lines) * size * _BOX_ART_LINE_HEIGHT
        if height > box[1]:
            size *= box[1] / height
        rows.append({"mode": "svg", "page": page, "pt": size,
                     "detail": "one image, never split across pages"})

    def rank(row: dict):
        score = min(row["pt"], _TREE_RANK_CAP_PT) - (0.5 if row.get("folded") else 0)
        return (-round(score, 2), _TREE_RANK_ORDER.index(row["mode"]),
                row["page"] != "portrait")

    return sorted(rows, key=rank)


def format_tree_renderings(rows: list[dict], applied: tuple[str, str]) -> str:
    out = []
    for row in rows:
        option = f"tree={row['mode']}" + (" page=landscape" if row["page"] == "landscape" else "")
        mark = (row["mode"], row["page"]) == applied
        out.append(f"  {'*' if mark else ' '} {option:<28} {row['pt']:5.1f} pt   {row['detail']}"
                   + ("   (applied)" if mark else ""))
    return "\n".join(out)


def preprocess_tree_blocks(text: str, use_dot: bool, dpi: int,
                           cli_opts: DotOptions | None = None,
                           mode: str = TREE_DEFAULT_MODE,
                           font_path: str | None = None,
                           pdf_engine: str = "weasyprint") -> str:
    """Render fenced code blocks whose content looks like an ASCII tree.

    `mode` (a block's `tree=` wins) is one of TREE_MODES: `graph` draws a
    graphviz diagram, `text` keeps the text and fits it to the page, `svg`
    draws it as a vector image, `none` leaves the block alone. `auto` draws
    the diagram unless its labels would come out smaller than
    TREE_MIN_GRAPH_FONT_PT, and then keeps the text.
    """
    cli_opts = cli_opts or DotOptions()
    weasyprint = "weasyprint" in (pdf_engine or "").lower()

    def replace(m: re.Match) -> str:
        lang, info, content = m.group(1), m.group(2), m.group(3)
        # Same as box art: weasyprint drops an SVG that holds an emoji, so a
        # tree holding one is never offered the vector rendering.
        svg_ok = weasyprint and not has_pictograph(content)
        # Skip explicit dot blocks (already handled) and non-tree blocks
        if lang.lower() in {"dot", "mermaid", "plantuml", "puml"} or not is_tree_content(content):
            return m.group(0)
        options, rest = split_block_options(info)
        block_mode = options.get("tree", mode)
        scale = options.get("scale", "fit")
        page = options.get("page", cli_opts.page)
        # What the block is when nothing is drawn: itself, without our words.
        plain = "```" + " ".join([lang] + rest) + "\n" + content + "\n```"

        if VERBOSE and block_mode != "auto":
            asked = "the block" if "tree" in options else "--tree"
            size, laid = tree_text_layout(content, scale, page)
            folded = len(laid) - len(content.rstrip("\n").split("\n"))
            how = {"none": "left as code",
                   "graph": "drawn as a diagram",
                   "svg": "drawn as a vector image" if svg_ok else
                          f"set as text at {size:.1f} pt (svg needs weasyprint)",
                   "text": f"set as text at {size:.1f} pt"
                           + (f", {folded} line(s) folded" if folded else "")}[block_mode]
            _verbose(f"Directory tree of {len(parse_tree_lines(content))} entries {how} "
                     f"(tree={block_mode} asked by {asked}"
                     + (f", scale={scale}" if "scale" in options else "")
                     + (f", page={page}" if page else "") + ")")
        if block_mode == "none":
            return plain
        if block_mode == "svg" and svg_ok:
            return on_page(tree_svg_html(content, scale, page, font_path), page)
        if block_mode in ("text", "svg"):
            return on_page(tree_text_html(content, scale, page), page)

        dot_src = parse_tree_to_dot(content)
        if not dot_src or not use_dot:
            # No diagram: the text, fitted, so that no line is folded the way
            # a plain code block folds them.
            _verbose("Directory tree not drawn (graphviz unavailable or --no-dot): "
                     f"set as text at {tree_text_layout(content, scale, page)[0]:.1f} pt")
            return on_page(tree_text_html(content, scale, page), page)
        opts = cli_opts.merge(DotOptions(page=page))
        png = layout_dot(dot_src, opts, dpi)
        if not png:
            return plain
        size = png_size(png)
        if block_mode == "auto" and size:
            shown = TREE_NODE_FONT_PT * dpi / 96 * display_scale(*size, page)
            as_text = shown < TREE_MIN_GRAPH_FONT_PT
            if as_text or VERBOSE:
                here = page or "portrait"
                ranked = format_tree_renderings(
                    tree_renderings(content, dot_src, cli_opts, dpi, {("graph", here): shown}),
                    ("text" if as_text else "graph", here))
                entries = len(parse_tree_lines(content))
                if as_text:
                    print(f"Note: a directory tree of {entries} entries is kept as text: "
                          f"as a diagram its labels would be {shown:.1f} pt, under "
                          f"{TREE_MIN_GRAPH_FONT_PT:g} pt. Its renderings, best first "
                          f"(size of the text on the page):\n{ranked}", file=sys.stderr)
                else:
                    _verbose(f"Directory tree of {entries} entries drawn as a diagram. "
                             f"Its renderings, best first (size of the text on the page):\n{ranked}")
            if as_text:
                return on_page(tree_text_html(content, scale, page), page)
        return on_page(
            '<div class="dot-diagram">'
            f'<img src="{png_datauri(png)}" alt="Directory tree diagram"/>'
            "</div>", page)

    return _sub_top_level(FENCED_INFO_RE, replace, text)


# --- ASCII box art -------------------------------------------------------------
#
# An ASCII-art block drawn with +, - and | (a box, a pipeline, a banner) is not a
# tree, so `is_tree_content` leaves it alone and it reaches the PDF as plain
# code: `pre-wrap` then folds a wide drawing into an unreadable staircase.
# Such blocks are instead re-drawn with the Unicode box-drawing characters and
# set at a font size that keeps every line on one line, so the drawing keeps its
# exact shape. No image is involved and nothing is re-laid out.

# A border row: a run of at least three `-` fenced by `+`. Two of them make a
# drawing; one alone is a `+----+` comment banner or a table rule, which we
# leave as code.
_BOX_BORDER_RE = re.compile(r"\+[-]{3,}\+")
# Untagged blocks and the ones explicitly tagged as text are candidates; a
# `c` or `python` block is real code and must never be rewritten.
_BOX_ART_LANGS = frozenset({"", "text", "txt", "plain", "ascii", "art"})
# DejaVu Sans Mono advance width, and the A4 content box in points (210 mm
# minus the 2 cm margins, less the <pre> padding).
_MONO_ADVANCE = 1233 / 2048
_PAGE_TEXT_WIDTH_PT = 470.0
_BOX_ART_MAX_FONT_PT = 9.0


def looks_like_box_art(text: str) -> bool:
    """True for a drawing made of +, - and | boxes, as opposed to code."""
    if len(text.split("\n")) < 3:
        return False
    return sum(1 for line in text.split("\n") if _BOX_BORDER_RE.search(line)) >= 2


def _box_junction(grid: list, row: int, col: int) -> str:
    """Pick the box character for a `+` from its four neighbours."""
    def at(r: int, c: int) -> str:
        if 0 <= r < len(grid) and 0 <= c < len(grid[r]):
            return grid[r][c]
        return " "

    left = at(row, col - 1) in "-+"
    right = at(row, col + 1) in "-+"
    up = at(row - 1, col) in "|+"
    down = at(row + 1, col) in "|+"
    return {
        (False, True, False, True): "\u250c",   # ┌
        (True, False, False, True): "\u2510",   # ┐
        (False, True, True, False): "\u2514",   # └
        (True, False, True, False): "\u2518",   # ┘
        (True, True, False, True): "\u252c",    # ┬
        (True, True, True, False): "\u2534",    # ┴
        (False, True, True, True): "\u251c",    # ├
        (True, False, True, True): "\u2524",    # ┤
        (True, True, True, True): "\u253c",     # ┼
        (True, True, False, False): "\u2500",   # ─
        (False, False, True, True): "\u2502",   # │
    }.get((left, right, up, down), "\u2500" if (left or right) else "\u2502")


def _in_dash_run(line: str, col: int) -> bool:
    """True when line[col] belongs to a run of two or more dashes.

    A lone `-` is a minus sign or a hyphen inside a label; only a run of
    dashes draws a horizontal border, so only a run is converted.
    """
    start = col
    while start and line[start - 1] == "-":
        start -= 1
    end = col
    while end + 1 < len(line) and line[end + 1] == "-":
        end += 1
    return end - start + 1 >= 2


def box_art_to_unicode(text: str) -> str:
    """Redraw +, - and | as box-drawing characters, keeping every column."""
    # Arrows first: their `-` runs must not become a horizontal border. The
    # result uses ─ (already Unicode), so the character pass leaves it alone.
    text = re.sub(r"-{2,}>", lambda m: "\u2500" * (len(m.group(0)) - 1) + "\u25b6", text)
    text = re.sub(r"<-{2,}", lambda m: "\u25c0" + "\u2500" * (len(m.group(0)) - 1), text)

    # Neighbours are always read from the original drawing: converting in
    # place would hide the `-` and `|` a later `+` still needs to see.
    source = text.split("\n")
    out = []
    for row, line in enumerate(source):
        cells = []
        for col, ch in enumerate(line):
            if ch == "+":
                cells.append(_box_junction(source, row, col))
            elif ch == "-" and _in_dash_run(line, col):
                cells.append("\u2500")
            elif ch == "|":
                cells.append("\u2502")
            elif ch == "v" and row and source[row - 1][col:col + 1] in ("|", "+"):
                cells.append("\u25bc")          # ▼ under a stem
            elif ch == "^" and row + 1 < len(source) \
                    and source[row + 1][col:col + 1] in ("|", "+"):
                cells.append("\u25b2")          # ▲ above a stem
            else:
                cells.append(ch)
        out.append("".join(cells))
    return "\n".join(out)


BOX_ART_MODES = ("text", "svg", "none")
BOX_ART_DEFAULT_MODE = "text"
# An SVG is emitted at the content-box width in points, so the drawing fills the
# width whatever the source had. Used when the engine is not weasyprint (a
# non-weasyprint engine may not scale an SVG the way we ask), and as the unit
# of the viewBox.
_BOX_ART_SVG_WIDTH_PT = _PAGE_TEXT_WIDTH_PT
_BOX_ART_LINE_HEIGHT = 1.15


def box_art_font_size(text: str, page: str | None = None) -> float:
    """A font size at which the widest line fits the content box in one line."""
    return fitted_font_size(widest_line(text), page)


def box_art_metrics(text: str) -> tuple[float, float, float]:
    """Font size, advance and line height for a drawing, filling the width.

    The font size is the one at which the widest line spans the whole content
    box, so a 193-column drawing is set larger than 9 pt would allow as text
    and a narrow one is not blown up beyond legibility.
    """
    lines = text.rstrip("\n").split("\n")
    cols = max((box_art_columns(line) for line in lines), default=0) or 1
    # Filling the width, and nothing else: a 60-column drawing is set large and
    # a 200-column one small. Unlike `box_art_font_size` there is no 9 pt cap,
    # because the caller may scale the image down anyway.
    size = _PAGE_TEXT_WIDTH_PT / (_MONO_ADVANCE * cols)
    return size, size * _MONO_ADVANCE, size * _BOX_ART_LINE_HEIGHT


def _xml_escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


# A TrueType font supplied with --ascii-art-font, read once. Approach B: every
# glyph becomes a vector outline, so the SVG needs no font at all.
_BOX_ART_FONT_CACHE: dict = {}


class BoxArtFontError(Exception):
    """Why a --ascii-art-font file could not be used."""


def _import_fonttools():
    """fontTools, from this interpreter or from the pinned weasyprint venv.

    md2pdf runs under the user's python, where fontTools is not installed; the
    pinned weasyprint venv is guaranteed to have it, since weasyprint 67
    depends on it. That venv is therefore the fallback source.
    """
    try:
        import fontTools  # noqa: F401
        from fontTools.ttLib import TTFont
        return TTFont
    except ImportError:
        pass
    venv = weasyprint_venv_dir()
    for lib in sorted(glob.glob(os.path.join(venv, "lib", "python*", "site-packages"))):
        if os.path.isdir(lib):
            sys.path.insert(0, lib)
    try:
        from fontTools.ttLib import TTFont
        return TTFont
    except ImportError as exc:
        raise BoxArtFontError(
            "fontTools is not installed; --ascii-art-font needs it, and it "
            f"ships with the pinned weasyprint ({venv}) once that is built"
        ) from exc


def load_box_art_font(path: str):
    """Load a TrueType/OpenType font for outline extraction, or raise."""
    cached = _BOX_ART_FONT_CACHE.get(path)
    if cached is not None:
        return cached
    TTFont = _import_fonttools()
    try:
        font = TTFont(path, fontNumber=0)
        upm = font["head"].unitsPerEm
        cmap = font.getBestCmap()
        glyphs = font.getGlyphSet()
    except Exception as exc:
        raise BoxArtFontError(f"{path}: {exc}") from exc
    _BOX_ART_FONT_CACHE[path] = (font, upm, cmap, glyphs)
    return _BOX_ART_FONT_CACHE[path]


def box_art_font_advance(path: str) -> float:
    """Advance width of the font as a fraction of the em, for the mono grid."""
    _font, upm, cmap, glyphs = load_box_art_font(path)
    space = cmap.get(ord(" "))
    if space is None:
        raise BoxArtFontError(f"{path}: no space glyph")
    return glyphs[space].width / upm


def box_art_svg_outlines(text: str, font_path: str) -> str:
    """An SVG where every glyph of the drawing is a filled vector path."""
    _import_fonttools()
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen

    _font, upm, cmap, glyphs = load_box_art_font(font_path)
    advance = box_art_font_advance(font_path)
    lines = text.rstrip("\n").split("\n")
    cols = max((len(line) for line in lines), default=0) or 1
    width = cols * advance
    height = len(lines) * _BOX_ART_LINE_HEIGHT

    # A glyph outline is in font units with y up; the pen is given y down and
    # one em per line, so the transform flips, scales and lowers the baseline.
    scale = 1.0 / upm
    missing = set()
    parts = []
    for row, line in enumerate(lines):
        baseline = row * _BOX_ART_LINE_HEIGHT + _BOX_ART_LINE_HEIGHT * 0.8
        for col, ch in enumerate(line):
            if ch == " ":
                continue
            name = cmap.get(ord(ch))
            if name is None:
                missing.add(ch)
                continue
            pen = SVGPathPen(glyphs)
            # Scale, flip y, then translate: (x, y) -> (col*adv + x*s, base - y*s).
            glyphs[name].draw(TransformPen(
                pen, (scale, 0, 0, -scale,
                      col * advance, baseline)))
            commands = pen.getCommands()
            if commands:
                parts.append(f'<path d="{commands}"/>')
    if missing:
        raise BoxArtFontError(
            f"{font_path}: no glyph for {' '.join(sorted(missing))}")
    body = "".join(parts)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.4f}" '
        f'height="{height:.4f}" viewBox="0 0 {width:.4f} {height:.4f}">'
        f'{body}</svg>'
    )
    return svg, width, height


def box_art_svg_text(text: str, size: float, advance: float) -> str:
    """An SVG that draws the drawing as one <text> line per row."""
    lines = text.rstrip("\n").split("\n")
    cols = max((box_art_columns(line) for line in lines), default=0) or 1
    width = cols * advance
    height = len(lines) * size * _BOX_ART_LINE_HEIGHT
    rows = []
    for row, line in enumerate(lines):
        if not line:
            continue
        baseline = row * size * _BOX_ART_LINE_HEIGHT + size * 0.8
        rows.append(
            f'<text x="0" y="{baseline:.4f}">{_xml_escape(line)}</text>')
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.4f}" '
        f'height="{height:.4f}" viewBox="0 0 {width:.4f} {height:.4f}">'
        f'<g font-family="DejaVu Sans Mono,monospace" font-size="{size:.4f}" '
        f'xml:space="preserve">{"".join(rows)}</g></svg>'
    )
    return svg, width, height


def box_art_svg_data_uri(svg: str) -> str:
    payload = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{payload}"


def box_art_svg(drawn: str, font_path: str | None = None) -> tuple[str, float, float]:
    """The SVG of a drawing: glyph outlines from `font_path`, else <text>."""
    try:
        if font_path:
            return box_art_svg_outlines(drawn, font_path)
    except BoxArtFontError as exc:
        print(f"Warning: --ascii-art-font ignored: {exc}", file=sys.stderr)
    size, advance, _lh = box_art_metrics(drawn)
    return box_art_svg_text(drawn, size, advance)


def box_art_svg_style(drawn: str, width: float, height: float,
                      scale: str = "fit", page: str | None = None) -> str:
    """CSS width of the image: the content width, less when it would be too
    tall for one page or, with scale `none`, larger than 9 pt type."""
    box = page_content_pt(page)
    limit = box[0]
    # An SVG is a single unbreakable image: a drawing taller than the
    # content box cannot paginate the way the <pre> does, so a tall one
    # is scaled to fit one page instead of being clipped.
    if height / box[1] > width / box[0]:
        limit = box[1] * width / height
    if scale == "none":
        cols = max((box_art_columns(line) for line in drawn.split("\n")), default=0) or 1
        limit = min(limit, cols * _MONO_ADVANCE * _BOX_ART_MAX_FONT_PT)
    return "width:100%" if limit >= box[0] else f"width:{limit:.1f}pt"


def preprocess_box_art(text: str, mode: str = BOX_ART_DEFAULT_MODE,
                       font_path: str | None = None,
                       pdf_engine: str = "weasyprint") -> str:
    """Redraw ASCII box art with box-drawing characters, as text or as an SVG.

    `mode="svg"` fills the content width instead of shrinking the type, which
    only works for an engine that scales the image as asked (weasyprint); other
    engines get the text form. `font_path` switches SVG output to vector glyph
    outlines so the result depends on no installed font. A block's own `art=`,
    `scale=` and `page=` options win over the arguments.
    """
    def replace(m: re.Match) -> str:
        lang = m.group(1).lower()
        content = m.group(3)
        if lang in {"dot", "mermaid"} or lang not in _BOX_ART_LANGS:
            return m.group(0)
        if not looks_like_box_art(content):
            return m.group(0)
        options, rest = split_block_options(m.group(2))
        block_mode = options.get("art", mode)
        scale = options.get("scale", "fit")
        page = options.get("page")
        if block_mode == "none":
            return "```" + " ".join([m.group(1)] + rest) + "\n" + content + "\n```"
        drawn = box_art_to_unicode(content)

        # A drawing holding an emoji is never drawn as a vector image:
        # weasyprint fails to render an SVG that holds one and drops the
        # picture, so the drawing would vanish. The SVG is embedded as a data
        # URI, which is its own document -- neither the stylesheet's font
        # stack nor its @font-face reaches it, and an inline @font-face makes
        # the render fail as well. The text rendering is laid out by the host
        # stylesheet, which does reach the emoji font.
        if (block_mode == "svg" and "weasyprint" in (pdf_engine or "").lower()
                and not has_pictograph(drawn)):
            svg, width, height = box_art_svg(drawn, font_path)
            style = box_art_svg_style(drawn, width, height, scale, page)
            _verbose(f"ASCII art of {max(len(line) for line in drawn.split(chr(10)))} "
                     f"columns drawn as a vector image ({style}"
                     + (f", glyph outlines from {font_path}" if font_path else "") + ")")
            return on_page(f'<img class="box-art" src="{box_art_svg_data_uri(svg)}" '
                           f'alt="ASCII art" style="{style}">', page)

        size = _BOX_ART_MAX_FONT_PT if scale == "none" else box_art_font_size(drawn, page)
        if scale != "none":
            note_small_fit("an ASCII drawing", widest_line(drawn), size, page,
                           "art=svg draws it as an image filling the width")
        _verbose(f"ASCII art of {max(len(line) for line in drawn.split(chr(10)))} "
                 f"columns set as text at {size:.1f} pt")
        if scale == "none" and box_art_font_size(drawn, page) < size:
            print("Warning: ASCII art kept at 9 pt (scale=none) is wider than "
                  "the page and is cut on the right", file=sys.stderr)
        return on_page(
            fitted_pre(drawn, size, "box-art", f"line-height:{_BOX_ART_LINE_HEIGHT}"), page)

    return _sub_top_level(FENCED_INFO_RE, replace, text)


# --- Any other text block with lines too long ---------------------------------
#
# A drawing that is neither a tree nor made of +, - and | boxes (a banner, a
# waveform, a memory map, a table drawn with pipes) is plain text to pandoc,
# whose <pre> folds every line longer than the page: the drawing falls apart.
# Such a block is set in a type small enough for its widest line instead.

_DRAWING_CHARS = frozenset("|/\\-_+=*<>^~#.:'`()[]{}")


def looks_like_drawing(text: str) -> bool:
    """True for a block whose characters are, for a good part, strokes.

    Unicode box-drawing, block and arrow characters count, with the ASCII
    punctuation drawings are made of. Prose and logs are mostly letters.
    """
    lines = [line for line in text.split("\n") if line.strip()]
    if len(lines) < 3:
        return False
    inked = [ch for line in lines for ch in line if not ch.isspace()]
    strokes = sum(1 for ch in inked
                  if ch in _DRAWING_CHARS or "\u2190" <= ch <= "\u25ff")
    return bool(inked) and strokes / len(inked) >= 0.25


def preprocess_wide_text(text: str, guess_code: bool = True) -> str:
    """Set text blocks whose lines would be folded in a type that fits them.

    Only untagged blocks and those tagged as text are candidates, and an
    untagged block recognised as code is left to the highlighter. A block is
    fitted when the type stays readable (6 pt or more) or when it is a
    drawing, whose shape matters more than its size; long prose or log lines
    are left to fold. `scale=none` on the block keeps it as it is.
    """
    def replace(m: re.Match) -> str:
        lang, content = m.group(1), m.group(3)
        if lang.lower() not in _BOX_ART_LANGS:
            return m.group(0)
        options, rest = split_block_options(m.group(2))
        page = options.get("page")
        plain = "```" + " ".join([lang] + rest) + "\n" + content + "\n```"
        columns = widest_line(content)
        if columns <= _CODE_BLOCK_COLUMNS and not page:
            return m.group(0) if not options else plain
        if not lang and guess_code and guess_language(content + "\n") is not None:
            return m.group(0) if not options else plain
        if options.get("scale") == "none":
            _verbose(f"Text block {columns} columns wide left as it is (scale=none): "
                     "its long lines are folded")
            return plain
        size = fitted_font_size(columns, page)
        drawing = looks_like_drawing(content)
        if size < TREE_MIN_TEXT_FONT_PT and not drawing:
            _verbose(f"Text block {columns} columns wide left to fold: fitting it "
                     f"would need {size:.1f} pt and it is not a drawing")
            return plain
        _verbose(f"Text block {columns} columns wide ("
                 + ("a drawing" if drawing else "plain text")
                 + f") set at {size:.1f} pt so that no line is folded")
        note_small_fit("a drawing", columns, size, page,
                       "scale=none leaves the lines to fold")
        return on_page(fitted_pre(content, size, "fitted-text"), page)

    return _sub_top_level(FENCED_INFO_RE, replace, text)


# --- Which installed fonts can draw the art ----------------------------------
#
# --list-ascii-art-fonts answers "which of my fonts may I pass to
# --ascii-art-font?" by reading every font file it can find, so the answer is
# the same check the outline drawing makes rather than a documented guess.

# Everything box_art_to_unicode can produce, plus the arrows it turns `-->` and
# `<--` into. A drawing may also contain letters, digits and punctuation from
# its labels, hence the printable ASCII below.
BOX_ART_GLYPHS = "\u250c\u2510\u2514\u2518\u251c\u2524\u252c\u2534\u253c\u2500\u2502\u25b6\u25c0\u25bc\u25b2"
_BOX_ART_ASCII = "".join(chr(c) for c in range(0x20, 0x7f))
# Glyphs probed for a single advance: the whole grid must move by one width, so
# a font whose box characters or ASCII are not all the same width would tear.
_BOX_ART_PROBE = BOX_ART_GLYPHS + "aZ1 ."
_FONT_EXTENSIONS = (".ttf", ".otf", ".ttc")


def ascii_art_font_dirs() -> list:
    """The usual font folders, existing or not, in the order they are scanned."""
    home = os.path.expanduser("~")
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return [
        "/usr/share/fonts",
        "/usr/local/share/fonts",
        os.path.join(data, "fonts"),
        os.path.join(home, ".fonts"),
        os.path.join(home, ".local", "share", "fonts"),
        "/Library/Fonts",
        os.path.join(home, "Library", "Fonts"),
        "/System/Library/Fonts",
        os.path.join(os.environ.get("WINDIR") or r"C:\Windows", "Fonts"),
        os.path.join(os.environ.get("LOCALAPPDATA") or home, "Microsoft", "Windows", "Fonts"),
    ]


def font_files(dirs=None) -> list:
    """Every font file under `dirs` (the usual folders by default), deduplicated."""
    found, seen = [], set()
    for directory in dirs if dirs is not None else ascii_art_font_dirs():
        for root, _subdirs, names in os.walk(directory):
            for name in names:
                if not name.lower().endswith(_FONT_EXTENSIONS):
                    continue
                path = os.path.realpath(os.path.join(root, name))
                if path not in seen:
                    seen.add(path)
                    found.append(path)
    return sorted(found)


def box_art_font_shortfalls(advances: dict) -> list:
    """Why a font whose glyphs have these advances cannot draw the art.

    `advances` maps a character to its advance width as a fraction of the em,
    and holds the characters the font does have. An empty list means it can.
    """
    problems = []
    missing = [c for c in BOX_ART_GLYPHS + _BOX_ART_ASCII if c not in advances]
    drawn = [c for c in missing if c not in _BOX_ART_ASCII]
    if drawn:
        problems.append("no glyph for " + " ".join(drawn))
    plain = len(missing) - len(drawn)
    if plain:
        problems.append(f"no glyph for {plain} ASCII character"
                        + ("s" if plain > 1 else ""))
    widths = {round(advances[c], 4) for c in _BOX_ART_PROBE if c in advances}
    if len(widths) > 1:
        problems.append("uneven advance (" +
                        ", ".join(f"{w:.3f}" for w in sorted(widths)) + ")")
    return problems


def inspect_box_art_font(path: str):
    """Read one font file: (family, style, advance, problems).

    `advance` is the grid width as a fraction of the em (None when unknown) and
    `problems` is empty when the font can draw the art. `family` is the
    typographic family when the font has one, so a bold cut and a regular one
    of the same face do not appear as two families.
    """
    TTFont = _import_fonttools()
    font = TTFont(path, fontNumber=0, lazy=True)
    names = font["name"]
    family = (names.getDebugName(16) or names.getDebugName(1)
              or os.path.basename(path)).strip()
    style = (names.getDebugName(17) or names.getDebugName(2) or "").strip()
    cmap = font.getBestCmap() or {}
    glyphs, upm = font.getGlyphSet(), font["head"].unitsPerEm
    advances = {}
    for ch in BOX_ART_GLYPHS + _BOX_ART_ASCII:
        glyph = cmap.get(ord(ch))
        if glyph is not None:
            advances[ch] = glyphs[glyph].width / upm
    return family, style, advances.get(" "), box_art_font_shortfalls(advances)


def list_box_art_fonts(dirs=None) -> int:
    """Print the fonts --ascii-art-font can draw with, and return how many."""
    _import_fonttools()             # raise here, not once per font file
    files = font_files(dirs)
    # fontTools logs a warning per odd table (a stale timestamp, a 65529-unit
    # advance) while reading; those files are simply skipped, and the report
    # below already says how many, so the log would only bury the answer.
    logging.getLogger("fontTools").setLevel(logging.CRITICAL)
    usable, skipped = {}, {"glyph": 0, "advance": 0, "unreadable": 0}
    for path in files:
        try:
            family, style, advance, problems = inspect_box_art_font(path)
        except Exception:           # not a font fontTools reads: count, go on
            skipped["unreadable"] += 1
            continue
        if problems:
            uneven = any(p.startswith("uneven") for p in problems)
            skipped["advance" if uneven else "glyph"] += 1
            continue
        # One entry per family, preferring the regular face over a bold cut.
        regular = 0 if style.lower() in ("", "regular", "book") else 1
        best = usable.get(family)
        if best is None or regular < best[0]:
            usable[family] = (regular, advance, path)

    rows = sorted((adv, fam, p) for fam, (_r, adv, p) in usable.items())
    out = sys.stdout
    if not rows:
        print("No installed font can draw ASCII art.", file=out)
        print("Install one, e.g.: sudo apt install fonts-dejavu-mono fonts-hack",
              file=out)
        return 0

    width = max(len(family) for _a, family, _p in rows)
    print("Fonts --ascii-art-font can draw with: every box-drawing character,",
          file=out)
    print("printable ASCII, and a single advance width.", file=out)
    print(file=out)
    for advance, family, path in rows:
        print(f"  {advance:.3f}  {family:<{width}}  {path}", file=out)
    print(file=out)
    plural = "y" if len(rows) == 1 else "ies"
    rejected = ", ".join(
        part for part in (
            f"{skipped['glyph']} without the box glyphs",
            f"{skipped['advance']} with an uneven advance",
            f"{skipped['unreadable']} unreadable" if skipped["unreadable"] else "",
        ) if part
    )
    print(f"  {len(rows)} usable famil{plural}, out of {len(files)} font files "
          f"({rejected})", file=out)
    print(file=out)
    print("Use one with:", file=out)
    print("  md2pdf doc.md doc.pdf --ascii-art svg --ascii-art-font <path>",
          file=out)
    print("--ascii-art text, the default, needs no font file: it uses the font",
          file=out)
    print("of the document. A font listed here can still lack a character that a",
          file=out)
    print("particular drawing uses; that block then falls back to the text form.",
          file=out)
    return len(rows)


# --- Mermaid diagrams ---------------------------------------------------------
#
# ```mermaid blocks are rendered to PNG by a pinned mermaid-cli (`mmdc`) that
# md2pdf installs with npm in its data dir on first use, like WeasyPrint. Unlike
# WeasyPrint it is optional: any failure leaves the block as code.

MERMAID_CLI_VERSION = "11.17.1"  # 12.x needs Node >= 22.13
MERMAID_THEMES = ("default", "forest", "dark", "neutral")
MERMAID_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
MERMAID_RENDER_TIMEOUT = 60
MERMAID_INSTALL_TIMEOUT = 600
# Each diagram starts its own Chromium: a few at a time, as PlantUML does.
MERMAID_MAX_PARALLEL = 3
MERMAID_NODE_MIN = (18, 19)


# Environment variables naming the folders Windows installs browsers under.
WINDOWS_BROWSER_ROOTS = ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")


class MermaidError(Exception):
    """Why a Mermaid diagram could not be rendered."""


def mermaid_dir() -> str:
    return os.path.join(data_home(), "md2pdf", f"mermaid-cli-{MERMAID_CLI_VERSION}")


def mermaid_browser() -> str | None:
    """A system Chrome/Chromium for puppeteer, or None to use its own download."""
    for name in MERMAID_BROWSERS:
        path = shutil.which(name)
        if path:
            return path
    if WINDOWS:
        # Chrome and Edge are installed outside the PATH.
        for variable in WINDOWS_BROWSER_ROOTS:
            base = os.environ.get(variable)
            for relative in (r"Google\Chrome\Application\chrome.exe",
                             r"Microsoft\Edge\Application\msedge.exe"):
                path = os.path.join(base, relative) if base else ""
                if path and os.path.isfile(path):
                    return path
    return None


def _mermaid_reason(stderr: str) -> str:
    # mmdc prints "Error: ..." followed by a stack trace; npm ends with its error.
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    for line in lines:
        if line.startswith("Error:"):
            return line
    return lines[-1] if lines else "no error message"


def _mmdc_version(exe: str) -> str | None:
    if not os.path.isfile(exe):
        return None
    try:
        result = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8",
                                timeout=MERMAID_RENDER_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def _check_node(error: type[Exception] = MermaidError) -> None:
    need = "Node.js >= {}.{} and npm are required".format(*MERMAID_NODE_MIN)
    try:
        result = subprocess.run(["node", "--version"], capture_output=True, text=True, encoding="utf-8",
                                timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        raise error(need) from None
    found = re.match(r"v(\d+)\.(\d+)\.(\d+)", result.stdout.strip())
    if result.returncode != 0 or not found:
        raise error(need)
    if tuple(int(n) for n in found.groups()[:2]) < MERMAID_NODE_MIN:
        raise error("Node.js >= {}.{} required (found {})".format(
            *MERMAID_NODE_MIN, result.stdout.strip().lstrip("v")))


def _npm_pinned(root: str, package: str, label: str, version: str, installed,
                error: type[Exception], env_extra: dict, timeout: int) -> None:
    """Install *package*@*version* with npm under *root*, unless installed()
    already reports *version* once the lock is held; raise *error* on failure.

    Same locking as pinned_weasyprint: concurrent runs wait for one install.
    """
    npm = shutil.which("npm")
    if npm is None:
        raise error("npm not found (install Node.js >= {}.{} and npm)".format(*MERMAID_NODE_MIN))
    _check_node(error)

    try:
        os.makedirs(os.path.dirname(root), exist_ok=True)
        lock = open(root + ".lock", "w")
    except OSError as exc:
        raise error(f"cannot install {label}: {exc}") from None
    with lock:
        try:
            _lock_file(lock)
        except OSError as exc:
            raise error(f"cannot install {label}: {exc}") from None
        if installed() == version:
            return
        print(f"md2pdf: installing {label} {version} in {root} (once) …", file=sys.stderr)
        shutil.rmtree(root, ignore_errors=True)
        cmd = [npm, "install", "--prefix", root, "--no-audit", "--no-fund",
               "--loglevel=error", f"{package}@{version}"]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                    env={**os.environ, **env_extra}, timeout=timeout)
        except subprocess.TimeoutExpired:
            shutil.rmtree(root, ignore_errors=True)
            raise error("npm install timed out") from None
        except OSError as exc:
            shutil.rmtree(root, ignore_errors=True)
            raise error(f"cannot install {label}: {exc}") from None
        if result.returncode != 0:
            shutil.rmtree(root, ignore_errors=True)
            raise error(f"npm install failed: {_mermaid_reason(result.stderr)}")
        found = installed()
        if found != version:
            shutil.rmtree(root, ignore_errors=True)
            raise error(f"{label} in {root} reports version {found!r}, expected {version}")


def pinned_mmdc() -> str:
    """Return the pinned mmdc, installing it with npm on first use."""
    root = mermaid_dir()
    exe = os.path.join(root, "node_modules", ".bin", "mmdc.cmd" if WINDOWS else "mmdc")
    if _mmdc_version(exe) != MERMAID_CLI_VERSION:
        env = {"PUPPETEER_SKIP_DOWNLOAD": "1"} if mermaid_browser() else {}
        _npm_pinned(root, "@mermaid-js/mermaid-cli", "mermaid-cli", MERMAID_CLI_VERSION,
                    lambda: _mmdc_version(exe), MermaidError, env, MERMAID_INSTALL_TIMEOUT)
    return exe


MERMAID_BLOCK_RE = re.compile(
    r"^```mermaid(?:[ \t]+([^\n]*?))?[ \t]*\n(.*?)\n```",
    re.MULTILINE | re.DOTALL,
)


def _warn_mermaid_option(token: str, why: str) -> None:
    print(f"Warning: ignoring mermaid block option '{token}': {why}", file=sys.stderr)


def parse_mermaid_block_options(info: str | None) -> str | None:
    """Return the theme set by the words after ```mermaid, if any."""
    if not info:
        return None
    try:
        tokens = shlex.split(info)
    except ValueError as exc:
        _warn_mermaid_option(info, str(exc))
        return None
    theme = None
    for tok in tokens:
        key, sep, value = tok.partition("=")
        if not sep:
            _warn_mermaid_option(tok, "expected KEY=VALUE")
        elif key != "theme":
            _warn_mermaid_option(tok, "unknown option, only theme= is supported")
        elif value not in MERMAID_THEMES:
            _warn_mermaid_option(tok, "unknown theme, choose from " + ", ".join(MERMAID_THEMES))
        else:
            theme = value
    return theme


def render_mermaid_png(mmdc: str, source: str, dpi: int, theme: str | None) -> bytes:
    """Render one diagram with mmdc; raise MermaidError on failure."""
    try:
        with tempfile.TemporaryDirectory(prefix="md2pdf-mermaid-") as tmp:
            src = os.path.join(tmp, "in.mmd")
            out = os.path.join(tmp, "out.png")
            with open(src, "w", encoding="utf-8") as f:
                f.write(source)
            cmd = [mmdc, "-i", src, "-o", out, "-s", f"{dpi / 96:g}", "-b", "white", "-q"]
            if theme:
                cmd += ["-t", theme]
            browser = mermaid_browser()
            if browser:
                config = os.path.join(tmp, "puppeteer.json")
                with open(config, "w", encoding="utf-8") as f:
                    json.dump({"executablePath": browser}, f)
                cmd += ["-p", config]
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                        timeout=MERMAID_RENDER_TIMEOUT)
            except subprocess.TimeoutExpired:
                raise MermaidError(f"mmdc timed out after {MERMAID_RENDER_TIMEOUT} s") from None
            if result.returncode != 0 or not os.path.isfile(out):
                raise MermaidError(f"mmdc failed: {_mermaid_reason(result.stderr)}")
            with open(out, "rb") as f:
                return f.read()
    except OSError as exc:
        raise MermaidError(f"mmdc failed: {exc}") from None


_mmdc_resolved: list = []  # [mmdc path] or [MermaidError], resolved once per process


def get_mmdc() -> str:
    if not _mmdc_resolved:
        try:
            _mmdc_resolved.append(pinned_mmdc())
        except MermaidError as exc:
            _mmdc_resolved.append(exc)
    if isinstance(_mmdc_resolved[0], MermaidError):
        raise _mmdc_resolved[0]
    return _mmdc_resolved[0]


def preprocess_mermaid_blocks(text: str, use_mermaid: bool, dpi: int,
                              cli_theme: str | None = None) -> str:
    """Replace ```mermaid ... ``` blocks with rendered images or a fallback code block."""
    blocks = _top_level_matches(MERMAID_BLOCK_RE, text) if use_mermaid else []
    if not blocks:
        return text

    jobs = []
    for m in blocks:
        # parse_* returns None for an unknown or malformed theme, as before.
        theme = parse_mermaid_block_options(m.group(1)) or cli_theme
        jobs.append((m.group(2), theme))

    # Resolved before the pool: get_mmdc installs on first use, and workers
    # would otherwise race on the same npm install. Its failure is kept rather
    # than raised, as it was when every block was rendered in place: the blocks
    # stay as code and the reason is reported once.
    mmdc: str | MermaidError
    try:
        mmdc = get_mmdc()
    except MermaidError as exc:
        mmdc = exc

    def render(job):
        source, theme = job
        try:
            if isinstance(mmdc, MermaidError):
                raise mmdc
            # Chromium per diagram: by far the costliest step of a conversion.
            return cached_png(
                "mermaid", [MERMAID_CLI_VERSION, theme, dpi, source],
                lambda: render_mermaid_png(mmdc, source, dpi, theme)), None
        except MermaidError as exc:
            return None, exc

    # One Chromium per diagram, a few at a time: starting it is most of the
    # cost, which is why a document with several diagrams is dominated by it.
    workers = max(1, min(MERMAID_MAX_PARALLEL, len(jobs), os.cpu_count() or 1))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(render, jobs))

    # One warning per reason, as PlantUML does: an install failure fails every
    # diagram alike and must not print once per block.
    warned: dict[str, int] = {}
    for png, exc in results:
        if exc is not None:
            warned[str(exc)] = warned.get(str(exc), 0) + 1
    for reason in warned:
        print(f"Warning: mermaid diagram left as code: {reason}", file=sys.stderr)

    replacements = []
    for (source, theme), (png, exc) in zip(jobs, results):
        if exc is not None:
            replacements.append(f"```mermaid\n{source}\n```")
            continue
        if VERBOSE:
            size = png_size(png)
            if size:
                _verbose(f"Mermaid diagram rendered by {mmdc}"
                         + (f", theme {theme}" if theme else "")
                         + f": {size[0]}x{size[1]} px, shown at "
                         f"{display_scale(*size) * 100:.0f}%")
        replacements.append(f'<div class="dot-diagram mermaid-diagram">'
                            f'<img src="{png_datauri(png)}" alt="Mermaid diagram"/></div>')

    remaining = iter(replacements)
    return _sub_top_level(MERMAID_BLOCK_RE, lambda m: next(remaining), text)


# --- PlantUML diagrams --------------------------------------------------------
#
# ```plantuml (or ```puml) blocks are rendered to SVG by a pinned PlantUML jar
# that md2pdf downloads into its data dir on first use and checks against a
# SHA-256 written here. It is the MIT build of PlantUML, run with `java` as a
# separate process. Like Mermaid it is optional: any failure leaves the block
# as code.
#
# PlantUML runs with its SANDBOX security profile: a diagram cannot read a file
# or fetch a URL (`!include` of the standard library, which is inside the jar,
# still works). A Markdown file from someone else thus cannot make a conversion
# read local files or call out.

PLANTUML_VERSION = "1.2026.10"
PLANTUML_JAR_NAME = f"plantuml-mit-{PLANTUML_VERSION}.jar"
PLANTUML_JAR_SHA256 = "30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e"
PLANTUML_JAR_URL = ("https://github.com/plantuml/plantuml/releases/download/"
                    f"v{PLANTUML_VERSION}/{PLANTUML_JAR_NAME}")
PLANTUML_LANGS = ("plantuml", "puml")
PLANTUML_RENDER_TIMEOUT = 120
PLANTUML_DOWNLOAD_TIMEOUT = 300
PLANTUML_MAX_PARALLEL = 4
PLANTUML_FONT_PX = 14          # PlantUML's default type size
PLANTUML_MIN_FONT_PT = 6.0     # below, a note says the diagram is hard to read
_PLANTUML_THEME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")


class PlantumlError(Exception):
    """Why a PlantUML diagram could not be rendered."""


def plantuml_jar_path() -> str:
    return os.path.join(data_home(), "md2pdf", PLANTUML_JAR_NAME)


def _file_sha256(path: str) -> str | None:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _download(url: str, dest: str, timeout: int) -> None:
    """Fetch *url* into *dest*; the usual proxy variables are honoured."""
    request = urllib.request.Request(url, headers={"User-Agent": "md2pdf"})
    with urllib.request.urlopen(request, timeout=timeout) as response, \
            open(dest, "wb") as out:
        shutil.copyfileobj(response, out)


def pinned_plantuml() -> str:
    """Return the pinned PlantUML jar, downloading it on first use.

    The jar is used only when its SHA-256 is the one pinned here, whether it
    was just downloaded or found in place.
    """
    jar = plantuml_jar_path()
    if _file_sha256(jar) == PLANTUML_JAR_SHA256:
        return jar
    try:
        os.makedirs(os.path.dirname(jar), exist_ok=True)
        lock = open(jar + ".lock", "w")
    except OSError as exc:
        raise PlantumlError(f"cannot install PlantUML: {exc}") from None
    with lock:
        try:
            _lock_file(lock)
        except OSError as exc:
            raise PlantumlError(f"cannot install PlantUML: {exc}") from None
        if _file_sha256(jar) == PLANTUML_JAR_SHA256:
            return jar
        print(f"md2pdf: downloading PlantUML {PLANTUML_VERSION} to {jar} (once) …",
              file=sys.stderr)
        part = jar + ".part"
        try:
            try:
                _download(PLANTUML_JAR_URL, part, PLANTUML_DOWNLOAD_TIMEOUT)
            except (OSError, ValueError) as exc:  # URLError is an OSError
                raise PlantumlError(
                    f"cannot download {PLANTUML_JAR_URL}: {exc} (check the "
                    "network/proxy, or pass --plantuml-jar with a jar you already "
                    "have)") from None
            found = _file_sha256(part)
            if found != PLANTUML_JAR_SHA256:
                raise PlantumlError(
                    f"the file downloaded from {PLANTUML_JAR_URL} has SHA-256 {found}, "
                    f"expected {PLANTUML_JAR_SHA256}; it was not kept")
            try:
                os.replace(part, jar)
            except OSError as exc:
                raise PlantumlError(f"cannot install PlantUML: {exc}") from None
        finally:
            if os.path.exists(part):
                os.unlink(part)
    return jar


_plantuml_resolved: dict = {}  # jar asked for -> (java, jar) or PlantumlError


def get_plantuml(jar: str | None = None) -> tuple[str, str]:
    """The `java` and the jar to render with, resolved once per process.

    *jar* is the path given with --plantuml-jar: used as it is, not checked.
    """
    if jar not in _plantuml_resolved:
        try:
            java = shutil.which("java")
            if java is None:
                raise PlantumlError("java not found (PlantUML needs a Java runtime)")
            if jar is not None and not os.path.isfile(jar):
                raise PlantumlError(f"--plantuml-jar: no such file: {jar}")
            _plantuml_resolved[jar] = (java, jar if jar is not None else pinned_plantuml())
        except PlantumlError as exc:
            _plantuml_resolved[jar] = exc
    found = _plantuml_resolved[jar]
    if isinstance(found, PlantumlError):
        raise found
    return found


PLANTUML_BLOCK_RE = re.compile(
    r"^```(?:plantuml|puml)(?:[ \t]+([^\n]*?))?[ \t]*\n(.*?)\n```",
    re.MULTILINE | re.DOTALL,
)


def _warn_plantuml_option(token: str, why: str) -> None:
    print(f"Warning: ignoring plantuml block option '{token}': {why}", file=sys.stderr)


def parse_plantuml_block_options(info: str | None) -> dict[str, str]:
    """The theme=, scale= and page= set by the words after ```plantuml."""
    options, rest = split_block_options(info)
    for key in ("tree", "art"):
        if key in options:
            _warn_plantuml_option(f"{key}={options.pop(key)}", "not a diagram option")
    for tok in rest:
        key, sep, value = tok.partition("=")
        if not sep:
            _warn_plantuml_option(tok, "expected KEY=VALUE")
        elif key != "theme":
            _warn_plantuml_option(tok, "unknown option, choose from theme=, scale=, page=")
        elif not _PLANTUML_THEME_RE.match(value):
            _warn_plantuml_option(tok, "not a theme name")
        else:
            options["theme"] = value
    return options


def plantuml_document(source: str) -> tuple[str, int]:
    """*source* as a complete PlantUML description, and the lines added before it.

    A block may hold the body alone: @startuml and @enduml are then added.
    """
    for line in source.split("\n"):
        if line.strip():
            if line.lstrip().startswith("@start"):
                return source + "\n", 0
            break
    return f"@startuml\n{source}\n@enduml\n", 1


def _plantuml_reason(stderr: str, added_lines: int = 0) -> str:
    # In pipe mode PlantUML prints "ERROR", a line index, the message, then
    # "Error line N in standard input"; a JVM failure prints something else.
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    message = None
    if "ERROR" in lines:
        after = lines[lines.index("ERROR") + 1:]
        if len(after) >= 2 and after[0].isdigit():
            message = after[1]
    where = None
    for line in lines:
        found = re.match(r"Error line (\d+) in ", line)
        if found:
            where = max(1, int(found[1]) - added_lines)
    if message:
        return f"line {where}: {message}" if where else message
    for line in lines:
        if "Error" in line or "Exception" in line:
            return line
    return lines[-1] if lines else "no error message"


def render_plantuml_svg(java: str, jar: str, source: str, theme: str | None = None) -> str:
    """Render one diagram to SVG; raise PlantumlError on failure."""
    # A JVM start per diagram is the cost this cache removes.
    cached = cached_text(
        "plantuml", [PLANTUML_VERSION, jar, theme, source],
        lambda: _render_plantuml_svg_uncached(java, jar, source, theme))
    if cached is None:
        raise PlantumlError("PlantUML produced nothing")
    return cached


def _render_plantuml_svg_uncached(java: str, jar: str, source: str,
                                  theme: str | None) -> str:
    document, added = plantuml_document(source)
    # A short-lived JVM: the quick compiler and the simple collector halve its
    # CPU time, which matters with several diagrams rendered at once.
    cmd = [java, "-XX:+IgnoreUnrecognizedVMOptions", "-XX:TieredStopAtLevel=1",
           "-XX:+UseSerialGC", "-Djava.awt.headless=true",
           "-DPLANTUML_SECURITY_PROFILE=SANDBOX", "-jar", jar, "-pipe", "-tsvg", "-charset", "UTF-8", "-nometadata"]
    if theme:
        cmd += ["-theme", theme]
    try:
        result = subprocess.run(cmd, input=document.encode("utf-8"), capture_output=True,
                                timeout=PLANTUML_RENDER_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        raise PlantumlError(f"PlantUML timed out after {PLANTUML_RENDER_TIMEOUT} s") from None
    except OSError as exc:
        raise PlantumlError(f"PlantUML failed: {exc}") from None
    svg = result.stdout.decode("utf-8", "replace")
    # A description with an error still gives an SVG: a picture of the error.
    if result.returncode != 0 or "<svg" not in svg[:200]:
        raise PlantumlError(_plantuml_reason(result.stderr.decode("utf-8", "replace"), added))
    return svg_for_weasyprint(svg)


# --- PlantUML through a server -------------------------------------------------
#
# --plantuml-server URL renders the diagrams with a PlantUML server instead of
# the local jar: the source of each diagram is sent to that server, and only
# when the option is given. The protocol is the one of every PlantUML server:
# GET <URL>/svg/<source, deflated and written in PlantUML's base 64>.

PLANTUML_SERVER_TIMEOUT = 60
PLANTUML_SERVER_HEADER_ENV = "MD2PDF_PLANTUML_SERVER_HEADER"
_PLANTUML_BASE64 = bytes.maketrans(
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",
    b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_")


def plantuml_encode(document: str) -> str:
    """The form of a PlantUML description that goes in a server URL."""
    deflate = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = deflate.compress(document.encode("utf-8")) + deflate.flush()
    data += b"\0" * (-len(data) % 3)   # as PlantUML does: no '=' in the URL
    return base64.b64encode(data).translate(_PLANTUML_BASE64).decode("ascii")


def plantuml_with_theme(document: str, theme: str | None) -> str:
    """*document* with a `!theme` line after its @start line."""
    if not theme:
        return document
    lines = document.split("\n")
    for i, line in enumerate(lines):
        if line.strip():
            lines.insert(i + 1, f"!theme {theme}")
            break
    return "\n".join(lines)


def plantuml_server_header() -> tuple[str, str] | None:
    """The `Name: value` header of MD2PDF_PLANTUML_SERVER_HEADER, if set.

    For a server that wants a token. Its value is never printed.
    """
    raw = os.environ.get(PLANTUML_SERVER_HEADER_ENV, "").strip()
    if not raw:
        return None
    name, sep, value = raw.partition(":")
    if not sep or not re.fullmatch(r"[A-Za-z0-9-]+", name.strip()) or not value.strip() \
            or "\n" in value or "\r" in value:
        raise PlantumlError(f"{PLANTUML_SERVER_HEADER_ENV} must be 'Name: value'")
    return name.strip(), value.strip()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # A redirect is reported, not followed: the diagram and the header of
    # MD2PDF_PLANTUML_SERVER_HEADER go to the server that was named, no other.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _plantuml_server_get(url: str, header: tuple[str, str] | None) -> tuple[int, dict, bytes]:
    """GET *url*: status, headers and body, also for an HTTP error status."""
    request = urllib.request.Request(url, headers={"User-Agent": "md2pdf"})
    if header:
        request.add_header(*header)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=PLANTUML_SERVER_TIMEOUT) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        with exc:
            return exc.code, dict(exc.headers), exc.read()


def _server_refusal(status: int, headers: dict, added_lines: int) -> str:
    low = {k.lower(): v for k, v in headers.items()}
    message = low.get("x-plantuml-diagram-error")
    if message:
        line = low.get("x-plantuml-diagram-error-line", "")
        if line.isdigit():
            return f"line {max(1, int(line) - added_lines)}: {message}"
        return message
    if status in (301, 302, 303, 307, 308):
        return (f"the server redirects to {low.get('location', 'another address')}, "
                "which is not followed: give --plantuml-server the address the "
                "server itself answers at (it often ends with /plantuml)")
    if status == 414:
        return "the diagram is too long for a URL of this server"
    if status in (401, 403):
        return (f"the server refused the request (HTTP {status}); a token can be "
                f"given as 'Name: value' in {PLANTUML_SERVER_HEADER_ENV}")
    return f"the server answered HTTP {status}"


def render_plantuml_server(server: str, source: str, theme: str | None = None,
                           header: tuple[str, str] | None = None) -> str | bytes:
    """Render one diagram with a PlantUML server: its SVG, or PNG bytes from a
    server that has no SVG; raise PlantumlError on failure."""
    document, added = plantuml_document(source)
    encoded = plantuml_encode(plantuml_with_theme(document, theme))
    added += 1 if theme else 0
    base = server.rstrip("/")
    try:
        status, headers, body = _plantuml_server_get(f"{base}/svg/{encoded}", header)
        if status == 200 and b"<svg" in body[:300]:
            return svg_for_weasyprint(body.decode("utf-8", "replace"))
        if status in (200, 404, 415, 501):
            # No SVG there (an error page or something else): ask for a PNG.
            status, headers, body = _plantuml_server_get(f"{base}/png/{encoded}", header)
            if status == 200 and png_size(body):
                return body
            if status == 200:
                raise PlantumlError(f"{base} did not answer with a diagram: "
                                    "is it the address of a PlantUML server?")
    except (OSError, ValueError) as exc:  # URLError and timeouts are OSErrors
        reason = getattr(exc, "reason", None) or exc
        raise PlantumlError(f"cannot reach {base}: {reason}") from None
    raise PlantumlError(_server_refusal(status, headers, added))


def plantuml_png_html(png: bytes, page: str | None = None) -> str:
    """The block for a diagram a server could only give as a PNG."""
    return on_page(f'<div class="dot-diagram plantuml-diagram">'
                   f'<img src="{png_datauri(png)}" alt="PlantUML diagram"/></div>', page)


_SVG_GRADIENT_RE = re.compile(
    r'<(linearGradient|radialGradient)\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</\1>', re.DOTALL)
_SVG_STOP_COLOR_RE = re.compile(r'stop-color\s*[=:]\s*"?\s*#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b')


def flatten_svg_gradients(svg: str) -> str:
    """Paint with the mean colour of a gradient wherever the SVG uses one.

    weasyprint loses the fill of some shapes painted with a gradient shared
    by several shapes, as PlantUML themes do: a class box then comes out
    white, with its white title on it. A plain colour is always painted.
    """
    colours = {}
    for _tag, ident, body in _SVG_GRADIENT_RE.findall(svg):
        stops = [c if len(c) == 6 else "".join(ch * 2 for ch in c)
                 for c in _SVG_STOP_COLOR_RE.findall(body)]
        if stops:
            mean = [round(sum(int(c[i:i + 2], 16) for c in stops) / len(stops))
                    for i in (0, 2, 4)]
            colours[ident] = "#{:02X}{:02X}{:02X}".format(*mean)
    if not colours:
        return svg
    return re.sub(r"url\(#([^)]+)\)",
                  lambda m: colours.get(m.group(1), m.group(0)), svg)


_SVG_PATH_D_RE = re.compile(r'\bd="([^"]*)"')
_SVG_ARC_RE = re.compile(
    r"A\s*(-?[0-9.]+)[,\s]+(-?[0-9.]+)[,\s]+(-?[0-9.]+)[,\s]+([01])[,\s]+([01])"
    r"[,\s]+(-?[0-9.]+)[,\s]+(-?[0-9.]+)")


def _straighten_zero_radius_arcs(path: str) -> str:
    def replace(match):
        if float(match[1]) and float(match[2]):
            return match[0]
        return f"L{match[6]},{match[7]}"
    return _SVG_ARC_RE.sub(replace, path)


def straighten_svg_arcs(svg: str) -> str:
    """Draw the zero-radius arcs of a path as the straight lines they are.

    An arc with a null radius is a straight line in SVG, and PlantUML writes
    one in the outline of every note it draws: `A0,0 0 0 0 x,y`. weasyprint
    renders that degenerate arc as a real curve, which folds the outline of
    the note over its text and makes a folded envelope of it. A line is what
    the other renderers draw, and it is what the specification asks for.
    """
    return _SVG_PATH_D_RE.sub(
        lambda match: f'd="{_straighten_zero_radius_arcs(match[1])}"', svg)


def svg_for_weasyprint(svg: str) -> str:
    """The SVG as weasyprint should have read it."""
    return flatten_svg_gradients(straighten_svg_arcs(svg))


def svg_size_px(svg: str) -> tuple[float, float] | None:
    """Width and height from the root element of an SVG sized in pixels."""
    root = svg[svg.find("<svg"):]
    root = root[:root.find(">") + 1]
    width = re.search(r'\bwidth="([\d.]+)(?:px)?"', root)
    height = re.search(r'\bheight="([\d.]+)(?:px)?"', root)
    if not (width and height) or float(width[1]) <= 0 or float(height[1]) <= 0:
        return None
    return float(width[1]), float(height[1])


def plantuml_img_html(svg: str, scale: str = "fit", page: str | None = None) -> str:
    """The block for a rendered diagram: at its own size, or shrunk to the page.

    With scale `none` it keeps its size even when larger than the page.
    """
    size = svg_size_px(svg)
    style = ""
    if size:
        width_pt, height_pt = size[0] * 0.75, size[1] * 0.75
        box = page_content_pt(page)
        factor = min(1.0, box[0] / width_pt, box[1] / height_pt)
        if scale == "none":
            style = f' style="width:{width_pt:.1f}pt;max-width:none;max-height:none"'
            if factor < 1.0:
                print("Warning: PlantUML diagram kept at its size (scale=none) is "
                      "larger than the page and is cut", file=sys.stderr)
        else:
            style = f' style="width:{width_pt * factor:.1f}pt"'
            type_pt = PLANTUML_FONT_PX * 0.75 * factor
            if type_pt < PLANTUML_MIN_FONT_PT:
                hint = ("split the diagram" if page == "landscape"
                        else "page=landscape gives it turned pages of its own")
                print(f"Note: PlantUML diagram shown at {factor * 100:.0f}% to fit the "
                      f"page, its text is about {type_pt:.1f} pt; {hint}", file=sys.stderr)
            _verbose(f"PlantUML diagram of {size[0]:.0f}x{size[1]:.0f} px shown at "
                     f"{factor * 100:.0f}%"
                     + (" on landscape pages" if page == "landscape" else ""))
    return on_page(
        f'<div class="dot-diagram plantuml-diagram">'
        f'<img src="{box_art_svg_data_uri(svg)}" alt="PlantUML diagram"{style}/></div>',
        page)


def preprocess_plantuml_blocks(text: str, use_plantuml: bool = True,
                               cli_theme: str | None = None,
                               jar: str | None = None,
                               server: str | None = None) -> str:
    """Replace ```plantuml ... ``` blocks with rendered images or a fallback code block.

    With *server*, the diagrams are rendered by that PlantUML server instead
    of the local jar.
    """
    blocks = _top_level_matches(PLANTUML_BLOCK_RE, text) if use_plantuml else []
    if not blocks:
        return text
    java = jar_path = header = None
    try:
        if server:
            header = plantuml_server_header()
        else:
            java, jar_path = get_plantuml(jar)
    except PlantumlError as exc:
        print(f"Warning: PlantUML diagrams left as code: {exc}", file=sys.stderr)
        return _sub_top_level(PLANTUML_BLOCK_RE,
                              lambda m: f"```plantuml\n{m.group(2)}\n```", text)
    if server:
        _verbose(f"PlantUML: the source of {len(blocks)} diagram(s) is sent to {server}"
                 + (f", with the header of {PLANTUML_SERVER_HEADER_ENV}" if header else ""))
    else:
        _verbose(f"PlantUML: {len(blocks)} diagram(s) rendered by {java} -jar {jar_path}"
                 + ("" if jar is None else " (given with --plantuml-jar, not checked)"))

    jobs = []
    for m in blocks:
        options = parse_plantuml_block_options(m.group(1))
        options.setdefault("theme", cli_theme)
        jobs.append((m.group(2), options))

    def render(job):
        source, options = job
        started = time.monotonic()
        try:
            if server:
                return render_plantuml_server(server, source, options["theme"], header), \
                    time.monotonic() - started
            return render_plantuml_svg(java, jar_path, source, options["theme"]), \
                time.monotonic() - started
        except PlantumlError as exc:
            return exc, time.monotonic() - started

    # One JVM (or one request) per diagram, a few at a time: starting the
    # JVM is most of the cost.
    workers = max(1, min(PLANTUML_MAX_PARALLEL, len(jobs), os.cpu_count() or 1))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(render, jobs))

    # One warning per reason: an unreachable server fails every diagram alike.
    failures: dict[str, list[int]] = {}
    for number, (outcome, _seconds) in enumerate(results, 1):
        if isinstance(outcome, PlantumlError):
            failures.setdefault(str(outcome), []).append(number)
    for reason, numbers in failures.items():
        which = (f"diagram {numbers[0]}" if len(numbers) == 1
                 else "diagrams " + ", ".join(map(str, numbers)))
        print(f"Warning: PlantUML {which} left as code: {reason}", file=sys.stderr)

    replacements = []
    for number, ((source, options), (outcome, seconds)) in enumerate(zip(jobs, results), 1):
        if isinstance(outcome, PlantumlError):
            replacements.append(f"```plantuml\n{source}\n```")
            continue
        _verbose(f"PlantUML diagram {number} rendered in {seconds:.1f} s"
                 + (f", theme {options['theme']}" if options["theme"] else ""))
        if isinstance(outcome, bytes):
            _verbose(f"PlantUML diagram {number}: the server has no SVG, PNG used")
            replacements.append(plantuml_png_html(outcome, options.get("page")))
            continue
        replacements.append(
            plantuml_img_html(outcome, options.get("scale", "fit"), options.get("page")))
    remaining = iter(replacements)
    return _sub_top_level(PLANTUML_BLOCK_RE, lambda m: next(remaining), text)


# --- Syntax highlighting -------------------------------------------------------

HIGHLIGHT_STYLES = ("pygments", "tango", "espresso", "zenburn", "kate",
                    "monochrome", "breezedark", "haddock")
HIGHLIGHT_DEFAULT_STYLE = "pygments"
HIGHLIGHT_TIMEOUT = 30
HIGHLIGHT_NEW_FLAG_VERSION = (3, 8)  # first pandoc with --syntax-highlighting

_pandoc_version: list = []  # [version tuple or None], read once per process


def _read_pandoc_version() -> tuple | None:
    try:
        proc = subprocess.run([bundle_tool("pandoc"), "--version"], capture_output=True,
                              text=True, encoding="utf-8", timeout=HIGHLIGHT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    m = re.match(r"\S+\s+(\d+(?:\.\d+)*)", (proc.stdout or "").strip())
    return tuple(int(n) for n in m.group(1).split(".")) if m else None


def pandoc_highlight_args(style: str | None) -> list[str]:
    """pandoc flags for the style (None = highlighting off), by pandoc version."""
    if not _pandoc_version:
        _pandoc_version.append(_read_pandoc_version())
    version = _pandoc_version[0]
    if version is not None and version[:2] >= HIGHLIGHT_NEW_FLAG_VERSION:
        return [f"--syntax-highlighting={style or 'none'}"]
    return ["--no-highlight"] if style is None else [f"--highlight-style={style}"]


HIGHLIGHT_TOKEN_CLASSES = {
    "Alert": "al", "Annotation": "an", "Attribute": "at", "BaseN": "bn",
    "BuiltIn": "bu", "ControlFlow": "cf", "Char": "ch", "Constant": "cn",
    "Comment": "co", "CommentVar": "cv", "Documentation": "do",
    "DataType": "dt", "DecVal": "dv", "Error": "er", "Extension": "ex",
    "Float": "fl", "Function": "fu", "Import": "im", "Information": "in",
    "Keyword": "kw", "Operator": "op", "Other": "ot", "Preprocessor": "pp",
    "SpecialChar": "sc", "SpecialString": "ss", "String": "st",
    "Variable": "va", "VerbatimString": "vs", "Warning": "wa",
}


class HighlightError(Exception):
    """Why the highlighting stylesheet could not be built."""


def _highlight_declarations(spec: dict) -> list[str]:
    decls = []
    if spec.get("text-color"):
        decls.append(f"color: {spec['text-color']};")
    if spec.get("background-color"):
        decls.append(f"background-color: {spec['background-color']};")
    if spec.get("bold"):
        decls.append("font-weight: bold;")
    if spec.get("italic"):
        decls.append("font-style: italic;")
    if spec.get("underline"):
        decls.append("text-decoration: underline;")
    return decls


def highlight_css(style: str) -> str:
    """CSS colouring pandoc's highlighted code for *style*.

    Built from `pandoc --print-highlight-style` rather than pandoc's own
    `$highlighting-css$`, which carries properties WeasyPrint warns about
    (user-select, overflow) and print rules that break our line layout.
    """
    try:
        result = subprocess.run(
            [bundle_tool("pandoc"), f"--print-highlight-style={style}"],
            capture_output=True, text=True, encoding="utf-8", timeout=HIGHLIGHT_TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HighlightError(f"pandoc --print-highlight-style failed: {exc}") from None
    if result.returncode != 0:
        reason = result.stderr.strip() or f"exit status {result.returncode}"
        raise HighlightError(f"pandoc --print-highlight-style failed: {reason}")
    try:
        theme = json.loads(result.stdout)
    except ValueError as exc:
        raise HighlightError(f"invalid highlight style JSON: {exc}") from None
    if not isinstance(theme, dict):
        raise HighlightError("invalid highlight style JSON: not an object")

    rules = []
    block = []
    if theme.get("background-color"):
        block.append(f"background: {theme['background-color']};")
    if theme.get("text-color"):
        block.append(f"color: {theme['text-color']};")
    if block:
        rules.append(f"pre.sourceCode {{ {' '.join(block)} }}")
    styles = theme.get("text-styles")
    if isinstance(styles, dict):
        for name, cls in HIGHLIGHT_TOKEN_CLASSES.items():
            spec = styles.get(name)
            if isinstance(spec, dict):
                decls = _highlight_declarations(spec)
                if decls:
                    rules.append(f"code span.{cls} {{ {' '.join(decls)} }}")
    return "\n".join(rules) + "\n"


_HTML_TAGS = ("html|head|body|div|span|p|a|ul|ol|li|table|tr|td|th|script|"
              "style|form|input|button|h[1-6]")

_LANGUAGE_CLUES = (
    ("diff", (
        re.compile(r"^diff --git ", re.M),
        re.compile(r"\AFrom [0-9a-f]{40} "),
        re.compile(r"^--- a/.*\n\+\+\+ b/", re.M),
        re.compile(r"^@@ -\d+(,\d+)? \+\d+(,\d+)? @@", re.M),
    )),
    ("xml", (re.compile(r"\A\s*<\?xml"),)),
    ("html", (
        re.compile(r"\A\s*<(!DOCTYPE\s+html|html)\b", re.I),
        re.compile(rf"<({_HTML_TAGS})\b[^>]*>(?s:.*)</\1\s*>", re.I),
    )),
    ("cmake", (re.compile(
        r"^\s*(cmake_minimum_required|add_executable|add_library|target_\w+|"
        r"find_package|add_subdirectory)\s*\(", re.M | re.I),)),
    ("makefile", (
        re.compile(r"^\.PHONY\s*:", re.M),
        re.compile(r"^[^\s:=#][^:=\n]*:(?!=).*\n\t", re.M),
    )),
    ("bash", (
        re.compile(r"\A#!\S*?(/|\s)(ba|da|z)?sh\b"),
        re.compile(r"^[ \t]*(fi|done|esac)[ \t]*$", re.M),
    )),
    ("cpp", (
        re.compile(r"std::"),
        re.compile(r"^\s*#\s*include\s*<[\w/]+>", re.M),
        re.compile(r"\btemplate\s*<"),
        re.compile(r"\bnamespace\s+\w+"),
        re.compile(r"\bnullptr\b"),
        re.compile(r"^\s*(public|private|protected)\s*:\s*$", re.M),
    )),
    ("c", (
        re.compile(r'^\s*#\s*include\s*(<[\w/.]+\.h>|"[^"\n]+")', re.M),
        re.compile(r"^\s*#\s*define\s", re.M),
        re.compile(r"\bint\s+main\s*\("),
    )),
    ("javascript", (
        re.compile(r"\bconsole\.\w"),
        re.compile(r"\brequire\s*\("),
        re.compile(r"^\s*import\b.*\bfrom\s+['\"]", re.M),
        re.compile(r"^\s*export\s+(default|const|function)\b", re.M),
        re.compile(r"\bdocument\.\w"),
        re.compile(r"\A(?=(?s:.*)=>)(?=(?s:.*)\b(?:const|let)\s+\w)"),
    )),
)


def _looks_like_shell_session(code: str) -> bool:
    lines = [ln for ln in code.splitlines() if ln.strip()]
    prompts = sum(1 for ln in lines if ln.startswith(("$ ", "# ")))
    return bool(lines) and prompts * 2 >= len(lines)


def guess_language(code: str) -> str | None:
    """Pandoc language name for an untagged code block, or None.

    Conservative: a language is returned only on a strong clue, tried in a
    fixed order (diff first, since a patch embeds other languages; C++
    before C, since C++ code also includes .h headers).
    """
    for language, clues in _LANGUAGE_CLUES:
        if any(clue.search(code) for clue in clues):
            return language
        if language == "bash" and _looks_like_shell_session(code):
            return language
    return None


# A pandoc fenced block: an opening run of 3+ backticks or tildes ("fence"),
# the info string, an optional body (lazy, so an empty block ends at its own
# closing fence) and a closing run of the same character, at least as long.
FENCE_BLOCK_RE = re.compile(
    r"^(?P<fence>(?P<ch>[`~])(?P=ch){2,})(?!(?P=ch))(?P<info>[^\n]*)\n"
    r"(?P<body>.*?\n)??(?P=fence)(?P=ch)*[ \t]*$",
    re.MULTILINE | re.DOTALL,
)


def preprocess_code_languages(text: str) -> str:
    """Tag untagged fenced code blocks with their guessed language.

    Every fenced block is matched (tagged ones too) so that scanning stays
    in step with the fences: a tagged block's closing fence is never taken
    for the opening of an untagged one.
    """
    def replace(m: re.Match) -> str:
        if m.group("info").strip():
            return m.group(0)
        language = guess_language(m.group("body") or "")
        if VERBOSE:
            first = (m.group("body") or "").strip().split("\n")[0][:40]
            _verbose(f"Untagged code block starting with '{first}': "
                     + (f"highlighted as {language}" if language else "no language guessed, left plain"))
        if language is None:
            return m.group(0)
        end = len(m.group("fence"))
        return m.group("fence") + language + m.group(0)[end + len(m.group("info")):]
    return FENCE_BLOCK_RE.sub(replace, text)


# --- Math formulas ---
#
# pandoc parses $…$ and $$…$$ as Math nodes. WeasyPrint runs no JavaScript,
# so md2pdf renders them itself: the markdown goes through pandoc's JSON AST,
# the distinct formulas are rendered in one batch (MathJax, or latex +
# dvisvgm) and each Math node becomes an <img> holding the SVG, sized in ex
# so it follows the surrounding font. Any failure leaves the formula as TeX
# source, with a warning.

MATH_ENGINES = ("mathjax", "latex", "none")
MATH_DEFAULT_ENGINE = "mathjax"
MATH_TIMEOUT = 120

MathItem = tuple[str, bool]  # (TeX source, display)


class MathError(Exception):
    """Why an engine could not render the formulas."""


def _warn_bad_formula(tex: str, reason: str) -> None:
    print(f"Warning: formula left as TeX source ({reason}): {tex.strip()}", file=sys.stderr)


def _warn_latex_rejected(tex: str, reason: str) -> None:
    print(f"Warning: LaTeX rejected formula ({reason}), using MathJax: {tex.strip()}",
          file=sys.stderr)


def _walk_math(node, fn):
    """Return *node* with every pandoc Math element replaced by fn(element)."""
    if isinstance(node, dict):
        if node.get("t") == "Math":
            return fn(node)
        return {key: _walk_math(value, fn) for key, value in node.items()}
    if isinstance(node, list):
        return [_walk_math(value, fn) for value in node]
    return node


def _math_item(node: dict) -> MathItem:
    kind, tex = node["c"]
    return tex, kind["t"] == "DisplayMath"


def collect_math(ast) -> list[MathItem]:
    """The distinct formulas of a pandoc JSON AST, in document order."""
    found: dict[MathItem, None] = {}

    def visit(node):
        found.setdefault(_math_item(node), None)
        return node

    _walk_math(ast, visit)
    return list(found)


def math_source_html(tex: str, display: bool) -> str:
    code = f'<code class="math-source">{html.escape(tex.strip())}</code>'
    return f'<span class="math display">{code}</span>' if display else code


def math_img_html(svg: str, tex: str, display: bool,
                  width_ex: float, height_ex: float, depth_ex: float) -> str:
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    img = (f'<img class="math" src="data:image/svg+xml;base64,{data}" '
           f'alt="{html.escape(tex.strip())}" '
           f'style="width:{width_ex:.3f}ex;height:{height_ex:.3f}ex;'
           f'vertical-align:{-depth_ex:.3f}ex">')
    return f'<span class="math display">{img}</span>' if display else img


def replace_math(ast, rendered: dict[MathItem, str | None]):
    """Return *ast* with each Math element replaced by raw HTML: its
    rendering, or its TeX source when it has none."""
    def swap(node):
        item = _math_item(node)
        snippet = rendered.get(item) or math_source_html(*item)
        return {"t": "RawInline", "c": ["html", snippet]}

    return _walk_math(ast, swap)


MATHJAX_VERSION = "3.2.2"

# Reads [{"tex", "display"}] on stdin, writes [{"svg"} | {"error"}] on stdout.
# 'noundefined' is left out so an unknown macro is an error, not red text;
# fontCache "none" makes every SVG self-contained.
MATHJAX_SCRIPT = r"""
const {mathjax} = require('mathjax-full/js/mathjax.js');
const {TeX} = require('mathjax-full/js/input/tex.js');
const {SVG} = require('mathjax-full/js/output/svg.js');
const {liteAdaptor} = require('mathjax-full/js/adaptors/liteAdaptor.js');
const {RegisterHTMLHandler} = require('mathjax-full/js/handlers/html.js');
const {AllPackages} = require('mathjax-full/js/input/tex/AllPackages.js');
const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const doc = mathjax.document('', {
  InputJax: new TeX({
    packages: AllPackages.filter(p => !['bussproofs', 'noundefined'].includes(p)),
    formatError: (jax, err) => { throw err; },
  }),
  OutputJax: new SVG({fontCache: 'none'}),
});
let input = '';
process.stdin.on('data', d => input += d);
process.stdin.on('end', () => {
  const out = JSON.parse(input).map(({tex, display}) => {
    try {
      return {svg: adaptor.innerHTML(doc.convert(tex, {display}))};
    } catch (e) {
      return {error: String(e.message || e)};
    }
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def mathjax_dir() -> str:
    return os.path.join(data_home(), "md2pdf", f"mathjax-{MATHJAX_VERSION}")


def _mathjax_version(root: str) -> str | None:
    try:
        with open(os.path.join(root, "node_modules", "mathjax-full", "package.json"),
                  encoding="utf-8") as f:
            return json.load(f).get("version")
    except (OSError, ValueError, AttributeError):
        return None


def pinned_mathjax() -> str:
    """Return the pinned mathjax-full's install root, installing it on first use."""
    root = mathjax_dir()
    if _mathjax_version(root) != MATHJAX_VERSION:
        _npm_pinned(root, "mathjax-full", "mathjax-full", MATHJAX_VERSION,
                    lambda: _mathjax_version(root), MathError, {}, MERMAID_INSTALL_TIMEOUT)
    return root


_mathjax_resolved: list = []  # [root] or [MathError], resolved once per process


def get_mathjax() -> str:
    if not _mathjax_resolved:
        try:
            _mathjax_resolved.append(pinned_mathjax())
        except MathError as exc:
            _mathjax_resolved.append(exc)
    if isinstance(_mathjax_resolved[0], MathError):
        raise _mathjax_resolved[0]
    return _mathjax_resolved[0]


def _mathjax_img(svg: str, tex: str, display: bool) -> str | None:
    """The <img> for a MathJax SVG, sized from its root element; None if unsized."""
    root = svg[:svg.find(">") + 1]
    width = re.search(r'\bwidth="([\d.]+)ex"', root)
    height = re.search(r'\bheight="([\d.]+)ex"', root)
    if not (width and height):
        return None
    width_ex = float(width[1])
    align = re.search(r"vertical-align:\s*(-?[\d.]+)ex", root)
    depth = -float(align[1]) if align else 0.0
    return math_img_html(svg, tex, display, width_ex, float(height[1]), depth)


def render_mathjax(items: list[MathItem]) -> dict[MathItem, str | None]:
    """Render formulas with MathJax; None for a formula MathJax rejects.

    Raises MathError when MathJax itself cannot run.
    """
    root = get_mathjax()
    payload = json.dumps([{"tex": tex, "display": display} for tex, display in items])
    try:
        result = subprocess.run(
            ["node", "-e", MATHJAX_SCRIPT], input=payload, capture_output=True, text=True, encoding="utf-8",
            timeout=MATH_TIMEOUT,
            env={**os.environ, "NODE_PATH": os.path.join(root, "node_modules")})
    except subprocess.TimeoutExpired:
        raise MathError(f"MathJax timed out after {MATH_TIMEOUT} s") from None
    except OSError as exc:
        raise MathError(f"cannot run node: {exc}") from None
    if result.returncode != 0:
        raise MathError(f"MathJax failed: {_mermaid_reason(result.stderr)}")
    try:
        answers = json.loads(result.stdout)
    except ValueError:
        answers = None
    if not isinstance(answers, list) or len(answers) != len(items):
        raise MathError("MathJax returned unexpected output")
    rendered: dict[MathItem, str | None] = {}
    for (tex, display), answer in zip(items, answers):
        answer = answer if isinstance(answer, dict) else {}
        svg = answer.get("svg")
        # A hit is remembered with its snippet; an image, not the SVG, is what
        # the document carries, so that is what goes to disk.
        def build(_svg=svg, _tex=tex, _display=display):
            return _mathjax_img(_svg, _tex, _display) if isinstance(_svg, str) else None
        snippet = cached_text("mathjax", [MATHJAX_SVG_VERSION, tex, display], build)
        if snippet is None:
            _warn_bad_formula(tex, answer.get("error") or "no SVG from MathJax")
        rendered[(tex, display)] = snippet
    return rendered


LATEX_PREAMBLE = (
    "\\documentclass{article}\n"
    "\\usepackage{amsmath,amssymb}\n"
    "\\newbox\\mdbox\n"
    "\\begin{document}\n"
)
LATEX_EX_PT = 4.30554  # x-height of Computer Modern at 10pt: LaTeX sizes become ex

_LATEX_ERROR_LINE_RE = re.compile(r"^l\.(\d+)\b", re.MULTILINE)


def _braces_balanced(tex: str) -> bool:
    # An unbalanced formula would make TeX swallow the rest of the batch.
    depth = 0
    for token in re.findall(r"\\.|[{}]", tex, re.DOTALL):
        if token == "{":
            depth += 1
        elif token == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _latex_document(items: list[MathItem], tag: str) -> tuple[str, list[tuple[int, int]]]:
    """The batch document and each formula's first and last line. A formula
    is boxed, measured on the log (the random *tag* keeps the size lines
    distinct from ordinary log output; a formula can still read math.tex and
    forge one, which only changes sizes or makes the batch fall back to
    MathJax) and shipped out as its own page, its baseline raised
    by its depth. The newline before the closing $ keeps a % in the formula
    from commenting it out."""
    parts = [LATEX_PREAMBLE]
    spans = []
    line = LATEX_PREAMBLE.count("\n") + 1
    for tex, display in items:
        snippet = ("\\setbox\\mdbox\\hbox{$" + ("\\displaystyle " if display else "")
                   + tex + "\n$}\\typeout{" + tag
                   + ":\\the\\wd\\mdbox,\\the\\ht\\mdbox,\\the\\dp\\mdbox}"
                   "\\shipout\\hbox{\\raise\\dp\\mdbox\\box\\mdbox}\n")
        last = line + snippet.count("\n") - 1
        spans.append((line, last))
        parts.append(snippet)
        line = last + 1
    parts.append("\\end{document}\n")
    return "".join(parts), spans


def _run_math_tool(cmd: list[str], cwd: str, env: dict | None = None):
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                              timeout=MATH_TIMEOUT, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise MathError(f"{cmd[0]} timed out after {MATH_TIMEOUT} s") from None
    except OSError as exc:
        raise MathError(f"cannot run {cmd[0]}: {exc}") from None


def render_latex(items: list[MathItem]) -> dict[MathItem, str | None]:
    """Render formulas with latex + dvisvgm; None for a formula LaTeX rejects.

    Raises MathError when the tools are missing or the output cannot be
    mapped back to the formulas.
    """
    for tool in ("latex", "dvisvgm"):
        if shutil.which(tool) is None:
            raise MathError(f"'{tool}' not found")
    rendered: dict[MathItem, str | None] = {}
    batch = []
    for item in items:
        if _braces_balanced(item[0]):
            batch.append(item)
        else:
            _warn_latex_rejected(item[0], "unbalanced braces")
            rendered[item] = None
    if not batch:
        return rendered
    tag = "md2pdf-" + secrets.token_hex(8)
    source, spans = _latex_document(batch, tag)
    size_re = re.compile(
        rf"^{re.escape(tag)}:(-?[\d.]+)pt,(-?[\d.]+)pt,(-?[\d.]+)pt$", re.MULTILINE)
    try:
        with tempfile.TemporaryDirectory(prefix="md2pdf-math-") as tmp:
            with open(os.path.join(tmp, "math.tex"), "w", encoding="utf-8") as f:
                f.write(source)
            # No shell escape, no reading or writing outside the directory, and no
            # mktextfm/METAFONT run on a font the formula wrote itself.
            env = {**os.environ, "openin_any": "p", "openout_any": "p",
                   "max_print_line": "1000", "MKTEXTFM": "0", "MKTEXMF": "0",
                   "MKTEXPK": "0", "MKTEXFMT": "0"}
            env.pop("TEXMFOUTPUT", None)
            _run_math_tool(["latex", "-no-shell-escape", "-interaction=nonstopmode",
                            "math.tex"], tmp, env)
            # All specials off: dvisvgm would run a PostScript special unsandboxed.
            # Cache and temp files stay in the work dir, so a timeout kill leaves nothing behind.
            _run_math_tool(["dvisvgm", "--page=1-", "--no-fonts", "--no-specials",
                            "--no-mktexmf", "--bbox=none", "--cache=none", "--tmpdir=.",
                            "-o", "p%p.svg", "math.dvi"],
                           tmp, env)
            try:
                with open(os.path.join(tmp, "math.log"), encoding="utf-8",
                          errors="replace") as f:
                    log = f.read()
            except OSError:
                log = ""
            sizes = size_re.findall(log)
            # %p is zero-padded, so the names sort in page order.
            pages = sorted(n for n in os.listdir(tmp) if n.startswith("p") and n.endswith(".svg"))
            if len(pages) != len(batch) or len(sizes) != len(batch):
                first_error = re.search(r"^! .*", log, re.MULTILINE)
                detail = f": {first_error[0]}" if first_error else ""
                raise MathError(
                    f"LaTeX produced {len(pages)} pages for {len(batch)} formulas{detail}")
            error_lines = [int(n) for n in _LATEX_ERROR_LINE_RE.findall(log)]
            bad = set()
            for n in error_lines:
                owners = [i for i, (first, last) in enumerate(spans) if first <= n <= last]
                if not owners:
                    raise MathError(f"LaTeX error outside the formulas (line {n})")
                bad.update(owners)
            for i, ((tex, display), page, size) in enumerate(zip(batch, pages, sizes)):
                if i in bad:
                    _warn_latex_rejected(tex, "LaTeX error")
                    rendered[(tex, display)] = None
                    continue
                with open(os.path.join(tmp, page), encoding="utf-8") as f:
                    svg = f.read()
                wd, ht, dp = (float(v) for v in size)
                wd, ht = max(0.0, wd), max(0.0, ht)
                w, h = wd * 72 / 72.27, (ht + dp) * 72 / 72.27  # TeX pt to SVG pt
                svg = svg.replace(
                    "<svg ", f"<svg width='{w:.6f}pt' height='{h:.6f}pt' "
                    f"viewBox='0 0 {w:.6f} {h:.6f}' ", 1)
                rendered[(tex, display)] = math_img_html(
                    svg, tex, display, wd / LATEX_EX_PT, (ht + dp) / LATEX_EX_PT,
                    dp / LATEX_EX_PT)
    except OSError as exc:
        raise MathError(f"LaTeX math failed: {exc}") from None
    return rendered


_TAG_RE = re.compile(r"\\tag(\*?)\s*\{([^{}$\\]*)\}")


def _split_tag(tex: str) -> tuple[str, str | None]:
    """Split a single \\tag{…} off *tex*: (body, label), or (tex, None)."""
    found = _TAG_RE.findall(tex)
    if len(found) != 1:
        return tex, None
    star, text = found[0]
    text = text.strip()
    return _TAG_RE.sub("", tex), text if star else f"({text})"


def _with_tag(snippet: str, label: str) -> str:
    """Insert the tag label before the closing </span> of a display wrapper."""
    end = snippet.rfind("</span>")
    tag = f'<span class="math-tag">{html.escape(label)}</span>'
    return snippet[:end] + tag + snippet[end:]


def render_math(items: list[MathItem], engine: str) -> dict[MathItem, str | None]:
    """Render formulas with *engine*; tags of display formulas are added here."""
    bodies: dict[MathItem, tuple[MathItem, str | None]] = {}
    for item in items:
        tex, display = item
        body, label = _split_tag(tex) if display else (tex, None)
        bodies[item] = ((body, display), label) if label is not None else (item, None)
    unique = list(dict.fromkeys(body for body, _ in bodies.values()))
    rendered = _render_math_items(unique, engine)
    if VERBOSE:
        failed = sum(1 for body in unique if rendered.get(body) is None)
        _verbose(f"Math: {len(items)} formula(s), {len(unique)} distinct, asked of "
                 f"{engine}; {len(unique) - failed} rendered, {failed} left as TeX source")
    result = {}
    for item, (body, label) in bodies.items():
        if body not in rendered:
            continue
        snippet = rendered[body]
        result[item] = _with_tag(snippet, label) if label and snippet else snippet
    return result


def _render_math_items(items: list[MathItem], engine: str) -> dict[MathItem, str | None]:
    """Render formulas with *engine*, falling back latex → MathJax → TeX source."""
    if engine == "none" or not items:
        return {}
    if engine == "latex":
        try:
            rendered = render_latex(items)
        except MathError as exc:
            print(f"Warning: LaTeX math rendering unavailable ({exc}), using MathJax",
                  file=sys.stderr)
        else:
            retry = [item for item in items if rendered.get(item) is None]
            if retry:
                _verbose(f"Math: LaTeX could not render {len(retry)} formula(s), "
                         "trying MathJax for them")
                try:
                    rendered.update(render_mathjax(retry))
                except MathError as exc:
                    print(f"Warning: math left as TeX source: {exc}", file=sys.stderr)
            return rendered
    try:
        return render_mathjax(items)
    except MathError as exc:
        print(f"Warning: math left as TeX source: {exc}", file=sys.stderr)
        return {}


def math_ast_path(md_path: str, md_dir: str, engine: str) -> str | None:
    """Write *md_path* as a pandoc JSON AST whose formulas are rendered and
    return its path, or None to convert the markdown itself (no formula, or
    a failure, reported as a warning)."""
    def give_up(reason: str) -> None:
        print(f"Warning: math formulas not rendered: {reason}", file=sys.stderr)

    try:
        result = subprocess.run([bundle_tool("pandoc"), md_path, "-f", PANDOC_READER,
                                 "-t", "json"], capture_output=True,
                                text=True, encoding="utf-8", cwd=md_dir, timeout=MATH_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return give_up(str(exc))
    if result.returncode != 0:
        return give_up(result.stderr.strip() or f"pandoc exited with {result.returncode}")
    try:
        ast = json.loads(result.stdout)
    except ValueError:
        return give_up("pandoc returned an invalid JSON AST")
    items = collect_math(ast)
    if not items:
        return None
    if result.stderr.strip():
        print(result.stderr.strip(), file=sys.stderr)
    ast = replace_math(ast, render_math(items, engine))
    f = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", dir=md_dir, delete=False,
                                         encoding="utf-8") as f:
            json.dump(ast, f)
            return f.name
    except OSError as exc:
        if f is not None:
            try:
                os.unlink(f.name)
            except OSError:
                pass
        return give_up(str(exc))


def preprocess_horizontal_rules(text: str) -> str:
    """Rewrite `---` horizontal rules as `***`, except a leading YAML frontmatter.

    WHY THIS EXISTS, measured 2026-11-10. pandoc's `yaml_metadata_block`
    extension does NOT require the block to be at the top of the document: any
    line that is exactly `---` can OPEN a metadata block. A Markdown document
    that uses `---` as a horizontal rule therefore gets one of two wrong outcomes, and the Markdown
    is valid in both: pandoc fails with "YAML parse exception" and md2pdf leaves
    the PREVIOUS pdf in place, or the
    swallowed span happens to BE valid YAML — a `#` line is a YAML comment, a
    `- item` a sequence — and the content silently DISAPPEARS from the pdf.

    `***` renders as the same horizontal rule and carries no YAML meaning.

    Two things are deliberately left alone:

    - **a leading frontmatter block.** It is legitimate document metadata;
      neutralising it would print it as body text in the pdf.
    - **a setext heading underline** (`Title` on one line, `---` on the next).
      That is a level-2 heading, not a rule, and rewriting it would destroy the
      heading and the table of contents with it. It is told apart by the
      preceding line carrying text.

    Fenced code blocks are skipped too: a `---` inside ``` is content — a YAML
    or diff excerpt the document means to show — not a rule.
    """
    lines = text.split("\n")
    start = 0
    # A leading frontmatter: `---` on line 1, up to its closing `---`.
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                start = i + 1
                break
    fence = None
    for i in range(start, len(lines)):
        stripped = lines[i].strip()
        if fence is None:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                fence = stripped[:3]
                continue
        else:
            if stripped.startswith(fence):
                fence = None
            continue
        if stripped != "---":
            continue
        # Setext underline: the previous line carries text, so this is a
        # heading, not a rule.
        if i > start and lines[i - 1].strip():
            continue
        lines[i] = lines[i].replace("---", "***", 1)
    return "\n".join(lines)


def warn_oversized_images(text: str, md_dir: str, page_width_px: int = 643) -> None:
    """Warn (stderr only) about <img> tags wider than the page content area.

    Purely informational: the CSS already forces max-width:100% so nothing
    overflows the page, but a very large source image will look soft/blurry
    once downscaled -- worth flagging so the source can be shrunk instead.
    """
    try:
        from PIL import Image as PILImage
    except ImportError:
        return

    for m in _IMG_TAG_RE.finditer(text):
        src_m = _SRC_ATTR_RE.search(m.group(1))
        if not src_m:
            continue
        src = src_m.group(1)
        try:
            if src.startswith("data:image/"):
                _, b64data = src.split(",", 1)
                import io
                img_bytes = base64.b64decode(b64data)
                with PILImage.open(io.BytesIO(img_bytes)) as img:
                    w, h = img.size
                src_display = src if len(src) <= 80 else src[:77] + "…"
            else:
                path = src if os.path.isabs(src) else os.path.join(md_dir, src)
                if not os.path.isfile(path):
                    continue
                with PILImage.open(path) as img:
                    w, h = img.size
                src_display = src
        except Exception:
            continue
        if w > page_width_px:
            print(
                f"Note: image wider than the page content area "
                f"({w}×{h} px, page ≈{page_width_px} px), will be downscaled: {src_display}",
                file=sys.stderr,
            )


def frontmatter_title(md_text: str) -> str | None:
    """Return the `title:` of a leading YAML frontmatter, or None.

    Read without a YAML parser on purpose: md2pdf has no YAML dependency, and
    the only key it needs is a scalar at the top level. A value is taken to the
    end of the line, with matching surrounding quotes removed; pandoc handles
    the rest of the block.

    Only a frontmatter that starts on line 1 counts, which is the same rule
    `preprocess_horizontal_rules` applies: a `---` further down is a rule, and
    a setext underline, never metadata.
    """
    lines = md_text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    for line in lines[1:]:
        stripped = line.strip()
        if stripped in ("---", "..."):
            break
        m = re.match(r"^title\s*:\s*(.*)$", stripped)
        if not m:
            continue
        value = m.group(1).strip()
        # A YAML comment is not part of the value; a `#` inside quotes is.
        if value[:1] in ("'", '"'):
            quote = value[0]
            end = value.find(quote, 1)
            if end > 0:
                return value[1:end].strip() or None
        value = re.sub(r"\s+#.*$", "", value).strip()
        return value or None
    return None


def extract_title(md_text: str, fallback: str) -> str:
    """Return the document title: the YAML frontmatter's, else the first `# ` heading.

    The frontmatter wins over a heading because it is the declaration pandoc
    itself would read, and because `--no-title` promises the PDF properties
    keep the title: deriving it from a heading would overwrite a correct title
    with the name of the first section.
    """
    declared = frontmatter_title(md_text)
    if declared:
        return re.sub(r"[`*_]", "", declared).strip()
    m = re.search(r"^#\s+(.+?)\s*$", md_text, re.MULTILINE)
    if m:
        # Strip inline markdown emphasis/code markers for a clean --metadata title
        return re.sub(r"[`*_]", "", m.group(1)).strip()
    return fallback


def pandoc_available() -> bool:
    return shutil.which(bundle_tool("pandoc")) is not None


def pdf_engine_available(engine: str) -> bool:
    return shutil.which(engine) is not None


# The weasyprint every PDF is rendered with. Change it here, and
# only here: the venv directory carries the version, so a new pin builds a new
# venv beside the old one instead of upgrading it in place.
WEASYPRINT_VERSION = "67.0"


def weasyprint_venv_dir() -> str:
    override = os.environ.get("MD2PDF_VENV")
    if override:
        return os.path.abspath(os.path.expanduser(override))
    return os.path.join(data_home(), "md2pdf", f"weasyprint-{WEASYPRINT_VERSION}")


def weasyprint_version(exe: str) -> str | None:
    """Return the version *exe* reports ("WeasyPrint version 67.0"), or None.

    LAUNCHES THE PROGRAM. Under Windows the bundle's weasyprint.exe is a
    PyInstaller onedir bundle: it starts without unpacking anything, but it
    still has to initialise GTK and Pango, so it costs about 0.9 s. Call
    cached_weasyprint_version instead, which pays this only once.
    """
    if not os.access(exe, os.X_OK):
        return None
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"version\s+(\S+)", out.stdout)
    return m.group(1) if out.returncode == 0 and m else None


def bundle_declared_versions() -> dict[str, str]:
    """The components of the bundle and their versions, from its VERSIONS.txt.

    Why this file rather than `weasyprint --version`: the build has already
    run the program, and failed if it did not report WEASYPRINT_VERSION, so
    what it wrote here is the answer we would get back -- for free. That
    matters most under Windows, where the bundle's weasyprint.exe costs about
    0.9 s to start because it initialises GTK and Pango.

    A missing or unreadable VERSIONS.txt gives {}: the caller then falls back
    to asking the program.
    """
    bundle = bundle_dir()
    if bundle is None:
        return {}
    path = os.path.join(bundle, "VERSIONS.txt")
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return {}
    declared: dict[str, str] = {}
    # One component per line, as `name  version  url` (see build.ps1).
    for line in lines:
        parts = line.split()
        if len(parts) >= 2:
            declared.setdefault(parts[0], parts[1])
    return declared


def _version_cache_path(exe: str) -> str:
    return os.path.join(data_home(), "md2pdf", "versions", _version_cache_key(exe) + ".ver")


def _version_cache_key(exe: str) -> str:
    # The path names the entry: two weasyprints must not share a version.
    return hashlib.sha256(os.path.abspath(exe).encode("utf-8", "replace")).hexdigest()[:32]


def _version_from_cache(exe: str, stat: os.stat_result) -> str | None:
    """The version remembered for *exe*, if it is still the same file."""
    try:
        with open(_version_cache_path(exe), encoding="utf-8") as f:
            stamp, key, version = f.read().split("\t", 2)
    except (OSError, ValueError):
        return None
    # A rebuilt or replaced executable must be asked again.
    if stamp != f"{stat.st_size}:{stat.st_mtime_ns}" or key != exe:
        return None
    return version


def _version_to_cache(exe: str, stat: os.stat_result, version: str) -> None:
    path = _version_cache_path(exe)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{stat.st_size}:{stat.st_mtime_ns}\t{exe}\t{version}")
    except OSError:
        pass  # a cache we cannot write is only a cache we will not have


def cached_weasyprint_version(exe: str) -> str | None:
    """The version of *exe*, without launching it when that can be avoided.

    Three sources, cheapest first: the bundle's VERSIONS.txt (the build ran
    the check), a sidecar file whose stamp still matches the executable, and
    finally the program itself, whose answer is then remembered.
    """
    declared = bundle_declared_versions()
    bundled = bundled_weasyprint()
    if bundled is not None and os.path.abspath(exe) == os.path.abspath(bundled):
        if "weasyprint" in declared:
            return declared["weasyprint"]
    try:
        stat = os.stat(exe)
    except OSError:
        return None  # missing or unreadable: the caller reports it
    remembered = _version_from_cache(exe, stat)
    if remembered is not None:
        return remembered
    version = weasyprint_version(exe)
    if version is not None:
        _version_to_cache(exe, stat, version)
    return version


def pinned_weasyprint() -> str:
    """Return the path of the pinned weasyprint, building its venv if needed.

    Never falls back to the weasyprint on the PATH: that fallback is how two
    machines produced different PDFs from the same Markdown.
    """
    bundled = bundled_weasyprint()
    if bundled is not None:
        # Never ran here: VERSIONS.txt carries the version build.ps1 checked.
        found = cached_weasyprint_version(bundled)
        if found != WEASYPRINT_VERSION:
            name = os.path.basename(bundled)
            problem = (f"{name} is missing" if not os.path.isfile(bundled) else
                       f"{name} reports no version, {WEASYPRINT_VERSION} expected"
                       if found is None else
                       f"{name} reports version {found} instead of {WEASYPRINT_VERSION}")
            sys.exit(f"Error: the md2pdf installation in {bundle_dir()} is damaged "
                     f"({problem}); reinstall md2pdf.")
        return bundled
    venv = weasyprint_venv_dir()
    exe = _venv_script(venv, "weasyprint")
    # Cached: the venv's weasyprint is a Python script, whose startup cost is
    # paid again for every run otherwise.
    if cached_weasyprint_version(exe) == WEASYPRINT_VERSION:
        return exe

    os.makedirs(os.path.dirname(venv), exist_ok=True)
    # A venv cannot be built elsewhere and moved (its scripts carry absolute
    # paths), so concurrent md2pdf runs serialise on a lock and the second one
    # finds the venv the first one built.
    with open(venv + ".lock", "w") as lock:
        _lock_file(lock)
        if cached_weasyprint_version(exe) == WEASYPRINT_VERSION:
            return exe
        print(
            f"md2pdf: installing weasyprint {WEASYPRINT_VERSION} in {venv} (once) …",
            file=sys.stderr,
        )
        shutil.rmtree(venv, ignore_errors=True)
        python = _venv_script(venv, "python")
        spec = f"weasyprint=={WEASYPRINT_VERSION}"
        uv = shutil.which("uv")
        if uv:
            steps = [
                [uv, "venv", "--quiet", "--python", sys.executable, venv],
                [uv, "pip", "install", "--quiet", "--python", python, spec],
            ]
        else:
            steps = [
                [sys.executable, "-m", "venv", venv],
                [python, "-m", "pip", "install", "--quiet", spec],
            ]
        for step in steps:
            result = subprocess.run(step, capture_output=True, text=True, encoding="utf-8")
            if result.returncode != 0:
                shutil.rmtree(venv, ignore_errors=True)
                sys.exit(
                    f"Error: could not install weasyprint {WEASYPRINT_VERSION} "
                    f"({' '.join(step[:3])} … failed):\n{result.stderr.strip()}\n"
                    "Check the network/proxy, or pass --pdf-engine=<path> to "
                    "render with another weasyprint (the PDF may then differ)."
                )
        found = weasyprint_version(exe)
        if found != WEASYPRINT_VERSION:
            sys.exit(
                f"Error: {exe} reports version {found!r} after installation, "
                f"expected {WEASYPRINT_VERSION}."
            )
        return exe


# --- PDF outline (bookmarks) ------------------------------------------------
#
# WeasyPrint writes one bookmark per element whose `bookmark-level` is not
# `none`; its default stylesheet gives h1..h6 the levels 1..6 and the element's
# text as the label. md2pdf steers that with CSS (BOOKMARK_CSS below) and, for
# --check-bookmarks, reads the outline back from the file it has just written.
#
# The reader is written here because md2pdf has no Python dependency, and it
# only has to read the PDFs md2pdf produces: WeasyPrint (pydyf) puts every
# non-stream object in compressed object streams, so the outline is not
# greppable. It walks the objects, inflates the object streams, and follows
# /Outlines -> /First -> /Next. It is not a general PDF parser: no encryption,
# no incremental update, no xref repair.

BOOKMARK_TOC_LABEL = "Table of contents"

# The table of contents is bookmarked at the top level: it is a place of the
# document a reader goes back to, and it has no heading of its own to carry a
# bookmark. `bookmark-state: closed` would hide nothing: it has no children.
BOOKMARK_TOC_CSS = f"""\

/* --- bookmarks ------------------------------------------------------------ */
nav#TOC, nav[role="doc-toc"] {{ bookmark-level: 1; bookmark-label: "{BOOKMARK_TOC_LABEL}"; }}
"""

# The title block prints the title that the document's own first heading prints
# again in the body. One bookmark is enough, and the heading's is the one the
# sections nest under.
BOOKMARK_NO_TITLE_BLOCK_CSS = """\
#title-block-header h1.title { bookmark-level: none; }
"""

BOOKMARK_MAX_DEPTH = 6


def bookmark_css(depth: int, title_is_a_heading: bool) -> str:
    """The stylesheet that shapes the outline, for a depth of 0 to 6."""
    css = BOOKMARK_TOC_CSS if depth > 0 else (
        '\nnav#TOC, nav[role="doc-toc"] { bookmark-level: none; }\n')
    if title_is_a_heading or depth == 0:
        css += BOOKMARK_NO_TITLE_BLOCK_CSS
    dropped = [f"h{n}" for n in range(depth + 1, BOOKMARK_MAX_DEPTH + 1)]
    if dropped:
        css += ", ".join(dropped) + " { bookmark-level: none; }\n"
    return css


_PDF_WS = b" \t\r\n\x0c\x00"
_PDF_DELIM = b"()<>[]{}/%"


_PDF_REF_TAIL = re.compile(
    rb"[ \t\r\n\x0c\x00]+(\d+)[ \t\r\n\x0c\x00]+R(?![^ \t\r\n\x0c\x00()<>\[\]{}/%])")


class _PdfRef(tuple):
    """An indirect reference `N G R`, kept apart from a plain number."""


def _pdf_parse(data: bytes, pos: int = 0):
    """Parse one PDF object at `pos`; return (value, position after it).

    Names come back as str with their slash, strings as bytes, dictionaries as
    dict keyed by name, references as _PdfRef((number, generation)).
    """
    n = len(data)
    while pos < n and data[pos] in _PDF_WS:
        pos += 1
    if pos >= n:
        raise ValueError("unexpected end of PDF object")
    c = data[pos:pos + 1]
    if data[pos:pos + 2] == b"<<":
        pos += 2
        out = {}
        while True:
            while pos < n and data[pos] in _PDF_WS:
                pos += 1
            if data[pos:pos + 2] == b">>":
                return out, pos + 2
            key, pos = _pdf_parse(data, pos)
            value, pos = _pdf_parse(data, pos)
            out[key] = value
    if c == b"[":
        pos += 1
        items = []
        while True:
            while pos < n and data[pos] in _PDF_WS:
                pos += 1
            if data[pos:pos + 1] == b"]":
                return items, pos + 1
            value, pos = _pdf_parse(data, pos)
            items.append(value)
    if c == b"/":
        end = pos + 1
        while end < n and data[end] not in _PDF_WS and data[end] not in _PDF_DELIM:
            end += 1
        return data[pos:end].decode("latin-1"), end
    if c == b"(":
        depth, pos, buf = 1, pos + 1, bytearray()
        escapes = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
        while pos < n:
            ch = data[pos:pos + 1]
            if ch == b"\\":
                nxt = data[pos + 1:pos + 2]
                if nxt in escapes:
                    buf += escapes[nxt]
                    pos += 2
                elif nxt.isdigit():
                    end = pos + 2
                    while end < pos + 4 and data[end:end + 1].isdigit():
                        end += 1
                    buf.append(int(data[pos + 1:end], 8) & 0xFF)
                    pos = end
                elif nxt in (b"\n", b"\r"):
                    pos += 3 if data[pos + 1:pos + 3] == b"\r\n" else 2
                else:
                    buf += nxt
                    pos += 2
                continue
            if ch == b"(":
                depth += 1
            elif ch == b")":
                depth -= 1
                if depth == 0:
                    return bytes(buf), pos + 1
            buf += ch
            pos += 1
        raise ValueError("unterminated PDF string")
    if c == b"<":
        end = data.index(b">", pos)
        digits = bytes(b for b in data[pos + 1:end] if b not in _PDF_WS)
        if len(digits) % 2:
            digits += b"0"
        return bytes.fromhex(digits.decode("ascii")), end + 1
    end = pos
    while end < n and data[end] not in _PDF_WS and data[end] not in _PDF_DELIM:
        end += 1
    token = data[pos:end]
    if token in (b"true", b"false"):
        return token == b"true", end
    if token == b"null":
        return None, end
    try:
        number = int(token)
    except ValueError:
        return float(token), end
    # `N G R` is a reference; a lone integer is followed by something else.
    m = _PDF_REF_TAIL.match(data, end)
    if m and number >= 0:
        return _PdfRef((number, int(m.group(1)))), m.end()
    return number, end


# PDFDocEncoding is Latin-1 except in these two ranges (PDF 32000-1, D.2).
# pydyf writes UTF-16, but a PDF assembled from md2pdf's by another tool may
# re-encode a title: pypdf writes an em dash as the single byte 0x84.
_PDFDOC = dict(zip(
    list(range(0x18, 0x20)) + list(range(0x80, 0x9F)) + [0xA0],
    "\u02d8\u02c7\u02c6\u02d9\u02dd\u02db\u02da\u02dc"
    "\u2022\u2020\u2021\u2026\u2014\u2013\u0192\u2044\u2039\u203a\u2212\u2030"
    "\u201e\u201c\u201d\u2018\u2019\u201a\u2122\ufb01\ufb02\u0141\u0152\u0160"
    "\u0178\u017d\u0131\u0142\u0153\u0161\u017e"
    "\u20ac"))


def _pdf_text(raw: bytes) -> str:
    """A PDF text string: UTF-16BE or UTF-8 behind its mark, else PDFDocEncoding."""
    if raw[:2] == b"\xfe\xff":
        return raw[2:].decode("utf-16-be", errors="replace")
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8", errors="replace")
    return "".join(_PDFDOC.get(byte) or chr(byte) for byte in raw)


def _pdf_objects(data: bytes) -> dict[int, object]:
    """Every object of the file, those of the object streams included."""
    objects: dict[int, object] = {}
    for m in re.finditer(rb"(?<![0-9])(\d+)[ \t\r\n]+(\d+)[ \t\r\n]+obj\b", data):
        number = int(m.group(1))
        try:
            value, end = _pdf_parse(data, m.end())
        except (ValueError, IndexError):
            continue
        objects[number] = value
        if not isinstance(value, dict) or value.get("/Type") != "/ObjStm":
            continue
        start = data.find(b"stream", end)
        if start < 0:
            continue
        start += len(b"stream")
        start += 2 if data[start:start + 2] == b"\r\n" else 1
        length = value.get("/Length")
        if not isinstance(length, int):
            continue
        body = data[start:start + length]
        if value.get("/Filter") == "/FlateDecode":
            try:
                body = zlib.decompress(body)
            except zlib.error:
                continue
        elif "/Filter" in value:
            continue
        first, count = value.get("/First"), value.get("/N")
        if not isinstance(first, int) or not isinstance(count, int):
            continue
        header = body[:first].split()
        for index in range(count):
            try:
                inner, offset = int(header[2 * index]), int(header[2 * index + 1])
                objects[inner], _end = _pdf_parse(body, first + offset)
            except (ValueError, IndexError):
                continue
    return objects


def pdf_outline(path: str) -> list[tuple[int, str]]:
    """The outline of a PDF as (level, title) pairs in reading order, level 1
    being the top; an empty list when the file has no outline."""
    with open(path, "rb") as f:
        data = f.read()
    objects = _pdf_objects(data)

    def deref(value):
        seen = 0
        while isinstance(value, _PdfRef) and seen < 32:
            value = objects.get(value[0])
            seen += 1
        return value

    catalog = next((o for o in objects.values()
                    if isinstance(o, dict) and o.get("/Type") == "/Catalog"), None)
    if not catalog:
        return []
    root = deref(catalog.get("/Outlines"))
    if not isinstance(root, dict):
        return []
    flat: list[tuple[int, str]] = []
    visited: set[int] = set()

    def walk(ref, level: int) -> None:
        while isinstance(ref, _PdfRef) and ref[0] not in visited:
            visited.add(ref[0])
            item = deref(ref)
            if not isinstance(item, dict):
                return
            title = deref(item.get("/Title"))
            flat.append((level, _pdf_text(title) if isinstance(title, bytes) else ""))
            walk(item.get("/First"), level + 1)
            ref = item.get("/Next")

    walk(root.get("/First"), 1)
    return flat


def title_is_a_heading(source: str, title: str) -> bool:
    """True when a level-1 heading of the document prints the title itself.

    Compared as md2pdf derives a title from a heading (`extract_title`), so a
    title taken from the first heading always matches, and a frontmatter title
    matches only a heading that says the same thing.
    """
    lines = source.split("\n")
    for index, kind in _fence_scan(lines):
        if kind != "text":
            continue
        m = re.match(r"^#\s+(.+?)\s*#*\s*$", lines[index])
        if m and re.sub(r"[`*_]", "", m.group(1)).strip() == title:
            return True
    return False


class _OutlineOfHtml(html.parser.HTMLParser):
    """The outline WeasyPrint is expected to write for an HTML page: one entry
    per h1..h6 in document order, and one for the table of contents."""

    def __init__(self, depth: int, skip_title_block: bool):
        super().__init__(convert_charrefs=True)
        self.depth = depth
        self.skip_title_block = skip_title_block
        self.entries: list[tuple[int, str]] = []
        self._level = 0
        self._text: list[str] = []
        self._skip = False
        self._in_title_block = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "header" and attributes.get("id") == "title-block-header":
            self._in_title_block = 1
        if tag == "nav" and (attributes.get("id", "").endswith("TOC")
                             or attributes.get("role") == "doc-toc"):
            if self.depth > 0:
                self.entries.append((1, BOOKMARK_TOC_LABEL))
        if re.fullmatch(r"h[1-6]", tag) and not self._level:
            self._level = int(tag[1])
            self._text = []
            self._skip = (self._level > self.depth
                          or (self._in_title_block and self.skip_title_block))

    def handle_endtag(self, tag):
        if tag == "header":
            self._in_title_block = 0
        if self._level and tag == f"h{self._level}":
            if not self._skip:
                self.entries.append((self._level, " ".join("".join(self._text).split())))
            self._level = 0

    def handle_data(self, data):
        if self._level:
            self._text.append(data)


def expected_outline(page: str, depth: int, skip_title_block: bool) -> list[tuple[int, str]]:
    collector = _OutlineOfHtml(depth, skip_title_block)
    collector.feed(page)
    collector.close()
    return collector.entries


def outline_mismatch(expected: list[tuple[int, str]],
                     found: list[tuple[int, str]]) -> str | None:
    """None when the two outlines agree, else a unified diff of them."""
    def lines(outline):
        return [f"{'  ' * (level - 1)}{level} {' '.join(title.split())}"
                for level, title in outline]
    want, got = lines(expected), lines(found)
    if want == got:
        return None
    return "\n".join(difflib.unified_diff(
        want, got, "headings of the document", "bookmarks of the PDF", lineterm=""))


# --- document history, from git ---------------------------------------------
#
# A revision table typed by hand says what its author remembered. --history
# says what was committed: the amendments that changed the sources of a
# document, grouped by released version.
#
# An AMENDMENT is, by default, whatever reached the main line in one step: a
# merge commit together with the commits it brought (a merge request, a pull
# request), or a commit made on the main line itself. That is the unit a
# reviewer approved, and its title was written for a reader. The main line is
# the first-parent chain of HEAD.
#
# Everything is computed from the repository at the time of the conversion and
# nothing is written back into the Markdown: a committed history section would
# change with every commit, including the one that commits it.

HISTORY_DEFAULT_TRAILER = "Doc-Change"
HISTORY_DEFAULT_TITLE = "History"
HISTORY_UNITS = ("merge", "commit")
HISTORY_UNRELEASED = "unreleased"
_GIT_EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


class HistoryError(Exception):
    """The history of a document cannot be established."""


class ShallowHistoryError(HistoryError):
    """The history exists but this clone holds only its end: fetch the rest.

    Unlike a file outside any repository, this one is not converted without
    the section: the history was asked for, and a full clone would give it.
    """


def _git(cwd: str, *args: str, check: bool = True) -> str:
    try:
        result = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args], cwd=cwd,
            capture_output=True)
    except OSError as exc:
        raise HistoryError(f"git cannot be run: {exc}") from None
    if result.returncode != 0:
        if check:
            raise HistoryError(f"git {' '.join(args[:2])} failed: "
                               f"{result.stderr.decode('utf-8', 'replace').strip()}")
        return ""
    # Decoded here, not by subprocess: text mode turns a lone CR into a line
    # break, and a changed line that holds one would be read as two rows.
    return result.stdout.decode("utf-8", "replace")


def _markdown_headings(text: str) -> list[tuple[int, str]]:
    """(line number from 1, plain text) of every ATX heading outside code."""
    lines = text.split("\n")
    found = []
    for index, kind in _fence_scan(lines):
        if kind != "text":
            continue
        m = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", lines[index])
        if m:
            found.append((index + 1, re.sub(r"[`*_]", "", m.group(1)).strip()))
    return found


def _significant_changes(diff: str, ignore: list[re.Pattern]
                         ) -> tuple[dict[str, list[int] | None], set[str]]:
    """The lines an amendment really changed, per file of a `git diff -U0`.

    Returns ({path: [line numbers on the new side]}, {paths it created}), a
    path being present only when at least one changed line is neither blank
    nor matched by `ignore`; None stands for a binary file. A removed line is
    counted at the new-side position it was removed from.
    """
    changes: dict[str, list[int] | None] = {}
    created: set[str] = set()
    path, line, from_nothing = None, 0, False
    # A hunk says how many lines it removes and adds, and that count is what
    # tells its rows from a header: a removed "-- flag" reads "--- flag" and
    # an added "++ x" reads "+++ x", as the two lines that name a file do.
    removed_left = added_left = 0
    for row in diff.split("\n"):
        sign = row[:1]
        if (sign == "-" and removed_left) or (sign == "+" and added_left):
            if sign == "-":
                removed_left -= 1
            else:
                added_left -= 1
            body = row[1:]
            if (path is not None and body.strip()
                    and not any(pattern.search(body) for pattern in ignore)):
                existing = changes.setdefault(path, [])
                if existing is not None:
                    existing.append(line)
            if sign == "+":
                line += 1
            continue
        if sign == "\\":
            continue                       # "\ No newline at end of file"
        removed_left = added_left = 0
        if row.startswith(("+++ ", "--- ")):
            # git ends a name that holds a space with a tab.
            row = row.rstrip("\t")
            if row[4:5] == '"' and row.endswith('"') and len(row) > 5:
                # ...and writes in C quotes a name that holds a quote, a
                # backslash or a control character.
                row = row[:4] + re.sub(
                    r"\\(.)", lambda m: {"t": "\t", "n": "\n", "r": "\r"}.get(m.group(1), m.group(1)),
                    row[5:-1])
        if row.startswith("diff --git "):
            path, from_nothing = None, False
        elif row.startswith("+++ "):
            if row[4:] != "/dev/null":
                path = row[6:] if row[4:6] == "b/" else row[4:]
                if from_nothing:
                    created.add(path)
        elif row.startswith("--- "):
            from_nothing = row[4:] == "/dev/null"
            # A deleted file has no new side: remember its old name.
            if path is None and not from_nothing:
                path = row[6:] if row[4:6] == "a/" else row[4:]
        elif row.startswith("Binary files ") and row.endswith(" differ"):
            m = re.match(r"^Binary files (?:a/)?(.*?) and (?:b/)?(.*?) differ$", row)
            if m:
                changes[m.group(2) if m.group(2) != "/dev/null" else m.group(1)] = None
        elif row.startswith("@@ "):
            m = re.match(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", row)
            if m:
                removed_left = int(m.group(1) or 1)
                line = int(m.group(2)) or 1
                added_left = int(m.group(3) or 1)
    return changes, created & set(changes)


def _trailer_values(messages: str, key: str) -> list[str]:
    """The values of the lines `key: value` of commit messages.

    git takes the last paragraph of a message for its trailers. A forge that
    squashes, or a tool that signs, appends its own after a blank line, and
    the ones written before are then no longer trailers for git: the wording
    of an amendment would be dropped without a word. So a line that starts
    with the key is read wherever it stands. The key is matched whatever its
    case, and a value runs over the indented lines that follow it, both as
    git does.
    """
    opening = re.compile(rf"^{re.escape(key)}[ \t]*:[ \t]*(.*)$", re.IGNORECASE)
    values: list[str] = []
    current: list[str] | None = None
    for line in messages.replace("\x00", "\n\n").split("\n"):
        m = opening.match(line)
        if m:
            current = [m.group(1).strip()]
            values.append("")
        elif current is not None and line[:1] in (" ", "\t") and line.strip():
            current.append(line.strip())
        else:
            current = None
            continue
        values[-1] = " ".join(part for part in current if part)
    return values


def _amendment_identity(message: str, short: str, merge: bool) -> tuple[str, str]:
    """(reference, title) of an amendment, from the message of the commit that
    put it on the main line: the request's number and title where a forge wrote
    them, else the abbreviated commit and its subject."""
    lines = message.strip().split("\n")
    subject = lines[0].strip() if lines else ""
    body = [line.strip() for line in lines[1:] if line.strip()]
    gitlab = re.search(r"^See merge request \S*!(\d+)\s*$", message, re.MULTILINE)
    if gitlab:
        described = [line for line in body if not line.startswith("See merge request ")]
        if merge and re.match(r"^Merge branch ", subject) and described:
            return f"!{gitlab.group(1)}", described[0]
        return f"!{gitlab.group(1)}", subject
    github = re.match(r"^Merge pull request #(\d+) from \S+", subject)
    if github:
        return f"#{github.group(1)}", body[0] if body else subject
    squashed = re.match(r"^(.*\S)\s+\(#(\d+)\)$", subject)
    if squashed:
        return f"#{squashed.group(2)}", squashed.group(1)
    return short, subject


def collect_history(
    paths: list[str],
    *,
    cwd: str = ".",
    unit: str = "merge",
    tags: str | None = None,
    trailer: str = HISTORY_DEFAULT_TRAILER,
    doc_id: str | None = None,
    ignore_lines: list[str] | tuple[str, ...] = (),
    extra: dict[str, list[str]] | None = None,
) -> dict:
    """The history of the document made of `paths` (files or directories,
    relative to `cwd`), newest first. See the comment above for the model."""
    if unit not in HISTORY_UNITS:
        raise HistoryError(f"unknown unit '{unit}'")
    try:
        ignore = [re.compile(pattern) for pattern in ignore_lines]
    except re.error as exc:
        raise HistoryError(f"invalid --history-ignore-line pattern: {exc}") from None
    cwd = os.path.abspath(cwd)
    top = _git(cwd, "rev-parse", "--show-toplevel", check=False).strip()
    if not top:
        raise HistoryError(f"'{cwd}' is not in a git repository")
    if _git(top, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise ShallowHistoryError(
            "the repository is a shallow clone: its history is truncated and "
            "would be printed as if it were complete (fetch with --unshallow, "
            "or clone with full depth)")

    relative = []
    for path in paths:
        rel = os.path.relpath(os.path.abspath(os.path.join(cwd, path)), top)
        if rel.startswith(".."):
            raise HistoryError(f"'{path}' is outside the repository '{top}'")
        relative.append(rel.replace(os.sep, "/"))
    history = {
        "document": doc_id or (relative[0] if relative else ""),
        "paths": relative,
        "unit": unit,
        "head": _git(top, "rev-parse", "-q", "--verify", "HEAD", check=False).strip(),
        "versions": [],
    }
    if not history["head"] or not relative:
        return history

    # Every name the files ever had, so that a rename does not cut the history.
    names = set(relative)
    for rel in relative:
        if not os.path.isdir(os.path.join(top, rel)):
            names.update(name for name in _git(
                top, "log", "--follow", "--name-only", "--format=", "HEAD", "--", rel,
                check=False).split("\n") if name)
    pathspec = sorted(names)
    touching = set(_git(top, "log", "--full-history", "--no-merges", "--format=%H",
                        "HEAD", "--", *pathspec).split())
    if not touching:
        return history

    main_line = []
    for row in _git(top, "log", "--first-parent",
                    "--format=%H%x1f%h%x1f%cs%x1f%P", "HEAD").split("\n"):
        if row:
            sha, short, day, parents = row.split("\x1f")
            main_line.append((sha, short, day, parents.split()))

    candidates = []      # (sha, short, day, first parent, merge?, touching members)
    if unit == "commit":
        on_main = {entry[0]: entry for entry in main_line}
        for row in _git(top, "log", "--full-history", "--no-merges", "--topo-order",
                        "--format=%H%x1f%h%x1f%cs%x1f%P", "HEAD", "--", *pathspec).split("\n"):
            if row:
                sha, short, day, parents = row.split("\x1f")
                first = parents.split()[0] if parents else None
                candidates.append((sha, short, on_main.get(sha, (0, 0, day))[2], first, False, [sha]))
    else:
        for sha, short, day, parents in main_line:
            if len(parents) > 1:
                brought = _git(top, "rev-list", sha, "--not", parents[0]).split()
                members = [commit for commit in brought if commit in touching]
            else:
                members = [sha] if sha in touching else []
            if members:
                candidates.append((sha, short, day, parents[0] if parents else None,
                                   len(parents) > 1, members))

    version_of: dict[str, tuple[str, str | None, str | None]] = {}

    def version(sha: str) -> tuple[str | None, str | None, str | None]:
        if not tags:
            return None, None, None
        released = _git(top, "tag", "--list", tags, "--contains", sha, "--merged", "HEAD",
                        "--sort=version:refname").split("\n")[0].strip()
        if not released:
            return HISTORY_UNRELEASED, None, None
        if released not in version_of:
            # The tagger's date for an annotated tag, the commit's for a
            # lightweight one: the day the release was made.
            version_of[released] = (
                re.sub(r"^[^0-9]*", "", released) or released, released,
                _git(top, "for-each-ref", "--format=%(creatordate:short)",
                     f"refs/tags/{released}").strip())
        return version_of[released]

    headings_at: dict[tuple[str, str], list[tuple[int, str]]] = {}
    source_at: dict[tuple[str, str], str] = {}
    groups: dict[str | None, dict] = {}
    for sha, short, day, first_parent, merge, members in candidates:
        diff = _git(top, "diff", "--no-color", "--no-ext-diff", "-w", "-M", "-U0",
                    "--inter-hunk-context=0", "--src-prefix=a/", "--dst-prefix=b/",
                    first_parent or _GIT_EMPTY_TREE, sha, "--", *pathspec)
        changed, new_files = _significant_changes(diff, ignore)
        if not changed:
            continue                       # a stamp, a rename, white space
        # The amendment that brings the document says so, rather than naming
        # every heading of a new file as touched.
        created = bool(new_files) and not (first_parent and _git(
            top, "ls-tree", "--name-only", first_parent, "--", *pathspec,
            check=False).strip())

        sections: list[str] = []
        for path in sorted(changed):
            lines = changed[path]
            if (created or lines is None
                    or not path.lower().endswith((".md", ".markdown"))):
                continue
            if (sha, path) not in headings_at:
                source_at[(sha, path)] = _git(top, "show", f"{sha}:{path}", check=False)
                headings_at[(sha, path)] = _markdown_headings(source_at[(sha, path)])
            headings = headings_at[(sha, path)]
            if path in new_files:
                # A file the amendment adds is named by its title: every one
                # of its headings is new, and listing them says nothing more.
                # The title is its shallowest heading, or headings.
                rows = source_at[(sha, path)].split("\n")
                depth = {at: len(rows[at - 1]) - len(rows[at - 1].lstrip("#"))
                         for at, _text in headings}
                for at, text in headings:
                    if depth[at] == min(depth.values()) and text not in sections:
                        sections.append(text)
                continue
            for number in sorted(set(lines)):
                above = [text for at, text in headings if at <= number]
                if above and above[-1] not in sections:
                    sections.append(above[-1])
        # In document order when a single file is concerned, which is the
        # common case; several files keep the order of their names.
        if len([p for p in changed if changed[p] is not None]) == 1:
            path = next(p for p in changed if changed[p] is not None)
            order = {text: at for at, text in reversed(headings_at.get((sha, path), []))}
            sections.sort(key=lambda text: order.get(text, 0))

        message = _git(top, "show", "-s", "--format=%B", sha)
        reference, title = _amendment_identity(message, short, merge)
        text = title
        if trailer:
            # Any commit of the amendment may carry the trailer, the merge
            # commit included, not only those that touched the document.
            carriers = ([sha] + _git(top, "rev-list", sha, "--not", first_parent).split()
                        if merge and first_parent else [sha])
            messages = _git(top, "show", "-s", "--format=%B%x00",
                            *dict.fromkeys(carriers)).split("\x00")
            prefix = history["document"] + ":"
            # Oldest commit first, the merge last; the lines of one commit in
            # the order they were written.
            said = [value[len(prefix):].strip()
                    for message in reversed(messages)
                    for value in _trailer_values(message, trailer)
                    if value.startswith(prefix) and value[len(prefix):].strip()]
            if said:
                text = "; ".join(dict.fromkeys(said))
        authors = sorted({name for name in _git(
            top, "show", "-s", "--format=%aN", *members).split("\n") if name})

        label, tag, tagged = version(sha)
        group = groups.setdefault(label, {
            "version": label, "tag": tag, "date": tagged, "amendments": [], "extra": []})
        group["amendments"].append({
            "id": reference, "kind": "merge" if merge else "commit", "sha": sha,
            "date": day, "title": title, "text": text, "authors": authors,
            "commits": len(members), "sections": sections, "created": created,
        })

    for label, lines in (extra or {}).items():
        if label in groups:
            groups[label]["extra"] = [str(line) for line in lines]
    history["versions"] = list(groups.values())
    return history


@dataclass(frozen=True)
class HistoryOptions:
    """What --history and its companions ask for."""
    paths: tuple[str, ...] = ()
    unit: str = "merge"
    tags: str | None = None
    trailer: str = HISTORY_DEFAULT_TRAILER
    doc_id: str | None = None
    ignore_lines: tuple[str, ...] = ()
    extra: dict | None = None
    title: str = HISTORY_DEFAULT_TITLE

    def collect(self, input_path: str | None) -> dict:
        """The history of `input_path`, or of the paths named with
        --history-path when there are some."""
        if self.paths:
            return collect_history(
                list(self.paths), cwd=".", unit=self.unit, tags=self.tags,
                trailer=self.trailer, doc_id=self.doc_id,
                ignore_lines=self.ignore_lines, extra=self.extra)
        if not input_path:
            raise HistoryError("no document: give an input file or --history-path")
        folder, name = os.path.split(os.path.abspath(input_path))
        return collect_history(
            [name], cwd=folder, unit=self.unit, tags=self.tags, trailer=self.trailer,
            doc_id=self.doc_id, ignore_lines=self.ignore_lines, extra=self.extra)


# What pandoc would read as Markdown in a table cell: a wording such as
# "--fast" became an en dash and "<id>" an HTML tag. A cell says its text.
_HISTORY_MARKDOWN = re.compile(r"([\\`*_\[\]<>~^$|@&\"'#!+=-])")


def _history_cell(text: str) -> str:
    return _HISTORY_MARKDOWN.sub(r"\\\1", " ".join(str(text).split()))


# A table cell is not the place for twenty headings: the JSON keeps them all.
HISTORY_SECTIONS_SHOWN = 5


def _history_sections(amendment: dict) -> str:
    if amendment.get("created"):
        return "new document"
    sections = amendment["sections"]
    if len(sections) <= HISTORY_SECTIONS_SHOWN + 1:
        return "; ".join(sections)
    return ("; ".join(sections[:HISTORY_SECTIONS_SHOWN])
            + f"; … ({len(sections) - HISTORY_SECTIONS_SHOWN} more)")


def history_markdown(history: dict, title: str = HISTORY_DEFAULT_TITLE, level: int = 2) -> str:
    """The history as a Markdown section, or '' when there is nothing to say."""
    if not any(version["amendments"] for version in history["versions"]):
        return ""
    out = [f"{'#' * level} {title}", ""]
    for version in history["versions"]:
        if not version["amendments"]:
            continue
        if version["version"] is not None:
            name = ("Unreleased" if version["version"] == HISTORY_UNRELEASED
                    else version["version"])
            out += [f"{'#' * (level + 1)} {name}"
                    + (f" — {version['date']}" if version["date"] else ""), ""]
        if version["extra"]:
            out += [f"- {_history_cell(line)}" for line in version["extra"]] + [""]
        out += ["| Date | Change | Ref. | Sections | Author |",
                "|---|---|---|---|---|"]
        for a in version["amendments"]:
            reference = a["id"] if a["id"][:1] in "!#" else f"`{a['id']}`"
            out.append("| " + " | ".join([
                a["date"], _history_cell(a["text"]), reference,
                _history_cell(_history_sections(a)),
                _history_cell(", ".join(a["authors"]))]) + " |")
        out.append("")
    return "\n".join(out)


def convert(
    input_path: str,
    output_path: str,
    dpi: int = 150,
    use_dot: bool = True,
    pdf_engine: str = "weasyprint",
    toc_depth: int = 3,
    show_title: bool = True,
    page_numbers: bool = True,
    dot_options: DotOptions | None = None,
    use_mermaid: bool = True,
    mermaid_theme: str | None = None,
    use_plantuml: bool = True,
    plantuml_theme: str | None = None,
    plantuml_jar: str | None = None,
    plantuml_server: str | None = None,
    use_highlight: bool = True,
    highlight_style: str = HIGHLIGHT_DEFAULT_STYLE,
    syntax_definitions: list[str] | tuple[str, ...] = (),
    math_engine: str = MATH_DEFAULT_ENGINE,
    ascii_art: str = BOX_ART_DEFAULT_MODE,
    ascii_art_font: str | None = None,
    tree: str = TREE_DEFAULT_MODE,
    css_files: list[str] | tuple[str, ...] = (),
    number_sections: bool = False,
    toc_leaders: bool = False,
    toc_page: bool = False,
    bookmarks_depth: int = BOOKMARK_MAX_DEPTH,
    check_bookmarks: bool = False,
    history: HistoryOptions | None = None,
    link_rules: list[tuple[str, str]] | tuple[tuple[str, str], ...] = (),
) -> bool:
    with open(input_path, encoding="utf-8") as f:
        source = f.read()

    if history:
        # Appended to the text that is converted, never to the file: every
        # later step (title, headings, bookmarks) sees one document.
        try:
            collected = history.collect(input_path)
            title_heading = title_is_a_heading(source, extract_title(source, fallback=""))
            section = history_markdown(collected, history.title,
                                       level=2 if title_heading else 1)
            if section:
                source = source.rstrip("\n") + "\n\n" + section
            else:
                print(f"Warning: no history: git records no change of "
                      f"{', '.join(collected['paths'])}; the section is left out.",
                      file=sys.stderr)
        except ShallowHistoryError as exc:
            # Converting without the section would give a document that looks
            # complete; the history was asked for, and a full clone gives it.
            print(f"Error: --history: {exc}", file=sys.stderr)
            return False
        except HistoryError as exc:
            print(f"Warning: no history: {exc}; the section is left out.", file=sys.stderr)

    started = time.monotonic()
    cache_stats_reset()
    cache_sweep_start()
    if VERBOSE:
        fences = sum(1 for _i, kind in _fence_scan(source.split("\n")) if kind == "open")
        _verbose(f"Source: {len(source.splitlines())} lines, {fences} fenced block(s). "
                 f"Settings: dpi {dpi}, trees {tree}, ASCII art {ascii_art}, "
                 f"math {math_engine}, "
                 + (f"highlighting {highlight_style}" if use_highlight else "no highlighting")
                 + f", graphviz {shutil.which(bundle_tool('dot')) or 'not found'}"
                 + ("" if use_dot else " (off)")
                 + ("" if use_mermaid else ", mermaid off")
                 + ("" if use_plantuml else ", plantuml off")
                 + (f", bundle {bundle_dir()}" if bundle_dir() else ""))

    if use_dot and not dot_available():
        print("Warning: graphviz 'dot' not found — DOT blocks will be kept as code.", file=sys.stderr)
        use_dot = False

    # Pre-process DOT and Mermaid blocks and ASCII trees before pandoc sees them (pandoc has
    # no notion of either; they must become images in the markdown source).
    def render_blocks(text: str) -> str:
        text = preprocess_dot_blocks(text, use_dot, dpi, dot_options)
        text = preprocess_mermaid_blocks(text, use_mermaid, dpi, mermaid_theme)
        text = preprocess_plantuml_blocks(
            text, use_plantuml, plantuml_theme, plantuml_jar, plantuml_server)
        text = preprocess_tree_blocks(
            text, use_dot, dpi, dot_options, mode=tree,
            font_path=ascii_art_font, pdf_engine=pdf_engine)
        # Always run: with `none` only the blocks carrying art= are drawn.
        text = preprocess_box_art(
            text, mode=ascii_art, font_path=ascii_art_font,
            pdf_engine=pdf_engine)
        text = preprocess_wide_text(text)
        text = strip_block_options(text)
        # Untagged blocks left after the diagram passes get a guessed language so
        # pandoc highlights them too.
        if use_highlight:
            text = preprocess_code_languages(text)
        return text

    # The blocks of list items and block quotes go through the same passes as
    # the others, one by one, and are put back where they were.
    preprocessed = preprocess_nested_blocks(apply_block_directives(source), render_blocks)
    preprocessed = render_blocks(preprocessed)
    # BEFORE pandoc, without touching the document: see
    # `preprocess_horizontal_rules` for the defect (a lone `---` read as a
    # YAML metadata block, which fails the conversion or silently SWALLOWS
    # content).
    before_rules = preprocessed
    preprocessed = preprocess_horizontal_rules(preprocessed)
    if VERBOSE:
        changed = sum(1 for a, b in zip(before_rules.split("\n"), preprocessed.split("\n"))
                      if a != b)
        if changed or len(before_rules) != len(preprocessed):
            _verbose(f"Horizontal rules: {changed} line(s) rewritten so that pandoc "
                     "does not read a '---' as a metadata block")
        _verbose(f"Preprocessing done in {time.monotonic() - started:.1f} s; the "
                 f"Markdown given to pandoc is {len(preprocessed) // 1024} KiB")

    md_dir = os.path.dirname(os.path.abspath(input_path))
    warn_oversized_images(preprocessed, md_dir)

    title = extract_title(source, fallback=os.path.splitext(os.path.basename(input_path))[0])
    _verbose(f"Title: '{title}'")
    # One bookmark for the title, not two: see BOOKMARK_NO_TITLE_BLOCK_CSS.
    skip_title_bookmark = title_is_a_heading(source, title)

    engine_name = os.path.basename(pdf_engine)
    if page_numbers and engine_name == "wkhtmltopdf":
        print(
            "Warning: wkhtmltopdf ignores CSS @page margin boxes, so the page "
            "numbers will be missing. Use weasyprint (the default), or pass "
            "wkhtmltopdf's own --footer-right option.",
            file=sys.stderr,
        )
    if engine_name == "wkhtmltopdf":
        print(
            "Warning: --pdf-engine=wkhtmltopdf turns internal '#anchor' links "
            "(TOC entries, cross-references) into broken file:// links pointing "
            "at a temporary HTML file. Use weasyprint (the default) for a PDF "
            "with working internal navigation.",
            file=sys.stderr,
        )
    if not pdf_engine_available(pdf_engine):
        sys.exit(
            f"Error: pdf-engine '{pdf_engine}' not found on PATH. "
            f"Install it, or pass --pdf-engine to select an available one."
        )

    highlight_rules = ""
    if use_highlight:
        try:
            highlight_rules = highlight_css(highlight_style)
        except HighlightError as exc:
            print(f"Warning: syntax highlighting disabled: {exc}", file=sys.stderr)

    # Write the preprocessed markdown next to the original file so any
    # relative image/link paths in the source still resolve, and the CSS
    # to a temp file passed to pandoc by absolute path.
    with tempfile.NamedTemporaryFile(
        "w", suffix=".md", dir=md_dir, delete=False, encoding="utf-8"
    ) as md_tmp:
        md_tmp.write(preprocessed)
        md_tmp_path = md_tmp.name

    with tempfile.NamedTemporaryFile(
        "w", suffix=".css", delete=False, encoding="utf-8"
    ) as css_tmp:
        css_tmp.write(emoji_font_css() + bundle_font_css() + CSS_TEMPLATE + (PAGE_NUMBER_CSS if page_numbers else "")
                      + (TOC_LEADERS_CSS if toc_leaders else "")
                      + (TOC_PAGE_CSS if toc_page else "")
                      + bookmark_css(bookmarks_depth, skip_title_bookmark)
                      + highlight_rules)
        css_tmp_path = css_tmp.name

    with tempfile.NamedTemporaryFile(
        "w", suffix=".html", delete=False, encoding="utf-8"
    ) as template_tmp:
        template_tmp.write(HTML_TEMPLATE)
        template_tmp_path = template_tmp.name

    with tempfile.NamedTemporaryFile(
        "w", suffix=".lua", delete=False, encoding="utf-8"
    ) as filter_tmp:
        filter_tmp.write(TABLE_FILTER_LUA)
        filter_tmp_path = filter_tmp.name

    link_filter_path = None
    if link_rules:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".lua", delete=False, encoding="utf-8"
        ) as link_tmp:
            link_tmp.write(link_filter_lua(md_dir, link_rules))
            link_filter_path = link_tmp.name
        _verbose("Links rewritten for: " + ", ".join(
            f"{root} → {url}" for root, url in link_rules))

    # A stylesheet named on the command line overrides the built-in one: pandoc
    # emits the --css links in order, and ours comes first, so an author's rule
    # of equal specificity wins. The paths are made absolute because pandoc runs
    # in the document's directory, not in the caller's.
    extra_css = []
    for css_path in css_files:
        absolute = os.path.abspath(css_path)
        if not os.path.isfile(absolute):
            print(f"Warning: stylesheet not found: '{css_path}', ignored.",
                  file=sys.stderr)
            continue
        # A URL, not a bare path: an absolute Windows path in a href is read as
        # a URL of scheme "c:".
        extra_css.append(pathlib.Path(absolute).as_uri() if WINDOWS else absolute)

    # pandoc — and the HTML pdf-engine it spawns — resolve relative image and
    # link paths against the PROCESS working directory, not against the input
    # file. Running `md2pdf docs/spec.md` from a parent directory therefore
    # produced a PDF with every image missing, reporting the failures on stderr
    # while still exiting 0. Run pandoc with the markdown's own directory as
    # cwd so `![](diagrams/x.svg)` means what the author wrote; the output path
    # is made absolute first, since it is relative to the caller's cwd.
    output_path = os.path.abspath(output_path)

    ast_path = None
    try:
        # Formulas need pandoc's AST: rendered there, then converted from it.
        if "$" in preprocessed:
            ast_path = math_ast_path(md_tmp_path, md_dir, math_engine)
        common = [
            bundle_tool("pandoc"), ast_path or md_tmp_path,
            *(["-f", "json"] if ast_path else ["-f", PANDOC_READER]),
            "--standalone",
            f"--template={template_tmp_path}",
            # A depth of 0 (--no-toc, --toc-depth 0) means no table of contents.
            *(["--toc", f"--toc-depth={toc_depth}"] if toc_depth > 0 else []),
            f"--lua-filter={filter_tmp_path}",
            *([f"--lua-filter={link_filter_path}"] if link_filter_path else []),
            # An absolute Windows path in a link is read as a URL of scheme "c:".
            f"--css={pathlib.Path(css_tmp_path).as_uri() if WINDOWS else css_tmp_path}",
            *[f"--css={path}" for path in extra_css],
            *(["--number-sections"] if number_sections else []),
            # The title stays in the PDF metadata; --no-title only drops the
            # title block printed at the top of the first page.
            "--metadata", f"title={title}",
            *(["--variable", "md2pdf-title-block=1"] if show_title else []),
            *pandoc_highlight_args(highlight_style if use_highlight else None),
            # pandoc runs in the document's directory: a relative path would
            # be read from there, not from where md2pdf was called.
            *([f"--syntax-definition={os.path.abspath(path)}"
               for path in syntax_definitions] if use_highlight else []),
        ]
        cmd = [*common, "-o", output_path, f"--pdf-engine={pdf_engine}"]
        _verbose(f"Running, in {md_dir}: {shlex.join(cmd)}")
        pandoc_started = time.monotonic()
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=md_dir)
        if result.returncode != 0:
            print(f"Error: pandoc failed:\n{result.stderr}", file=sys.stderr)
            return False
        if VERBOSE and os.path.isfile(output_path):
            _verbose(f"pandoc and the PDF engine took {time.monotonic() - pandoc_started:.1f} s; "
                     f"{output_path} is {os.path.getsize(output_path) // 1024} KiB")
            _verbose(f"Render cache {cache_settings()}")
            if cache_report():
                _verbose(f"Render cache reused: {cache_report()}")
        if result.stderr.strip():
            # pandoc prints non-fatal warnings (e.g. missing title) to stderr
            print(result.stderr.strip(), file=sys.stderr)
        if check_bookmarks:
            # The same conversion, stopped at the HTML the PDF engine was
            # given: its headings are what the outline has to say, numbers
            # included, which the Markdown alone does not tell.
            page = subprocess.run([*common, "-t", "html", "-o", "-"],
                                  capture_output=True, text=True, encoding="utf-8", cwd=md_dir)
            if page.returncode != 0:
                print(f"Error: --check-bookmarks: pandoc failed:\n{page.stderr}",
                      file=sys.stderr)
                return False
            mismatch = outline_mismatch(
                expected_outline(page.stdout, bookmarks_depth,
                                 skip_title_bookmark or bookmarks_depth == 0),
                pdf_outline(output_path))
            if mismatch:
                print(f"Error: the bookmarks of '{output_path}' do not match the "
                      f"headings of '{input_path}':\n{mismatch}", file=sys.stderr)
                return False
            _verbose("Bookmarks: the outline of the PDF matches the headings")
        return True
    finally:
        os.unlink(md_tmp_path)
        os.unlink(css_tmp_path)
        os.unlink(template_tmp_path)
        os.unlink(filter_tmp_path)
        if link_filter_path:
            os.unlink(link_filter_path)
        if ast_path:
            os.unlink(ast_path)


def is_dir_target(output: str) -> bool:
    """True when *output* designates a directory (see resolve_output)."""
    return (
        os.path.isdir(output)
        or output.endswith(os.sep)
        or (os.altsep is not None and output.endswith(os.altsep))
        or not os.path.splitext(output)[1]
    )


def resolve_output(input_path: str, output: str | None) -> str:
    """Turn the optional output argument into the path of a .pdf to write.

    A directory as target is a convenience, not a mistake: the PDF name is
    derived from the input. That used to work only for a directory that
    already existed. For a missing one, pandoc got the bare path, could not
    deduce a format from it, wrote an HTML file under that name and reported
    success; and a missing parent of a `.pdf` failed with pandoc's opaque
    `withBinaryFile: does not exist`. A target is now a directory when it
    exists as one, ends with a separator, or has no extension at all, and any
    missing directory is created.
    """
    pdf_name = os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
    if not output:
        return os.path.splitext(input_path)[0] + ".pdf"

    if is_dir_target(output):
        # 'file/' does not "exist" for os.path: test the path without it.
        bare = output.rstrip(os.sep + (os.altsep or "")) or output
        if os.path.exists(bare) and not os.path.isdir(bare):
            sys.exit(
                f"Error: '{output}' exists and is not a directory; give a "
                f"'.pdf' file name or a directory as output."
            )
        derived = os.path.join(output, pdf_name)
        if not os.path.isdir(output):
            os.makedirs(output)
            print(f"Note: created directory '{output}'.")
        print(f"Note: '{output}' is a directory → writing to '{derived}'.")
        return derived

    if os.path.splitext(output)[1].lower() != ".pdf":
        # pandoc picks the format from the extension: 'x.html' would silently
        # produce HTML from a tool that promises a PDF.
        sys.exit(
            f"Error: output '{output}' must end in '.pdf' (or be a directory)."
        )
    parent = os.path.dirname(output)
    if parent and not os.path.isdir(parent):
        if os.path.exists(parent):
            sys.exit(f"Error: '{parent}' exists and is not a directory.")
        os.makedirs(parent)
        print(f"Note: created directory '{parent}'.")
    return output


def _dot_attr(text: str) -> tuple[str, str]:
    key, sep, value = text.partition("=")
    if not sep or not _DOT_KEY_RE.match(key):
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE, got '{text}'")
    if key in ("engine", "auto"):
        flag = "--dot-engine" if key == "engine" else "--dot-auto-layout"
        raise argparse.ArgumentTypeError(f"'{key}' is not a graph attribute; use {flag}")
    return key, value


def _plantuml_server(text: str) -> str:
    parts = urllib.parse.urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.netloc or parts.query \
            or parts.fragment:
        raise argparse.ArgumentTypeError(
            f"not the http(s) address of a PlantUML server: '{text}'")
    return text.rstrip("/")


def _link_base(text: str) -> tuple[str | None, str]:
    """argparse type of --link-base [REPO=]URL: (absolute REPO or None, URL).

    The text is REPO=URL when what precedes its first '=' is not itself a URL
    (an '=' may sit in a URL's query); a one-letter scheme is a drive letter.
    """
    repo, url = None, text
    if "=" in text:
        left, right = text.split("=", 1)
        if len(urllib.parse.urlsplit(left).scheme) <= 1:
            repo, url = left, right
    if len(urllib.parse.urlsplit(url).scheme) <= 1:
        raise argparse.ArgumentTypeError(
            f"not [REPO=]URL, the URL with its scheme (https://...): '{text}'")
    if repo is not None:
        if not os.path.isdir(repo):
            raise argparse.ArgumentTypeError(f"no such directory: '{repo}'")
        repo = os.path.realpath(repo)
    return repo, url.rstrip("/")


def link_rules(input_path: str, specs) -> list[tuple[str, str]]:
    """The (root, url) rules of --link-base for *input_path*.

    A rule without a repository stands for the git repository of the input;
    for an input outside git it is skipped, with a warning.
    """
    rules = []
    for repo, url in specs:
        if repo is None:
            where = os.path.dirname(os.path.abspath(input_path))
            try:
                top = _git(where, "rev-parse", "--show-toplevel", check=False).strip()
            except HistoryError:
                top = ""
            if not top:
                print(f"Warning: --link-base {url}: '{input_path}' is not in a git "
                      f"repository; links are not rewritten by this rule.",
                      file=sys.stderr)
                continue
            repo = os.path.realpath(top)
        rules.append((repo, url))
    return rules


def _syntax_definition(text: str) -> str:
    """argparse type of --syntax-definition: an existing file, made absolute."""
    if not os.path.isfile(text):
        raise argparse.ArgumentTypeError(f"no such file: '{text}'")
    return os.path.abspath(text)


SYNTAX_DIR_ENV = "MD2PDF_SYNTAX_DIR"


def syntax_dir() -> str:
    """The directory whose syntax definitions are loaded without an option."""
    return os.environ.get(SYNTAX_DIR_ENV) or os.path.join(
        data_home(), "md2pdf", "syntax")


def syntax_dir_definitions() -> list[str]:
    """The *.xml files of the syntax directory, absolute, in name order.

    The directory is optional: nothing creates it, and its absence is not an
    error. One named by MD2PDF_SYNTAX_DIR that cannot be read is a mistake
    worth a warning, since somebody wrote that name.
    """
    directory = os.path.abspath(syntax_dir())
    try:
        names = sorted(os.listdir(directory))
    except OSError as exc:
        if os.environ.get(SYNTAX_DIR_ENV):
            print(f"Warning: {SYNTAX_DIR_ENV}: cannot read '{directory}' "
                  f"({exc.strerror}); no syntax definition loaded from it.",
                  file=sys.stderr)
        return []
    paths = (os.path.join(directory, name) for name in names
             if name.lower().endswith(".xml"))
    return [path for path in paths if os.path.isfile(path)]


def history_options_from_args(parser: argparse.ArgumentParser,
                              args: argparse.Namespace) -> HistoryOptions:
    extra = None
    if args.history_extra:
        try:
            with open(args.history_extra, encoding="utf-8") as f:
                extra = json.load(f)
        except (OSError, ValueError) as exc:
            parser.error(f"--history-extra: cannot read '{args.history_extra}': {exc}")
        if not isinstance(extra, dict) or not all(
                isinstance(lines, list) for lines in extra.values()):
            parser.error("--history-extra: expected a JSON object of "
                         "version -> list of lines")
    for pattern in args.history_ignore_line:
        try:
            re.compile(pattern)
        except re.error as exc:
            parser.error(f"--history-ignore-line: invalid pattern '{pattern}': {exc}")
    return HistoryOptions(
        paths=tuple(args.history_path), unit=args.history_unit, tags=args.history_tags,
        trailer=args.history_trailer, doc_id=args.history_id,
        ignore_lines=tuple(args.history_ignore_line), extra=extra,
        title=args.history_title)


def _bookmarks_depth(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: '{text}'") from None
    if not 0 <= value <= BOOKMARK_MAX_DEPTH:
        raise argparse.ArgumentTypeError(
            f"must be between 0 and {BOOKMARK_MAX_DEPTH}, not {value}")
    return value


def _toc_depth(text: str) -> int:
    """argparse type of --toc-depth: a heading level, 0 for no table of contents."""
    try:
        depth = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not 0 <= depth <= 6:
        raise argparse.ArgumentTypeError("must be between 0 (no table of contents) and 6")
    return depth


def _plantuml_theme(text: str) -> str:
    if not _PLANTUML_THEME_RE.match(text):
        raise argparse.ArgumentTypeError(f"not a theme name: '{text}'")
    return text


def dot_options_from_args(args: argparse.Namespace) -> DotOptions:
    attrs = dict(args.dot_attr)
    if args.dot_rankdir:
        attrs["rankdir"] = args.dot_rankdir
    return DotOptions(engine=args.dot_engine, attrs=attrs,
                      auto=True if args.dot_auto_layout else None)


# --- Shell completion -------------------------------------------------
# The release artifact is this single file (release.yml ships cli.py
# alone), so the generator lives here rather than in its own module.

# argparse's help strings embed "(default: X)"; the shell's popup has no room
# for it and the value is already the completion.
_COMPLETION_DEFAULT_NOTE = re.compile(r"\((?:default|Default):\s*[^)]*\)")

COMPLETION_STYLES = ("sh", "csh", "zsh")

# The name the scripts complete for; the console script and the release asset
# are both called md2pdf.
_COMPLETION_PROG = "md2pdf"

# Options whose value is a path on disk; everything else that takes a value is
# either enumerated or free text, so completing files for it would be noise.
# --ascii-art-font is included even though a only-files filter would be tidier:
# the point is to reach the .ttf quickly, and a shell filters by extension far
# better than a completer guessing which font folders to search.
# --css is listed for the same reason: the reader is reaching for the one
# stylesheet the document documents, not browsing the tree.
COMPLETION_PATH_OPTIONS = frozenset({"--pdf-engine", "--ascii-art-font", "--plantuml-jar",
                                     "--syntax-definition", "--css", "--history-path",
                                     "--history-extra", "--history-json"})


@dataclass(frozen=True)
class Option:
    """One command-line option, reduced to what a completer needs."""

    flag: str
    takes_value: bool
    choices: tuple[str, ...] = ()
    metavar: str = ""
    help: str = ""

    @property
    def completes_paths(self) -> bool:
        return self.takes_value and not self.choices and self.flag in COMPLETION_PATH_OPTIONS


def spec(parser: argparse.ArgumentParser) -> list[Option]:
    """Collect the completable options of ``parser``, short forms included."""
    options: list[Option] = []
    for action in parser._actions:  # argparse exposes no public API
        if not action.option_strings:
            continue  # the positional input/output paths, handled separately
        takes_value = action.nargs != 0
        choices = tuple(str(choice) for choice in action.choices) if action.choices else ()
        metavar = "" if choices else str(action.metavar or action.dest.upper())
        description = _plain_help(action.help or "")
        for flag in action.option_strings:
            options.append(Option(
                flag=flag,
                takes_value=takes_value,
                choices=choices,
                metavar=metavar if takes_value else "",
                help=description,
            ))
    return options


def _plain_help(text: str) -> str:
    """Flatten an argparse help string to one clean line, defaults dropped."""
    text = _COMPLETION_DEFAULT_NOTE.sub("", text.replace("%(default)s", ""))
    return " ".join(text.replace(" ;", ";").replace(" .", ".").split())


def _valued(options: list[Option]) -> list[Option]:
    """Long options taking a value, once each; flags and ``-h``/``--version`` dropped."""
    seen: set[str] = set()
    valued: list[Option] = []
    for option in options:
        if not option.takes_value or not option.flag.startswith("--"):
            continue
        if option.flag in seen or option.flag in ("--help", "--version"):
            continue
        seen.add(option.flag)
        valued.append(option)
    return valued


def _header(style: str, version: str, comment: str) -> str:
    return (
        f"{comment} md2pdf {version} completion for {style}.\n"
        f"{comment} Generated by 'md2pdf --gen-completion {style}'; do not edit.\n"
        f"{comment} Regenerate it after upgrading md2pdf.\n"
    )


def for_sh(options: list[Option], version: str) -> str:
    """Bash: ``complete -F`` over the options and the input/output paths."""
    flags = " ".join(option.flag for option in options)
    cases = "".join(
        f'        {option.flag})\n'
        f'            completions="{" ".join(option.choices)}"\n'
            f'            ;;\n'
        for option in _valued(options) if option.choices
    )
    return _header("sh", version, "#") + f"""
_{_COMPLETION_PROG}() {{
    local cur prev completions
    cur="${{COMP_WORDS[COMP_CWORD]}}"
    prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    completions=""

    case "$prev" in
{cases}    esac

    if [ -n "$completions" ]; then
        COMPREPLY=($(compgen -W "$completions" -- "$cur"))
        return 0
    fi

    case "$cur" in
        -*)
            COMPREPLY=($(compgen -W "{flags}" -- "$cur"))
            ;;
        *)
            COMPREPLY=($(compgen -f -- "$cur"))
            ;;
    esac
}}

complete -o filenames -F _{_COMPLETION_PROG} {_COMPLETION_PROG}
"""


def for_csh(options: list[Option], version: str) -> str:
    """tcsh: ``complete`` with the option words and the paths."""
    flags = " ".join(option.flag for option in options)
    lines = [
        _header("csh", version, "#").rstrip("\n"),
        "",
        f"complete {_COMPLETION_PROG} \\",
        f"  'c/-/({flags})/' \\",
    ]
    for option in _valued(options):
        if option.choices:
            lines.append(f"  'n/{option.flag}/({' '.join(option.choices)})/' \\")
        elif option.completes_paths:
            lines.append(f"  'n/{option.flag}/f/' \\")
    lines.append("  'n/*/f/'")
    return "\n".join(lines) + "\n"


def for_zsh(options: list[Option], version: str) -> str:
    """zsh: ``#compdef`` plus one ``_arguments`` spec per option."""
    specs: list[str] = []
    for option in options:
        if option.flag == "-h":
            continue  # already implied by zsh's --help handling
        spec = f"'{option.flag}[{_zsh_text(option.help or option.flag)}]"
        if option.takes_value:
            if option.choices:
                spec += f":{option.metavar or 'value'}:({' '.join(option.choices)})"
            elif option.completes_paths:
                spec += f":{option.metavar or 'file'}:_files"
            else:
                spec += f":{option.metavar or 'value'}:"
        specs.append(spec + "'")
    specs.append("'*:input.md or output.pdf|directory:_files'")
    body = " \\\n    ".join(specs)
    return _header("zsh", version, "#") + f"""#compdef {_COMPLETION_PROG}

_{_COMPLETION_PROG}() {{
  _arguments \\
    {body}
}}

_{_COMPLETION_PROG} "$@"
"""


def _zsh_text(text: str) -> str:
    """Escape a description for a single-quoted zsh ``_arguments`` spec."""
    return (text.replace("'", "'\\''")
                .replace("[", "\\[").replace("]", "\\]")
                .replace(":", "\\:"))


COMPLETION_RENDERERS = {"sh": for_sh, "csh": for_csh, "zsh": for_zsh}


def render_completion(style: str, parser: argparse.ArgumentParser, version: str) -> str:
    """Return the completion script of ``style`` for ``parser``."""
    return COMPLETION_RENDERERS[style](spec(parser), version)

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="md2pdf",
        description="Convert a Markdown file to PDF via pandoc, with a linked "
                     "table of contents, rendered DOT and Mermaid diagrams, "
                     "highlighted code and math formulas.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
        usage="%(prog)s [OPTIONS] input.md [output.pdf|output_dir]\n"
              "       %(prog)s [OPTIONS] input.md [input.md ...] output_dir",
    )
    parser.add_argument(
        "paths", nargs="*", metavar="input.md [... output]",
        help="Input Markdown file, then optionally the output PDF file "
             "(default: <input>.pdf). If a directory is given (existing, "
             "ending with '/' or without extension; created if missing), the "
             "PDF is written to <output>/<input basename>.pdf. With several "
             "inputs, the last argument must be such a directory.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=150,
        help="DPI for DOT diagram PNG rendering (default: 150)",
    )
    parser.add_argument(
        "--no-dot",
        action="store_true",
        help="Disable DOT rendering even if graphviz is available",
    )
    parser.add_argument(
        "--pdf-engine",
        default="weasyprint",
        help="pandoc --pdf-engine to use (default: weasyprint, pinned to "
             f"{WEASYPRINT_VERSION} in md2pdf's own venv; it resolves "
             "internal '#anchor' links correctly, unlike wkhtmltopdf). A path "
             "selects that exact executable.",
    )
    parser.add_argument(
        "--no-page-numbers",
        action="store_true",
        help="Omit the 'page N / total' footer and the running head "
             "(both are on by default)",
    )
    parser.add_argument(
        "--toc-depth",
        type=_toc_depth,
        default=3,
        metavar="N",
        help="Deepest heading level included in the table of contents "
             "(default: 3); 0 leaves the table of contents out",
    )
    parser.add_argument(
        "--bookmarks-depth",
        type=_bookmarks_depth,
        default=BOOKMARK_MAX_DEPTH,
        metavar="N",
        help="Deepest heading level that gets a bookmark in the PDF outline "
             "(default: 6, every heading, whatever --toc-depth is); 0 writes "
             "no outline",
    )
    parser.add_argument(
        "--check-bookmarks", action="store_true",
        help="After the conversion, read the outline of the PDF back and fail "
             "if it is not the headings of the document: same order, same "
             "levels, same text, down to --bookmarks-depth",
    )
    parser.add_argument(
        "--history", action="store_true",
        help="Append a section listing the amendments of the document, read "
             "from git: what changed its source, when, in which sections and "
             "by whom, grouped by version with --history-tags. The Markdown "
             "file is not modified",
    )
    parser.add_argument(
        "--history-path", action="append", default=[], metavar="PATH",
        help="A file or directory that makes the document, relative to the "
             "current directory (repeatable; default: the input file, followed "
             "through its renames). Name here what the document is built from "
             "when that is more than its Markdown file",
    )
    parser.add_argument(
        "--history-unit", choices=HISTORY_UNITS, default="merge",
        help="What one amendment is: merge (default), whatever reached the "
             "main line in one step, i.e. a merge or pull request with its "
             "commits, or a commit made on the main line; or commit, every "
             "commit",
    )
    parser.add_argument(
        "--history-tags", metavar="PATTERN",
        help="Group the amendments by the release that first contained them: "
             "the tags matching this git pattern, e.g. 'v*'. Later amendments "
             "are listed as unreleased. Without it there is one list",
    )
    parser.add_argument(
        "--history-trailer", default=HISTORY_DEFAULT_TRAILER, metavar="KEY",
        help="Commit trailer that words an amendment for a document, written "
             "'KEY: <document id>: <text>' (default: %(default)s). Without "
             "one the title of the merge request, or the commit subject, is "
             "used",
    )
    parser.add_argument(
        "--history-id", metavar="ID",
        help="The document id that trailers name (default: the path of the "
             "first source, relative to the repository)",
    )
    parser.add_argument(
        "--history-ignore-line", action="append", default=[], metavar="REGEX",
        help="A changed line matching this pattern does not make an amendment "
             "(repeatable): a version stamp, a generation date. An amendment "
             "that changes nothing else is left out",
    )
    parser.add_argument(
        "--history-title", default=HISTORY_DEFAULT_TITLE, metavar="TEXT",
        help="Heading of the section (default: %(default)s)",
    )
    parser.add_argument(
        "--history-extra", metavar="FILE.json",
        help="Lines to print under a version, computed by another tool: a "
             "JSON object of version -> list of lines ('unreleased' for the "
             "amendments not released yet)",
    )
    parser.add_argument(
        "--history-json", metavar="FILE",
        help="Write the history as JSON to FILE ('-' for standard output) and "
             "stop: no PDF is written and the input file is optional when "
             "--history-path is given. For a tool that lays the history out "
             "itself",
    )
    parser.add_argument(
        "--link-base", action="append", default=[], metavar="[REPO=]URL",
        type=_link_base,
        help="Rewrite a relative link to an existing file of the repository REPO "
             "(by default, the git repository of the input) to URL followed by "
             "the file's path in REPO: a .md file becomes its .pdf, its anchor a "
             "#nameddest=; any other file keeps its name. In git, only tracked "
             "files count: a .md whose .pdf is not tracked links to the .md, an "
             "untracked file keeps its link (repeatable)",
    )
    parser.add_argument(
        "--css", action="append", default=[], metavar="FILE", dest="css_files",
        help="Stylesheet applied after the built-in one, so its rules win at "
             "equal specificity (repeatable). Use it to give a project its own "
             "page setup, header, footer and table layout",
    )
    parser.add_argument(
        "--number-sections",
        action="store_true",
        help="Number the headings (1, 1.1, …) in the body and in the table of "
             "contents. A document that carries its own numbers in the heading "
             "text must not use it",
    )
    parser.add_argument(
        "--toc-leaders",
        action="store_true",
        help="Draw the table of contents with dotted leaders and a right-aligned "
             "page number per entry, as a printed report does",
    )
    parser.add_argument(
        "--toc-page",
        action="store_true",
        help="Give the table of contents pages of its own, so the body starts on "
             "a fresh page (implies nothing about --toc-leaders)",
    )
    parser.add_argument(
        "--no-title",
        action="store_true",
        help="Do not print the title at the top of the document (it stays in "
             "the PDF properties)",
    )
    parser.add_argument(
        "--no-toc",
        action="store_true",
        help="Leave the table of contents out (same as --toc-depth 0)",
    )
    parser.add_argument(
        "--dot-engine", choices=DOT_ENGINES, default=None,
        help="Graphviz layout engine for diagrams (default: dot)",
    )
    parser.add_argument(
        "--dot-attr", action="append", default=[], type=_dot_attr, metavar="KEY=VALUE",
        help="Graph attribute forced on every diagram, e.g. nodesep=0.3 "
             "(repeatable; a block's own options win)",
    )
    parser.add_argument(
        "--dot-rankdir", choices=("TB", "LR", "BT", "RL"),
        help="Shortcut for --dot-attr rankdir=...",
    )
    parser.add_argument(
        "--dot-auto-layout", action="store_true",
        help="Re-lay out diagrams too large for the page (flipped rankdir, "
             "unflatten) and keep the one shown largest",
    )
    parser.add_argument(
        "--cache", dest="cache", action="store_true", default=None,
        help="Keep the diagrams and formulas rendered by this run in a cache "
             f"on disk and reuse them next time (default, in {cache_dir()}; "
             f"entries unused for {format_age(CACHE_MAX_AGE)} are swept). "
             f"MD2PDF_CACHE=0 turns the cache off, MD2PDF_CACHE_DIR moves it, "
             f"MD2PDF_CACHE_MAX_AGE sets how long an entry lasts (e.g. 8h)",
    )
    parser.add_argument(
        "--no-cache", dest="cache", action="store_false",
        help="Render every diagram and formula again, without reading or "
             "writing the cache (also MD2PDF_CACHE=0)",
    )
    parser.add_argument(
        "--cache-dir", metavar="DIR",
        help=f"Directory of the cache (default: {cache_dir()}; "
             f"MD2PDF_CACHE_DIR sets it from the environment)",
    )
    parser.add_argument(
        "--cache-max-age", metavar="AGE",
        help=f"How long a cached entry stays useful, as 900, 90s, 45m, "
             f"{format_age(CACHE_MAX_AGE)} or 7d; 0 keeps them for ever "
             f"(default: {format_age(CACHE_MAX_AGE)}; "
             f"MD2PDF_CACHE_MAX_AGE sets it from the environment)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="List on stderr the layouts tried for each diagram, tree and "
             "ASCII drawing, best first, and the one applied",
    )
    parser.add_argument(
        "--tree", choices=TREE_MODES, default=TREE_DEFAULT_MODE,
        help="How to render ASCII directory trees: auto (a diagram, or the "
             "text when the diagram would be too small to read; the default), "
             "graph (always a diagram), text (the text, fitted to the page), "
             "svg (a vector image) or none (plain code). A block's own "
             "tree=... wins",
    )
    parser.add_argument(
        "--ascii-art",
        choices=BOX_ART_MODES,
        default=BOX_ART_DEFAULT_MODE,
        metavar="{text,svg,none}",
        help="How to draw ASCII box art: text (box-drawing characters, the "
             "default), svg (a vector image filling the page width) or none "
             "(keep the plain code)",
    )
    parser.add_argument(
        "--ascii-art-font",
        metavar="FONT.ttf",
        help="Draw --ascii-art svg glyphs as vector outlines from this TrueType "
             "font, so the PDF depends on no installed font; "
             "--list-ascii-art-fonts shows the installed ones that can draw it",
    )
    parser.add_argument(
        "--list-ascii-art-fonts", action="store_true",
        help="Print the installed fonts that --ascii-art-font can draw with "
             "(every box-drawing character, printable ASCII, one advance "
             "width) and exit",
    )
    parser.add_argument(
        "--no-mermaid", action="store_true",
        help="Keep Mermaid blocks as code (no mermaid-cli install or rendering)",
    )
    parser.add_argument(
        "--mermaid-theme", choices=MERMAID_THEMES, default=None,
        help="Mermaid theme for every diagram (a block's theme= wins)",
    )
    parser.add_argument(
        "--no-plantuml", action="store_true",
        help="Keep PlantUML blocks as code (no PlantUML download or rendering)",
    )
    parser.add_argument(
        "--plantuml-theme", metavar="THEME", type=_plantuml_theme, default=None,
        help="PlantUML theme for every diagram, e.g. cerulean or sketchy-outline "
             "(a block's theme= wins)",
    )
    parser.add_argument(
        "--plantuml-jar", metavar="PLANTUML.jar",
        help="Render PlantUML blocks with this jar instead of the pinned one "
             f"({PLANTUML_VERSION}, downloaded on first use); the diagrams may "
             "then differ",
    )
    parser.add_argument(
        "--plantuml-server", metavar="URL", type=_plantuml_server, default=None,
        help="Render PlantUML blocks with this PlantUML server instead of the "
             "local jar, e.g. https://www.plantuml.com/plantuml: the source of "
             "every diagram is SENT to that server (no Java needed). A token "
             f"can be given as 'Name: value' in {PLANTUML_SERVER_HEADER_ENV}",
    )
    parser.add_argument(
        "--highlight-style", choices=HIGHLIGHT_STYLES, default=HIGHLIGHT_DEFAULT_STYLE,
        help="Colour scheme of the code blocks (default: %(default)s); dark "
             "styles also colour the block background",
    )
    parser.add_argument(
        "--no-highlight", action="store_true",
        help="No syntax highlighting, and no guessing of untagged blocks' language",
    )
    parser.add_argument(
        "--syntax-definition", metavar="FILE.xml", type=_syntax_definition,
        action="append", default=[],
        help="KDE syntax definition (XML) of a language pandoc does not know, "
             "to colour the blocks tagged with it; repeat for several "
             "languages. Ignored with --no-highlight",
    )
    parser.add_argument(
        "--no-syntax-dir", action="store_true",
        help="Do not load the syntax definitions (*.xml) of the md2pdf syntax "
             f"directory, <data home>/md2pdf/syntax or ${SYNTAX_DIR_ENV}",
    )
    parser.add_argument(
        "--math", choices=MATH_ENGINES, default=MATH_DEFAULT_ENGINE,
        help="Renderer of $…$ and $$…$$ formulas (default: %(default)s): mathjax "
             "(pinned, installed with npm on first use), latex (latex + dvisvgm, "
             "falls back to mathjax) or none (TeX source)",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--gen-completion", choices=COMPLETION_STYLES, metavar="STYLE",
        help="Print a shell completion script to stdout and exit. STYLE is "
             "one of sh (bash), csh (tcsh) or zsh, e.g. "
             "'md2pdf --gen-completion zsh > _md2pdf'.",
    )
    return parser


def apply_cache_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    """Turn --cache/--cache-dir/--cache-max-age into the environment.

    The cache is configured by MD2PDF_CACHE, MD2PDF_CACHE_DIR and
    MD2PDF_CACHE_MAX_AGE wherever it is read, and the options only fill them
    in: one way of configuring it, whether it comes from a command line, a
    shell profile or the Windows installer. A MD2PDF_CACHE set on purpose is
    left alone, --cache and --no-cache included.
    """
    if args.cache is not None and not cache_forced():
        os.environ[CACHE_ENV] = "1" if args.cache else "0"
    if args.cache_dir:
        os.environ[CACHE_DIR_ENV] = os.path.abspath(args.cache_dir)
    if args.cache_max_age is not None:
        try:
            parse_age(args.cache_max_age)
        except ValueError as exc:
            parser.error(f"--cache-max-age: {exc}")
        os.environ[CACHE_AGE_ENV] = args.cache_max_age
    # Decided once, here, and never again: the values are now final.
    _cache_ok.clear()
    _cache_age.clear()
    _cache_swept.clear()


def main():
    global VERBOSE
    # A console in a legacy code page cannot print the arrows and box-drawing
    # characters of the messages: never fail on a message.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower() not in ("utf-8", "utf8"):
            stream.reconfigure(errors="backslashreplace")
    use_bundle_tools()
    parser = build_parser()
    args = parser.parse_args()
    VERBOSE = args.verbose
    apply_cache_args(parser, args)

    if args.gen_completion:
        if args.paths:
            parser.error("--gen-completion takes no input file")
        sys.stdout.write(render_completion(args.gen_completion, parser, __version__))
        return

    if args.list_ascii_art_fonts:
        if args.paths:
            parser.error("--list-ascii-art-fonts takes no input file")
        try:
            list_box_art_fonts()
        except BoxArtFontError as exc:
            sys.exit(f"Error: {exc}")
        return

    history_options = history_options_from_args(parser, args)
    if args.history_json:
        # Data, not a document: nothing is converted, pandoc is not needed.
        if len(args.paths) > 1:
            parser.error("--history-json takes at most one input file")
        if not args.paths and not args.history_path:
            parser.error("--history-json needs an input file or --history-path")
        try:
            data = history_options.collect(args.paths[0] if args.paths else None)
        except HistoryError as exc:
            sys.exit(f"Error: {exc}")
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        if args.history_json == "-":
            sys.stdout.write(text)
        else:
            with open(args.history_json, "w", encoding="utf-8") as f:
                f.write(text)
        return

    if not args.paths:
        parser.error("the following arguments are required: input.md [... output]")
    if args.history and args.history_path and len(args.paths) > 2:
        parser.error("--history-path says what one document is made of: "
                     "convert one input at a time with it")

    if args.ascii_art_font and args.ascii_art != "svg":
        print("Warning: --ascii-art-font only applies to --ascii-art svg.",
              file=sys.stderr)

    if not pandoc_available():
        sys.exit(
            "Error: 'pandoc' not found on PATH. Install it, e.g.: "
            "sudo apt install pandoc"
        )

    # One or two arguments keep their historical meaning (input [output]).
    # From three on, the last one is the destination directory of every PDF;
    # anything else would be ambiguous ('a.md b.md c.pdf'), so it is refused.
    if len(args.paths) <= 2:
        inputs = args.paths[:1]
        output = args.paths[1] if len(args.paths) == 2 else None
    else:
        inputs, output = args.paths[:-1], args.paths[-1]
        if not is_dir_target(output):
            sys.exit(
                f"Error: with several inputs, the last argument must be a "
                f"directory (existing, ending with '/' or without extension), "
                f"not '{output}'."
            )

    # Check everything before converting anything: a typo in the 7th name
    # should not be discovered after six PDFs were (re)written.
    missing = [p for p in inputs if not os.path.isfile(p)]
    if missing:
        sys.exit("Error: not found: " + ", ".join(f"'{p}'" for p in missing))
    if len(inputs) > 1:
        by_pdf: dict[str, list[str]] = {}
        for p in inputs:
            by_pdf.setdefault(os.path.splitext(os.path.basename(p))[0] + ".pdf", []).append(p)
        clashes = {k: v for k, v in by_pdf.items() if len(v) > 1}
        if clashes:
            sys.exit(
                "Error: several inputs would write the same PDF in '"
                + output + "': "
                + "; ".join(f"{k} ← {', '.join(v)}" for k, v in clashes.items())
            )

    # The default engine is the pinned weasyprint, never whatever the PATH
    # holds: resolved once, before the first conversion.
    if args.pdf_engine == "weasyprint":
        pdf_engine = pinned_weasyprint()
        engine_label = f"weasyprint {WEASYPRINT_VERSION}"
    else:
        pdf_engine = engine_label = args.pdf_engine

    # The directory last: pandoc keeps the first definition of a language, so
    # a file named on the command line wins over one of the same language
    # that sits in the directory.
    syntax_definitions = [
        *args.syntax_definition,
        *([] if args.no_syntax_dir or args.no_highlight
          else syntax_dir_definitions()),
    ]

    failed = []
    for input_path in inputs:
        pdf = resolve_output(input_path, output)
        print(f"Converting '{input_path}' → '{pdf}' (pdf-engine: {engine_label}) …")
        try:
            ok = convert(
                input_path, pdf,
                dpi=args.dpi,
                use_dot=not args.no_dot,
                pdf_engine=pdf_engine,
                toc_depth=0 if args.no_toc else args.toc_depth,
                show_title=not args.no_title,
                page_numbers=not args.no_page_numbers,
                dot_options=dot_options_from_args(args),
                use_mermaid=not args.no_mermaid,
                mermaid_theme=args.mermaid_theme,
                use_plantuml=not args.no_plantuml,
                plantuml_theme=args.plantuml_theme,
                plantuml_jar=args.plantuml_jar,
                plantuml_server=args.plantuml_server,
                use_highlight=not args.no_highlight,
                highlight_style=args.highlight_style,
                syntax_definitions=syntax_definitions,
                math_engine=args.math,
                ascii_art=args.ascii_art,
                ascii_art_font=args.ascii_art_font,
                tree=args.tree,
                css_files=args.css_files,
                number_sections=args.number_sections,
                toc_leaders=args.toc_leaders,
                toc_page=args.toc_page,
                bookmarks_depth=args.bookmarks_depth,
                check_bookmarks=args.check_bookmarks,
                history=history_options if args.history else None,
                link_rules=link_rules(input_path, args.link_base),
            )
        except (OSError, UnicodeDecodeError) as exc:
            print(f"Error: '{input_path}': {exc}", file=sys.stderr)
            ok = False
        if ok:
            print(f"Done: {pdf}")
        else:
            failed.append(input_path)

    if failed:
        if len(inputs) > 1:
            print(
                f"Error: {len(failed)}/{len(inputs)} conversion(s) failed: "
                + ", ".join(failed),
                file=sys.stderr,
            )
        sys.exit(1)


if __name__ == "__main__":
    main()
