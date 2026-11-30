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


@pytest.fixture
def data_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.delenv("PUPPETEER_SKIP_DOWNLOAD", raising=False)
    return tmp_path


def mmdc_path(data_home):
    return data_home / "md2pdf" / f"mermaid-cli-{VERSION}" / "node_modules" / ".bin" / "mmdc"


def installing_npm(data_home):
    """npm stub: `install` creates mmdc, `mmdc --version` prints the pin."""
    def handler(cmd, kw):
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
    cmd, kw = run.calls[0]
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
    assert "PUPPETEER_SKIP_DOWNLOAD" not in run.calls[0][1]["env"]


def test_pinned_mmdc_npm_failure_raises_and_cleans(monkeypatch, data_home):
    def handler(cmd, kw):
        os.makedirs(cli.mermaid_dir(), exist_ok=True)
        return done(rc=1, err="npm error code E404\nnpm error 404 Not Found\n")
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="npm install failed: npm error 404 Not Found"):
        cli.pinned_mmdc()
    assert not os.path.exists(cli.mermaid_dir())


def test_pinned_mmdc_npm_timeout_raises(monkeypatch, data_home):
    def handler(cmd, kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    fake_which(monkeypatch, {"npm": "/usr/bin/npm"})
    with pytest.raises(MermaidError, match="npm install timed out"):
        cli.pinned_mmdc()


def test_pinned_mmdc_wrong_version_after_install_raises(monkeypatch, data_home):
    def handler(cmd, kw):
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
