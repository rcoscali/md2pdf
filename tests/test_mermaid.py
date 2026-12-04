import json
import os
import subprocess

import pytest

from md2pdf import cli
from md2pdf.cli import MermaidError

VERSION = cli.MERMAID_CLI_VERSION


def done(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


class FakeRun:
    """Stands in for subprocess.run; records every call."""

    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        return self.handler(cmd, kw)


def fake_which(monkeypatch, found):
    monkeypatch.setattr(cli.shutil, "which", lambda name: found.get(name))
    # Only what the test declares exists: not the browsers of this machine.
    monkeypatch.setattr(cli, "WINDOWS_BROWSER_ROOTS", ())


@pytest.fixture(autouse=True)
def reset_mmdc_cache():
    cli._mmdc_resolved.clear()
    yield
    cli._mmdc_resolved.clear()


@pytest.fixture
def data_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.delenv("PUPPETEER_SKIP_DOWNLOAD", raising=False)
    return tmp_path


def mmdc_path(data_home):
    name = "mmdc.cmd" if cli.WINDOWS else "mmdc"
    return data_home / "md2pdf" / f"mermaid-cli-{VERSION}" / "node_modules" / ".bin" / name


def installing_npm(data_home):
    """npm stub: `install` creates mmdc, `mmdc --version` prints the pin."""
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        if cmd[1] == "install":
            exe = mmdc_path(data_home)
            exe.parent.mkdir(parents=True)
            exe.write_text("")
            return done()
        if cmd[1:] == ["--version"]:
            return done(out=VERSION + "\n")
        raise AssertionError(cmd)
    return FakeRun(handler)


def test_mermaid_dir_is_under_data_home(data_home):
    assert cli.mermaid_dir() == str(data_home / "md2pdf" / f"mermaid-cli-{VERSION}")


def test_mermaid_browser_returns_first_found(monkeypatch):
    fake_which(monkeypatch, {"chromium": "/usr/bin/chromium",
                             "chromium-browser": "/usr/bin/chromium-browser"})
    assert cli.mermaid_browser() == "/usr/bin/chromium"


def test_mermaid_browser_none(monkeypatch):
    fake_which(monkeypatch, {})
    assert cli.mermaid_browser() is None


def test_mermaid_reason_prefers_error_line():
    err = "warn\nError: Parse error on line 2:\n    at stack (x.js:1)\n"
    assert cli._mermaid_reason(err) == "Error: Parse error on line 2:"


def test_mermaid_reason_falls_back_to_last_line():
    assert cli._mermaid_reason("npm error code E404\nnpm error 404 Not Found\n\n") \
        == "npm error 404 Not Found"
    assert cli._mermaid_reason("") == "no error message"


def test_pinned_mmdc_already_installed_skips_npm(monkeypatch, data_home):
    exe = mmdc_path(data_home)
    exe.parent.mkdir(parents=True)
    exe.write_text("")
    run = FakeRun(lambda cmd, kw: done(out=VERSION + "\n"))
    monkeypatch.setattr(cli.subprocess, "run", run)
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    assert cli.pinned_mmdc() == str(exe)
    assert [c[0] for c in run.calls] == [[str(exe), "--version"]]


def test_pinned_mmdc_without_npm_raises(monkeypatch, data_home):
    fake_which(monkeypatch, {})
    with pytest.raises(MermaidError, match="npm not found"):
        cli.pinned_mmdc()


def test_pinned_mmdc_installs_without_browser_download(monkeypatch, data_home, capsys):
    run = installing_npm(data_home)
    monkeypatch.setattr(cli.subprocess, "run", run)
    fake_which(monkeypatch, {"npm": "/usr/bin/npm", "google-chrome": "/usr/bin/google-chrome"})
    assert cli.pinned_mmdc() == str(mmdc_path(data_home))
    cmd, kw = run.calls[1]
    assert cmd == ["/usr/bin/npm", "install", "--prefix", cli.mermaid_dir(),
                   "--no-audit", "--no-fund", "--loglevel=error",
                   f"@mermaid-js/mermaid-cli@{VERSION}"]
    assert kw["env"]["PUPPETEER_SKIP_DOWNLOAD"] == "1"
    assert kw["timeout"] == cli.MERMAID_INSTALL_TIMEOUT
    assert f"installing mermaid-cli {VERSION}" in capsys.readouterr().err


def test_pinned_mmdc_lets_puppeteer_download_without_browser(monkeypatch, data_home):
    run = installing_npm(data_home)
    monkeypatch.setattr(cli.subprocess, "run", run)
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    cli.pinned_mmdc()
    assert "PUPPETEER_SKIP_DOWNLOAD" not in run.calls[1][1]["env"]


def test_pinned_mmdc_npm_failure_raises_and_cleans(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        os.makedirs(cli.mermaid_dir(), exist_ok=True)
        return done(rc=1, err="npm error code E404\nnpm error 404 Not Found\n")
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="npm install failed: npm error 404 Not Found"):
        cli.pinned_mmdc()
    assert not os.path.exists(cli.mermaid_dir())


def test_pinned_mmdc_npm_timeout_raises(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="npm install timed out"):
        cli.pinned_mmdc()


def test_pinned_mmdc_wrong_version_after_install_raises(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        if cmd[1] == "install":
            exe = mmdc_path(data_home)
            exe.parent.mkdir(parents=True)
            exe.write_text("")
            return done()
        return done(out="10.0.0\n")
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="reports version '10.0.0'"):
        cli.pinned_mmdc()


# --- block options ---

def test_block_theme():
    assert cli.parse_mermaid_block_options("theme=forest") == "forest"


def test_block_options_empty():
    assert cli.parse_mermaid_block_options(None) is None
    assert cli.parse_mermaid_block_options("") is None


@pytest.mark.parametrize("tok, why", [
    ("theme=pink", "unknown theme"),
    ("scale=2", "unknown option"),
    ("forest", "expected KEY=VALUE"),
])
def test_bad_block_option_warns_and_is_ignored(tok, why, capsys):
    assert cli.parse_mermaid_block_options(f"{tok} theme=dark") == "dark"
    err = capsys.readouterr().err
    assert f"ignoring mermaid block option '{tok}'" in err
    assert why in err


def test_unbalanced_quote_warns(capsys):
    assert cli.parse_mermaid_block_options('theme="dark') is None
    assert "ignoring mermaid block option" in capsys.readouterr().err


# --- rendering ---

def rendering_run(seen):
    """mmdc stub: writes a PNG to -o and captures the puppeteer config."""
    def handler(cmd, kw):
        seen["cmd"] = cmd
        if "-p" in cmd:
            with open(cmd[cmd.index("-p") + 1], encoding="utf-8") as f:
                seen["puppeteer"] = json.load(f)
        with open(cmd[cmd.index("-o") + 1], "wb") as f:
            f.write(b"PNGDATA")
        return done()
    return FakeRun(handler)


def test_render_command_with_theme_and_browser(monkeypatch):
    seen = {}
    run = rendering_run(seen)
    monkeypatch.setattr(cli.subprocess, "run", run)
    fake_which(monkeypatch, {"chromium": "/usr/bin/chromium"})
    assert cli.render_mermaid_png("/x/mmdc", "graph TD\n A-->B", 150, "forest") == b"PNGDATA"
    cmd = seen["cmd"]
    assert cmd[0] == "/x/mmdc"
    assert cmd[cmd.index("-s") + 1] == "1.5625"
    assert cmd[cmd.index("-b") + 1] == "white"
    assert "-q" in cmd
    assert cmd[cmd.index("-t") + 1] == "forest"
    assert seen["puppeteer"] == {"executablePath": "/usr/bin/chromium"}
    assert run.calls[0][1]["timeout"] == cli.MERMAID_RENDER_TIMEOUT


def test_render_without_theme_or_browser(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli.subprocess, "run", rendering_run(seen))
    fake_which(monkeypatch, {})
    cli.render_mermaid_png("/x/mmdc", "graph TD\n A-->B", 96, None)
    assert "-t" not in seen["cmd"] and "-p" not in seen["cmd"]
    assert seen["cmd"][seen["cmd"].index("-s") + 1] == "1"


def test_render_failure_raises_with_error_line(monkeypatch):
    err = "Error: Parse error on line 2:\n    at Parser.parseError (x.mjs:1)\n"
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(lambda cmd, kw: done(rc=1, err=err)))
    fake_which(monkeypatch, {})
    with pytest.raises(MermaidError, match="mmdc failed: Error: Parse error on line 2:"):
        cli.render_mermaid_png("/x/mmdc", "graph TD\n A--", 150, None)


