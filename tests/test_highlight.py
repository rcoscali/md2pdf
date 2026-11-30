import json
import shutil
import subprocess

import pytest

from md2pdf import cli
from md2pdf.cli import HighlightError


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
