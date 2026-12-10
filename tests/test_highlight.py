import json
import os
import shutil
import subprocess

import pytest

from md2pdf import cli
from md2pdf.cli import HighlightError


@pytest.fixture(autouse=True)
def reset_pandoc_version():
    cli._pandoc_version.clear()
    yield
    cli._pandoc_version.clear()


def done(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


def fake_pandoc(monkeypatch, result):
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        if isinstance(result, BaseException):
            raise result
        return result
    monkeypatch.setattr(cli.subprocess, "run", run)
    return calls


THEME = {
    "text-color": None,
    "background-color": None,
    "line-number-color": "#aaaaaa",
    "line-number-background-color": None,
    "text-styles": {
        "Keyword": {"text-color": "#007020", "background-color": None,
                    "bold": True, "italic": False, "underline": False},
        "Comment": {"text-color": "#60a0b0", "background-color": None,
                    "bold": False, "italic": True, "underline": False},
        "Alert": {"text-color": "#ff0000", "background-color": "#ffff00",
                  "bold": False, "italic": False, "underline": True},
        "Variable": {"text-color": None, "background-color": None,
                     "bold": False, "italic": False, "underline": False},
        "Normal": {"text-color": "#123456", "background-color": None,
                   "bold": False, "italic": False, "underline": False},
    },
}


# --- highlight_css ---

def test_css_asks_pandoc_for_the_style(monkeypatch):
    calls = fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    cli.highlight_css("tango")
    assert calls == [["pandoc", "--print-highlight-style=tango"]]


def test_css_has_one_rule_per_styled_token(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    assert "code span.kw { color: #007020; font-weight: bold; }" in css
    assert "code span.co { color: #60a0b0; font-style: italic; }" in css
    assert ("code span.al { color: #ff0000; background-color: #ffff00; "
            "text-decoration: underline; }") in css


def test_css_skips_empty_and_unknown_tokens(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    assert "span.va" not in css
    assert "#123456" not in css


def test_css_without_block_colours_keeps_the_default_background(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    assert "pre.sourceCode" not in cli.highlight_css("pygments")


def test_css_dark_style_colours_the_block(monkeypatch):
    dark = dict(THEME, **{"text-color": "#cfcfc2", "background-color": "#232629"})
    fake_pandoc(monkeypatch, done(out=json.dumps(dark)))
    css = cli.highlight_css("breezedark")
    assert "pre.sourceCode { background: #232629; color: #cfcfc2; }" in css


def test_css_emits_no_property_weasyprint_rejects(monkeypatch):
    fake_pandoc(monkeypatch, done(out=json.dumps(THEME)))
    css = cli.highlight_css("pygments")
    for banned in ("user-select", "overflow", "text-indent", "@media"):
        assert banned not in css


@pytest.mark.parametrize("result, reason", [
    (OSError(2, "No such file"), "pandoc --print-highlight-style failed"),
    (subprocess.TimeoutExpired("pandoc", 30), "pandoc --print-highlight-style failed"),
    (done(rc=1, err="Unknown style"), "Unknown style"),
    (done(out="not json"), "invalid highlight style JSON"),
    (done(out="[1, 2]"), "invalid highlight style JSON"),
])
def test_css_failures_raise_highlight_error(monkeypatch, result, reason):
    fake_pandoc(monkeypatch, result)
    with pytest.raises(HighlightError, match=reason):
        cli.highlight_css("pygments")


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
@pytest.mark.parametrize("style", cli.HIGHLIGHT_STYLES)
def test_css_from_real_pandoc(style):
    css = cli.highlight_css(style)
    assert "code span.kw {" in css


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")
def test_css_real_breezedark_background():
    assert "background: #232629;" in cli.highlight_css("breezedark")


# --- guess_language ---

SAMPLES = {
    "git diff": ("diff", "diff --git a/x.c b/x.c\nindex 1a2b..3c4d 100644\n"
                         "--- a/x.c\n+++ b/x.c\n@@ -1,3 +1,3 @@\n-int a;\n+int b;\n"),
    "format-patch": ("diff", "From 0123456789abcdef0123456789abcdef01234567 Mon Sep 17 00:00:00 2001\n"
                             "From: A <a@example.com>\nSubject: [PATCH] x\n"),
    "hunk only": ("diff", "@@ -10,2 +10,2 @@ int main(void)\n-    return 1;\n+    return 0;\n"),
    "xml": ("xml", '<?xml version="1.0" encoding="UTF-8"?>\n<root>\n  <item id="1"/>\n</root>\n'),
    "html doctype": ("html", "<!DOCTYPE html>\n<html>\n<body>Hi</body>\n</html>\n"),
    "html fragment": ("html", '<div class="note">\n  <p>Hello</p>\n</div>\n'),
    "cmake": ("cmake", "cmake_minimum_required(VERSION 3.20)\nproject(demo C)\n"
                       "add_executable(demo main.c)\n"),
    "makefile": ("makefile", "CC = gcc\n\nall: demo\n\ndemo: main.o\n\t$(CC) -o $@ $^\n"),
    "phony": ("makefile", ".PHONY: all clean\n"),
    "shebang": ("bash", "#!/usr/bin/env bash\nset -euo pipefail\necho hi\n"),
    "prompts": ("bash", "$ git status\nOn branch main\n$ git log --oneline\n"),
    "loop": ("bash", "for f in *.md; do\n  echo \"$f\"\ndone\n"),
    "cpp": ("cpp", "#include <iostream>\n\nint main() {\n    std::cout << 42;\n}\n"),
    "cpp with .h": ("cpp", "#include <stdio.h>\nnamespace app { int *p = nullptr; }\n"),
    "c": ("c", '#include <stdio.h>\n\nint main(void)\n{\n    printf("hi\\n");\n    return 0;\n}\n'),
    "c define": ("c", "#define MAX 10\nstatic int table[MAX];\n"),
    "js arrow": ("javascript", "const add = (a, b) => a + b;\nconsole.log(add(1, 2));\n"),
    "js import": ("javascript", "import fs from 'fs';\nfs.readFileSync(path);\n"),
}


@pytest.mark.parametrize("name", SAMPLES)
def test_guess_language(name):
    expected, code = SAMPLES[name]
    assert cli.guess_language(code) == expected


@pytest.mark.parametrize("code", [
    "Just a sentence.\nAnother one: with a colon.\n",
    "total 8\n-rw-r--r-- 1 user user 12 Nov 30 10:00 x.md\n",
    '{\n  "a": 1,\n  "b": [true, null]\n}\n',
    "| a | b |\n|---|---|\n| 1 | 2 |\n",
    "x = foo(y);\n",
    "key: value\nother: thing\n",
    "src/\n├── a.c\n└── b.c\n",
    "",
], ids=["prose", "output", "json", "table", "snippet", "yaml", "tree", "empty"])
def test_guess_language_without_strong_clue(code):
    assert cli.guess_language(code) is None


def test_diff_wins_over_the_patched_language():
    patch = "--- a/main.c\n+++ b/main.c\n #include <stdio.h>\n-int x;\n+int y;\n"
    assert cli.guess_language(patch) == "diff"


def test_cpp_wins_over_c():
    assert cli.guess_language("#include <stdio.h>\nstd::string s;\n") == "cpp"


def test_javascript_dom_and_console_need_a_member_name():
    assert cli.guess_language("Read this document.\nThen call the console.\n") is None
    assert cli.guess_language("document.getElementById('x');\n") == "javascript"


def test_javascript_arrow_guess_on_a_large_block_is_fast():
    import time
    code = "plain words without clues\n" * 8000
    start = time.perf_counter()
    assert cli.guess_language(code) is None
    assert time.perf_counter() - start < 1


# --- preprocess_code_languages ---

def test_untagged_block_gets_its_language():
    text = "```\n#include <stdio.h>\n```\n"
    assert cli.preprocess_code_languages(text) == "```c\n#include <stdio.h>\n```\n"


def test_tilde_fence_and_trailing_spaces():
    text = "~~~  \n$ ls\n~~~\n"
    assert cli.preprocess_code_languages(text) == "~~~bash\n$ ls\n~~~\n"


@pytest.mark.parametrize("tag", ["text", "dot", "mermaid", "tree", "c", "python"])
def test_tagged_blocks_are_untouched(tag):
    text = f"```{tag}\n#include <stdio.h>\n```\n"
    assert cli.preprocess_code_languages(text) == text


def test_unknown_and_indented_blocks_are_untouched():
    text = "```\nplain words\n```\n\n    #include <stdio.h>\n"
    assert cli.preprocess_code_languages(text) == text


def test_closing_fence_is_not_read_as_an_opening():
    text = ("```text\nnot code\n```\n\nprose\n\n"
            "```\n#include <stdio.h>\n```\n")
    assert cli.preprocess_code_languages(text) == (
        "```text\nnot code\n```\n\nprose\n\n```c\n#include <stdio.h>\n```\n")


def test_empty_untagged_block_is_untouched():
    assert cli.preprocess_code_languages("```\n```\n") == "```\n```\n"


# --- convert() and CLI wiring ---

UNTAGGED_C = "# T\n\n```\n#include <stdio.h>\n```\n"


def capture_pandoc(monkeypatch, css="code span.kw { color: #007020; }\n"):
    """Run convert() up to pandoc; record the command, markdown and CSS it got."""
    seen = {}

    def fake_css(style):
        seen["style"] = style
        if isinstance(css, BaseException):
            raise css
        return css

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        with open(cmd[1], encoding="utf-8") as f:
            seen["markdown"] = f.read()
        css_path = next(a for a in cmd if a.startswith("--css=")).split("=", 1)[1]
        if css_path.startswith("file:"):  # Windows: the stylesheet is given as a URI
            from urllib.parse import urlparse
            from urllib.request import url2pathname
            css_path = url2pathname(urlparse(css_path).path)
        with open(css_path, encoding="utf-8") as f:
            seen["css"] = f.read()
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(cli, "highlight_css", fake_css)
    monkeypatch.setattr(
        cli, "pandoc_highlight_args",
        lambda style: ["--no-highlight"] if style is None
        else [f"--highlight-style={style}"])
    monkeypatch.setattr(cli, "pdf_engine_available", lambda engine: True)
    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    return seen


def convert(tmp_path, **kw):
    md = tmp_path / "doc.md"
    md.write_text(UNTAGGED_C, encoding="utf-8")
    return cli.convert(str(md), str(tmp_path / "doc.pdf"),
                       use_dot=False, use_mermaid=False, **kw)


def test_convert_highlights_by_default(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert(tmp_path)
    assert seen["style"] == "pygments"
    assert "--highlight-style=pygments" in seen["cmd"]
    assert "```c\n#include <stdio.h>\n```" in seen["markdown"]
    assert seen["css"].endswith("code span.kw { color: #007020; }\n")


def test_convert_passes_the_chosen_style(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert(tmp_path, highlight_style="breezedark")
    assert seen["style"] == "breezedark"
    assert "--highlight-style=breezedark" in seen["cmd"]


def test_no_highlight_skips_guessing_and_css(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert(tmp_path, use_highlight=False)
    assert "style" not in seen
    assert "--no-highlight" in seen["cmd"]
    assert not any(a.startswith("--highlight-style") for a in seen["cmd"])
    assert "```\n#include <stdio.h>\n```" in seen["markdown"]
    assert "span.kw" not in seen["css"]


def test_css_failure_warns_once_and_converts(monkeypatch, tmp_path, capsys):
    seen = capture_pandoc(monkeypatch, css=HighlightError("pandoc is too old"))
    assert convert(tmp_path)
    err = capsys.readouterr().err
    assert err.count("Warning: syntax highlighting disabled: pandoc is too old") == 1
    assert "span.kw" not in seen["css"]


def test_parser_highlight_defaults():
    args = cli.build_parser().parse_args(["in.md"])
    assert args.highlight_style == "pygments"
    assert args.no_highlight is False


def test_parser_rejects_unknown_style(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["--highlight-style", "solarized", "in.md"])
    assert exc.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_main_passes_highlight_options(monkeypatch, tmp_path):
    md = tmp_path / "doc.md"
    md.write_text("# T\n", encoding="utf-8")
    seen = {}

    def fake_convert(input_path, pdf, **kw):
        seen.update(kw)
        return True

    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "convert", fake_convert)
    monkeypatch.setattr(cli.sys, "argv", ["md2pdf", "--pdf-engine", "wkhtmltopdf",
                                          "--no-highlight", "--highlight-style", "kate",
                                          str(md), str(tmp_path / "o.pdf")])
    try:
        cli.main()
    except SystemExit as exc:
        assert not exc.code
    assert seen["use_highlight"] is False
    assert seen["highlight_style"] == "kate"


# --- pandoc_highlight_args ---

@pytest.mark.parametrize("version, on, off", [
    ("pandoc 3.1.3", ["--highlight-style=tango"], ["--no-highlight"]),
    ("pandoc 3.8", ["--syntax-highlighting=tango"], ["--syntax-highlighting=none"]),
    ("pandoc 3.9.0.1", ["--syntax-highlighting=tango"], ["--syntax-highlighting=none"]),
    ("pandoc.exe 4.0", ["--syntax-highlighting=tango"], ["--syntax-highlighting=none"]),
])
def test_highlight_args_follow_the_pandoc_version(monkeypatch, version, on, off):
    fake_pandoc(monkeypatch, done(out=version + "\nFeatures: +server\n"))
    assert cli.pandoc_highlight_args("tango") == on
    assert cli.pandoc_highlight_args(None) == off


@pytest.mark.parametrize("result", [
    OSError("no pandoc"),
    subprocess.TimeoutExpired("pandoc", 30),
    done(rc=1, out="pandoc 3.9\n"),
    done(out="garbage\n"),
    done(out=""),
])
def test_highlight_args_fall_back_to_the_old_flags(monkeypatch, result):
    fake_pandoc(monkeypatch, result)
    assert cli.pandoc_highlight_args("tango") == ["--highlight-style=tango"]
    assert cli.pandoc_highlight_args(None) == ["--no-highlight"]


def test_pandoc_version_is_queried_once(monkeypatch):
    calls = fake_pandoc(monkeypatch, done(out="pandoc 3.8\n"))
    cli.pandoc_highlight_args("tango")
    cli.pandoc_highlight_args(None)
    assert calls == [["pandoc", "--version"]]


def test_empty_block_keeps_fences_paired():
    text = ("```\n```\n\nFill it in.\n\n```\nplain output\n```\n\n"
            "Then call std::sort on it.\n\n```\nmore output\n```\n")
    assert cli.preprocess_code_languages(text) == text


def test_longer_fence_tags_only_the_outer_opening():
    text = "````\n```\n#include <stdio.h>\n```\n````\n"
    assert cli.preprocess_code_languages(text) == (
        "````c\n```\n#include <stdio.h>\n```\n````\n")


def test_longer_closing_fence_keeps_pairing():
    text = ("```\nplain\n`````\n\nthen std::sort\n\n```\nmore\n```\n\n"
            "call std::sort here\n\n```\nlast\n```\n")
    assert cli.preprocess_code_languages(text) == text


def test_untagged_c_block_after_empty_block_is_tagged():
    text = "```\n```\n\n```\n#include <stdio.h>\n```\n"
    assert cli.preprocess_code_languages(text) == (
        "```\n```\n\n```c\n#include <stdio.h>\n```\n")


# --- --syntax-definition ------------------------------------------------------

def test_convert_passes_syntax_definitions_as_absolute_paths(monkeypatch, tmp_path):
    # pandoc runs in the document's directory, so a relative path must not
    # reach it as it was typed.
    seen = capture_pandoc(monkeypatch)
    (tmp_path / "a.xml").write_text("<language/>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    other = os.path.join(str(tmp_path), "b.xml")
    assert convert(tmp_path, syntax_definitions=["a.xml", other])
    assert [a for a in seen["cmd"] if a.startswith("--syntax-definition")] == [
        f"--syntax-definition={os.path.join(os.getcwd(), 'a.xml')}",
        f"--syntax-definition={other}",
    ]


def test_convert_passes_no_syntax_definition_by_default(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert(tmp_path)
    assert not any(a.startswith("--syntax-definition") for a in seen["cmd"])


def test_no_highlight_drops_the_syntax_definitions(monkeypatch, tmp_path):
    seen = capture_pandoc(monkeypatch)
    assert convert(tmp_path, use_highlight=False, syntax_definitions=["/x/a.xml"])
    assert not any(a.startswith("--syntax-definition") for a in seen["cmd"])


def test_parser_collects_repeated_syntax_definitions(monkeypatch, tmp_path):
    (tmp_path / "a.xml").write_text("<language/>", encoding="utf-8")
    (tmp_path / "b.xml").write_text("<language/>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    args = cli.build_parser().parse_args(
        ["--syntax-definition", "a.xml", "--syntax-definition", "b.xml", "in.md"])
    assert args.syntax_definition == [os.path.join(os.getcwd(), "a.xml"),
                                      os.path.join(os.getcwd(), "b.xml")]
    assert cli.build_parser().parse_args(["in.md"]).syntax_definition == []


def test_parser_rejects_a_missing_syntax_definition(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(
            ["--syntax-definition", str(tmp_path / "absent.xml"), "in.md"])
    assert exc.value.code == 2
    assert "no such file" in capsys.readouterr().err


def test_main_passes_the_syntax_definitions(monkeypatch, tmp_path):
    md = tmp_path / "doc.md"
    md.write_text("# T\n", encoding="utf-8")
    xml = tmp_path / "lang.xml"
    xml.write_text("<language/>", encoding="utf-8")
    seen = {}

    def fake_convert(input_path, pdf, **kw):
        seen.update(kw)
        return True

    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "convert", fake_convert)
    monkeypatch.setattr(cli.sys, "argv", ["md2pdf", "--pdf-engine", "wkhtmltopdf",
                                          "--syntax-definition", str(xml),
                                          str(md), str(tmp_path / "o.pdf")])
    try:
        cli.main()
    except SystemExit as exc:
        assert not exc.code
    assert seen["syntax_definitions"] == [str(xml)]


# --- the syntax directory -----------------------------------------------------

def _main_syntax_definitions(monkeypatch, tmp_path, *options):
    md = tmp_path / "doc.md"
    md.write_text("# T\n", encoding="utf-8")
    seen = {}

    def fake_convert(input_path, pdf, **kw):
        seen.update(kw)
        return True

    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "convert", fake_convert)
    monkeypatch.setattr(cli.sys, "argv", ["md2pdf", "--pdf-engine", "wkhtmltopdf",
                                          *options, str(md), str(tmp_path / "o.pdf")])
    try:
        cli.main()
    except SystemExit as exc:
        assert not exc.code
    return seen["syntax_definitions"]


def _syntax_dir(monkeypatch, tmp_path, *names):
    directory = tmp_path / "syntax"
    directory.mkdir()
    for name in names:
        (directory / name).write_text("<language/>", encoding="utf-8")
    monkeypatch.setenv("MD2PDF_SYNTAX_DIR", str(directory))
    return directory


def test_syntax_dir_is_under_the_data_home(monkeypatch, tmp_path):
    monkeypatch.delenv("MD2PDF_SYNTAX_DIR")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert cli.syntax_dir() == os.path.join(str(tmp_path), "md2pdf", "syntax")


def test_syntax_dir_is_under_localappdata_on_windows(monkeypatch, tmp_path):
    monkeypatch.delenv("MD2PDF_SYNTAX_DIR")
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr(cli, "WINDOWS", True)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert cli.syntax_dir() == os.path.join(str(tmp_path), "md2pdf", "syntax")


def test_syntax_dir_gives_its_xml_files_in_name_order(monkeypatch, tmp_path):
    directory = _syntax_dir(monkeypatch, tmp_path, "b.xml", "A.XML", "notes.txt")
    (directory / "sub.xml").mkdir()
    assert cli.syntax_dir_definitions() == [str(directory / "A.XML"),
                                            str(directory / "b.xml")]


def test_missing_default_syntax_dir_is_silent(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("MD2PDF_SYNTAX_DIR")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert cli.syntax_dir_definitions() == []
    assert capsys.readouterr().err == ""


def test_missing_named_syntax_dir_warns(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MD2PDF_SYNTAX_DIR", str(tmp_path / "absent"))
    assert cli.syntax_dir_definitions() == []
    assert "Warning: MD2PDF_SYNTAX_DIR: cannot read" in capsys.readouterr().err


def test_main_loads_the_syntax_dir_after_the_named_files(monkeypatch, tmp_path):
    directory = _syntax_dir(monkeypatch, tmp_path, "dir.xml")
    named = tmp_path / "named.xml"
    named.write_text("<language/>", encoding="utf-8")
    assert _main_syntax_definitions(
        monkeypatch, tmp_path, "--syntax-definition", str(named)
    ) == [str(named), str(directory / "dir.xml")]


def test_no_syntax_dir_keeps_only_the_named_files(monkeypatch, tmp_path):
    _syntax_dir(monkeypatch, tmp_path, "dir.xml")
    named = tmp_path / "named.xml"
    named.write_text("<language/>", encoding="utf-8")
    assert _main_syntax_definitions(
        monkeypatch, tmp_path, "--no-syntax-dir", "--syntax-definition", str(named)
    ) == [str(named)]


def test_no_highlight_does_not_read_the_syntax_dir(monkeypatch, tmp_path):
    _syntax_dir(monkeypatch, tmp_path, "dir.xml")
    assert _main_syntax_definitions(monkeypatch, tmp_path, "--no-highlight") == []