def test_render_timeout_raises(monkeypatch):
    def handler(cmd, kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {})
    with pytest.raises(MermaidError, match="timed out"):
        cli.render_mermaid_png("/x/mmdc", "graph TD", 150, None)


# --- preprocessing ---

BLOCK = "```mermaid{info}\ngraph TD\n  A --> B\n```"


def stub_pipeline(monkeypatch, install=lambda: "/x/mmdc", render=None):
    calls = {"install": 0, "themes": []}

    def fake_install():
        calls["install"] += 1
        return install()

    def fake_render(mmdc, source, dpi, theme):
        calls["themes"].append(theme)
        if render:
            return render(source)
        return b"PNG"

    monkeypatch.setattr(cli, "pinned_mmdc", fake_install)
    monkeypatch.setattr(cli, "render_mermaid_png", fake_render)
    return calls


def test_no_mermaid_block_installs_nothing(monkeypatch):
    calls = stub_pipeline(monkeypatch)
    text = "# T\n\n```dot\ndigraph{a}\n```\n"
    assert cli.preprocess_mermaid_blocks(text, True, 150) == text
    assert calls["install"] == 0


def test_disabled_keeps_blocks_without_install(monkeypatch, capsys):
    calls = stub_pipeline(monkeypatch)
    text = BLOCK.format(info=" theme=dark")
    assert cli.preprocess_mermaid_blocks(text, False, 150) == text
    assert calls["install"] == 0
    assert capsys.readouterr().err == ""


def test_block_becomes_image(monkeypatch):
    stub_pipeline(monkeypatch)
    out = cli.preprocess_mermaid_blocks("a\n\n" + BLOCK.format(info="") + "\n\nb", True, 150)
    assert out == ('a\n\n<div class="dot-diagram mermaid-diagram"><img src="'
                   + cli.png_datauri(b"PNG") + '" alt="Mermaid diagram"/></div>\n\nb')


def test_theme_precedence(monkeypatch):
    calls = stub_pipeline(monkeypatch)
    text = BLOCK.format(info=" theme=dark") + "\n\n" + BLOCK.format(info="")
    cli.preprocess_mermaid_blocks(text, True, 150, cli_theme="forest")
    cli.preprocess_mermaid_blocks(BLOCK.format(info=""), True, 150)
    assert calls["themes"] == ["dark", "forest", None]


def test_install_failure_keeps_code_and_warns_once(monkeypatch, capsys):
    def install():
        raise MermaidError("npm not found (install Node.js >= 18.19 and npm)")
    calls = stub_pipeline(monkeypatch, install=install)
    text = BLOCK.format(info=" theme=dark") + "\n\n" + BLOCK.format(info="")
    out = cli.preprocess_mermaid_blocks(text, True, 150)
    assert out == BLOCK.format(info="") + "\n\n" + BLOCK.format(info="")
    assert calls["install"] == 1
    err = capsys.readouterr().err
    assert err.count("Warning: mermaid diagram left as code: npm not found") == 1


def test_render_failure_only_affects_that_block(monkeypatch, capsys):
    def render(source):
        if "BAD" in source:
            raise MermaidError("mmdc failed: Error: Parse error on line 2:")
        return b"PNG"
    stub_pipeline(monkeypatch, render=render)
    bad = "```mermaid\ngraph TD\n  BAD --\n```"
    out = cli.preprocess_mermaid_blocks(bad + "\n\n" + BLOCK.format(info=""), True, 150)
    assert out.startswith(bad + "\n\n<div class=\"dot-diagram mermaid-diagram\">")
    assert "left as code: mmdc failed: Error: Parse error" in capsys.readouterr().err


# --- OS errors must become MermaidError (code-block fallback) ---

def test_pinned_mmdc_wrong_version_removes_install_dir(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        if cmd[1] == "install":
            exe = mmdc_path(data_home)
            exe.parent.mkdir(parents=True)
            exe.write_text("")
            return done()
        return done(out="10.0.0\n")
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError):
        cli.pinned_mmdc()
    assert not os.path.exists(cli.mermaid_dir())


def test_pinned_mmdc_npm_oserror_raises_and_cleans(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v20.11.0\n")
        os.makedirs(cli.mermaid_dir(), exist_ok=True)
        raise FileNotFoundError(2, "No such file or directory", cmd[0])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="cannot install mermaid-cli"):
        cli.pinned_mmdc()
    assert not os.path.exists(cli.mermaid_dir())


def test_pinned_mmdc_unwritable_data_home_raises(monkeypatch, tmp_path):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "file" / "x"))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="cannot install mermaid-cli"):
        cli.pinned_mmdc()


def test_render_oserror_from_run_raises(monkeypatch):
    def handler(cmd, kw):
        raise FileNotFoundError(2, "No such file or directory", cmd[0])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {})
    with pytest.raises(MermaidError, match="mmdc failed"):
        cli.render_mermaid_png("/x/mmdc", "graph TD", 150, None)


def test_render_success_without_output_file_raises(monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(lambda cmd, kw: done()))
    fake_which(monkeypatch, {})
    with pytest.raises(MermaidError, match="mmdc failed"):
        cli.render_mermaid_png("/x/mmdc", "graph TD", 150, None)


# --- wiring ---

def test_parser_mermaid_flags():
    args = cli.build_parser().parse_args(["--no-mermaid", "--mermaid-theme", "dark", "in.md"])
    assert args.no_mermaid is True and args.mermaid_theme == "dark"
    args = cli.build_parser().parse_args(["in.md"])
    assert args.no_mermaid is False and args.mermaid_theme is None


def test_parser_rejects_unknown_theme(capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--mermaid-theme", "pink", "in.md"])


def test_main_passes_mermaid_options_to_convert(monkeypatch, tmp_path):
    md = tmp_path / "doc.md"
    md.write_text("# T\n")
    seen = {}

    def fake_convert(input_path, output_path, **kw):
        seen.update(kw)
        return True

    monkeypatch.setattr(cli, "pandoc_available", lambda: True)
    monkeypatch.setattr(cli, "pinned_weasyprint", lambda: "/x/weasyprint")
    monkeypatch.setattr(cli, "convert", fake_convert)
    monkeypatch.setattr(cli.sys, "argv", ["md2pdf", "--no-mermaid", "--mermaid-theme",
                                          "neutral", str(md), str(tmp_path / "o.pdf")])
    try:
        cli.main()
    except SystemExit as exc:
        assert not exc.code
    assert seen["use_mermaid"] is False and seen["mermaid_theme"] == "neutral"


def test_convert_runs_mermaid_after_dot(monkeypatch, tmp_path):
    md = tmp_path / "doc.md"
    md.write_text("# T\n\n```mermaid\ngraph TD\n```\n")
    order = []

    class Stop(Exception):
        pass

    def fake_dot(text, *a, **kw):
        order.append("dot")
        return text

    def fake_mermaid(text, use_mermaid, dpi, cli_theme=None):
        order.append(("mermaid", use_mermaid, dpi, cli_theme))
        raise Stop

    monkeypatch.setattr(cli, "dot_available", lambda: True)
    monkeypatch.setattr(cli, "preprocess_dot_blocks", fake_dot)
    monkeypatch.setattr(cli, "preprocess_mermaid_blocks", fake_mermaid)
    with pytest.raises(Stop):
        cli.convert(str(md), str(tmp_path / "o.pdf"), dpi=120,
                    use_mermaid=True, mermaid_theme="forest")
    assert order == ["dot", ("mermaid", True, 120, "forest")]


# --- final-review fixes ---

def test_flock_oserror_raises_mermaid_error(monkeypatch, data_home):
    monkeypatch.setattr(cli.subprocess, "run", installing_npm(data_home))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})

    def boom(handle):
        raise OSError(37, "No locks available")
    monkeypatch.setattr(cli, "_lock_file", boom)
    with pytest.raises(MermaidError, match="cannot install mermaid-cli"):
        cli.pinned_mmdc()


def test_failed_install_resolved_once_per_process(monkeypatch):
    calls = stub_pipeline(monkeypatch, install=lambda: (_ for _ in ()).throw(MermaidError("boom")))
    text = BLOCK.format(info="")
    for _ in range(2):
        assert cli.preprocess_mermaid_blocks(text, True, 150) == "```mermaid\ngraph TD\n  A --> B\n```"
    assert calls["install"] == 1


def test_old_node_raises_before_npm(monkeypatch, data_home):
    def handler(cmd, kw):
        if cmd[0] == "node":
            return done(out="v12.22.9\n")
        raise AssertionError(cmd)
    run = FakeRun(handler)
    monkeypatch.setattr(cli.subprocess, "run", run)
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match=r"Node.js >= 18.19 required \(found 12.22.9\)"):
        cli.pinned_mmdc()
    assert all(c[0][0] == "node" for c in run.calls)


def test_missing_node_raises(monkeypatch, data_home):
    def handler(cmd, kw):
        raise FileNotFoundError(2, "No such file", cmd[0])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="Node.js >= 18.19 and npm are required"):
        cli.pinned_mmdc()


def test_supported_node_proceeds_to_install(monkeypatch, data_home):
    monkeypatch.setattr(cli.subprocess, "run", installing_npm(data_home))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    assert cli.pinned_mmdc() == str(mmdc_path(data_home))
