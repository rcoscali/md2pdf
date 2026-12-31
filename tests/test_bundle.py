import os
import subprocess
import sys

import pytest

from md2pdf import cli


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    for sub in ("pandoc", "graphviz/bin", "weasyprint", "fonts"):
        (tmp_path / sub).mkdir(parents=True)
    make_tool(tmp_path / "pandoc", "pandoc")
    monkeypatch.setenv("MD2PDF_BUNDLE", str(tmp_path))
    return tmp_path


def make_tool(directory, name):
    """An executable file named like the program of the bundle."""
    path = directory / (name + ".exe" if cli.WINDOWS else name)
    path.write_bytes(b"")
    path.chmod(0o755)
    return path


def test_no_bundle_changes_nothing(monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    before = os.environ["PATH"]
    cli.use_bundle_tools()
    assert cli.bundle_dir() is None
    assert os.environ["PATH"] == before
    assert cli.bundle_font_css() == ""
    assert cli.bundled_weasyprint() is None


def test_bundle_dirs_come_first_on_path(bundle, monkeypatch):
    monkeypatch.setenv("PATH", os.pathsep.join(["/usr/bin", "/opt/old-pandoc"]))
    cli.use_bundle_tools()
    parts = os.environ["PATH"].split(os.pathsep)
    assert parts[:2] == [str(bundle / "pandoc"), str(bundle / "graphviz" / "bin")]
    assert parts[2:] == ["/usr/bin", "/opt/old-pandoc"]


def test_missing_bundle_dir_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setenv("MD2PDF_BUNDLE", str(tmp_path / "gone"))
    with pytest.raises(SystemExit) as exc:
        cli.use_bundle_tools()
    assert "MD2PDF_BUNDLE" in str(exc.value)


def test_bundled_weasyprint_is_used(bundle, monkeypatch):
    # The bundle names the versions it carries; build.ps1 ran the check.
    (bundle / "VERSIONS.txt").write_text(
        "md2pdf       1.9.0   https://github.com/rcoscali/md2pdf\n"
        f"weasyprint   {cli.WEASYPRINT_VERSION}   https://github.com/Kozea/WeasyPrint\n",
        encoding="utf-8")
    monkeypatch.setattr(cli, "weasyprint_version",
                        lambda exe: pytest.fail("must not launch weasyprint"))
    assert cli.pinned_weasyprint() == cli.bundled_weasyprint()


def test_bundle_without_versions_txt_falls_back_to_asking(bundle, monkeypatch):
    # No VERSIONS.txt (an old package): the program is asked, as it used to be.
    make_tool(bundle / "weasyprint", "weasyprint")
    asked = []
    monkeypatch.setattr(cli, "weasyprint_version",
                        lambda exe: asked.append(exe) or cli.WEASYPRINT_VERSION)
    assert cli.pinned_weasyprint() == cli.bundled_weasyprint()
    assert asked == [cli.bundled_weasyprint()]


def test_a_declared_version_is_believed_without_asking(bundle, monkeypatch):
    # The whole point: the onefile executable is never unpacked to ask.
    make_tool(bundle / "weasyprint", "weasyprint")
    (bundle / "VERSIONS.txt").write_text(
        f"weasyprint   {cli.WEASYPRINT_VERSION}   https://example.invalid/w\n",
        encoding="utf-8")
    monkeypatch.setattr(cli, "weasyprint_version",
                        lambda exe: pytest.fail("must not launch weasyprint"))
    assert cli.pinned_weasyprint() == cli.bundled_weasyprint()


def test_bundle_declaring_another_version_is_damaged(bundle, monkeypatch):
    make_tool(bundle / "weasyprint", "weasyprint")
    (bundle / "VERSIONS.txt").write_text(
        "weasyprint   66.0   https://example.invalid/w\n", encoding="utf-8")
    monkeypatch.setattr(cli, "weasyprint_version",
                        lambda exe: pytest.fail("must not launch weasyprint"))
    with pytest.raises(SystemExit) as exc:
        cli.pinned_weasyprint()
    assert "reports version 66.0 instead of" in str(exc.value)


def test_damaged_bundle_is_an_error(bundle, monkeypatch):
    # wrong version, then missing: never a venv, never a subprocess
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("ran " + str(a)))
    for reported in ("66.0", None):
        monkeypatch.setattr(cli, "weasyprint_version", lambda exe, r=reported: r)
        with pytest.raises(SystemExit) as exc:
            cli.pinned_weasyprint()
        assert "reinstall" in str(exc.value).lower()


def test_damaged_bundle_says_what_is_wrong(bundle, monkeypatch):
    exe = os.path.basename(cli.bundled_weasyprint())
    monkeypatch.setattr(cli, "weasyprint_version", lambda exe: None)
    with pytest.raises(SystemExit) as exc:
        cli.pinned_weasyprint()
    assert f"{exe} is missing" in str(exc.value)
    make_tool(bundle / "weasyprint", "weasyprint")
    monkeypatch.setattr(cli, "weasyprint_version", lambda exe: "66.0")
    with pytest.raises(SystemExit) as exc:
        cli.pinned_weasyprint()
    message = str(exc.value)
    assert f"reports version 66.0 instead of {cli.WEASYPRINT_VERSION}" in message
    assert "missing" not in message


def test_empty_path_gets_no_empty_entry(bundle, monkeypatch):
    # an empty entry in PATH means the current directory
    for value in (None, ""):
        if value is None:
            monkeypatch.delenv("PATH", raising=False)
        else:
            monkeypatch.setenv("PATH", value)
        cli.use_bundle_tools()
        assert os.environ["PATH"].split(os.pathsep) == [
            str(bundle / "pandoc"), str(bundle / "graphviz" / "bin")]


def test_bundle_without_pandoc_is_an_error(bundle, monkeypatch):
    for f in (bundle / "pandoc").iterdir():
        f.unlink()
    with pytest.raises(SystemExit) as exc:
        cli.use_bundle_tools()
    message = str(exc.value)
    assert "damaged" in message and "reinstall" in message.lower() and "pandoc" in message


def test_bundle_without_graphviz_is_not_an_error(bundle, monkeypatch):
    (bundle / "graphviz" / "bin").rmdir()
    monkeypatch.setenv("PATH", "/usr/bin")         # restored after the test
    cli.use_bundle_tools()
    assert cli.bundle_tool("dot") == "dot"


def test_bundle_tool_gives_the_bundled_programs(bundle):
    pandoc = bundle / "pandoc" / ("pandoc.exe" if cli.WINDOWS else "pandoc")
    dot = make_tool(bundle / "graphviz" / "bin", "dot")
    unflatten = make_tool(bundle / "graphviz" / "bin", "unflatten")
    assert cli.bundle_tool("pandoc") == str(pandoc)
    assert cli.bundle_tool("dot") == str(dot)
    assert cli.bundle_tool("unflatten") == str(unflatten)
    assert cli.bundle_tool("node") == "node"          # not in the bundle


def test_bundle_tool_without_bundle_is_the_bare_name(monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    for name in ("pandoc", "dot", "unflatten"):
        assert cli.bundle_tool(name) == name


def test_bundled_programs_are_run_by_path(bundle, monkeypatch):
    dot = make_tool(bundle / "graphviz" / "bin", "dot")
    unflatten = make_tool(bundle / "graphviz" / "bin", "unflatten")
    ran = []

    def fake_run(cmd, *args, **kwargs):
        ran.append(cmd[0])
        return subprocess.CompletedProcess(cmd, 1, b"", b"")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    assert cli.dot_available()
    cli.render_dot_png("digraph { a }")
    cli.unflatten_source("digraph { a }")
    assert ran == [str(dot), str(unflatten)]


def test_conversion_runs_the_bundled_pandoc(bundle, tmp_path, monkeypatch):
    pandoc = str(bundle / "pandoc" / ("pandoc.exe" if cli.WINDOWS else "pandoc"))
    ran = []

    def fake_run(cmd, *args, **kwargs):
        ran.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    monkeypatch.setattr(cli, "pdf_engine_available", lambda engine: True)
    # The fake pandoc reports no version: keep that out of the process-wide
    # caches, which monkeypatch restores whatever the outcome.
    monkeypatch.setattr(cli, "_pandoc_version", [])
    monkeypatch.setattr(cli, "_mmdc_resolved", [])
    monkeypatch.setattr(cli, "_plantuml_resolved", {})
    monkeypatch.setattr(cli, "_mathjax_resolved", [])
    assert cli.pandoc_available()
    md = tmp_path / "doc.md"
    md.write_text("# T\n", encoding="utf-8")
    assert cli.convert(str(md), str(tmp_path / "doc.pdf"), use_dot=False,
                       use_mermaid=False, use_plantuml=False, pdf_engine="weasyprint")
    conversion = [cmd for cmd in ran if "--standalone" in cmd]
    assert len(conversion) == 1 and conversion[0][0] == pandoc
    assert all(cmd[0] != "pandoc" for cmd in ran)


def test_main_calls_use_bundle_tools_after_the_console_setup(monkeypatch):
    calls = []

    class Console:
        encoding = "cp1252"

        def reconfigure(self, **kwargs):
            calls.append("reconfigure")

        def write(self, text):
            pass

        def flush(self):
            pass

    class Called(Exception):
        pass

    def fake_use_bundle_tools():
        calls.append("use_bundle_tools")
        raise Called

    monkeypatch.setattr(sys, "stdout", Console())
    monkeypatch.setattr(sys, "stderr", Console())
    monkeypatch.setattr(cli, "use_bundle_tools", fake_use_bundle_tools)
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--version"])
    with pytest.raises(Called):
        cli.main()
    assert calls == ["reconfigure", "reconfigure", "use_bundle_tools"]


def write_fonts(bundle, *names):
    for name in names:
        (bundle / "fonts" / name).write_bytes(b"")


def test_oblique_fonts_are_italic(bundle):
    write_fonts(bundle, "DejaVuSans-Oblique.ttf")
    css = cli.bundle_font_css()
    assert 'font-family: "DejaVu Sans"' in css
    assert "font-style: italic" in css and "font-weight: normal" in css


def test_bold_mono_font_is_the_mono_family(bundle):
    write_fonts(bundle, "DejaVuSansMono-Bold.ttf")
    css = cli.bundle_font_css()
    assert css.count("@font-face") == 1
    assert 'font-family: "DejaVu Sans Mono"' in css
    assert "font-weight: bold" in css and "font-style: normal" in css


def test_bundle_without_fonts_has_no_font_css(bundle):
    (bundle / "fonts").rmdir()
    assert cli.bundle_font_css() == ""


def test_font_face_urls_are_file_uris(tmp_path, monkeypatch):
    root = tmp_path / "md2 pdf é"
    (root / "fonts").mkdir(parents=True)
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSansMono.ttf"):
        (root / "fonts" / name).write_bytes(b"")
    monkeypatch.setenv("MD2PDF_BUNDLE", str(root))
    css = cli.bundle_font_css()
    assert css.count("@font-face") == 3
    assert (root / "fonts" / "DejaVuSans-Bold.ttf").as_uri() in css   # percent-encoded
    assert 'font-family: "DejaVu Sans"' in css and 'font-family: "DejaVu Sans Mono"' in css
    assert "font-weight: bold" in css


# The emoji font: md2pdf carries its own, because asking the machine gives a
# different answer on each platform (Debian CBDT, Fedora COLRv1, Windows
# Segoe UI Emoji), and weasyprint only colours the bitmap one.

def test_emoji_font_comes_from_the_bundle(bundle):
    write_fonts(bundle, "NotoColorEmoji.ttf")
    assert cli.emoji_font_path() == str(bundle / "fonts" / "NotoColorEmoji.ttf")


def test_emoji_font_falls_back_to_the_installed_copy(tmp_path, monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    installed = tmp_path / "NotoColorEmoji.ttf"
    installed.write_bytes(b"")
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(installed))
    assert cli.emoji_font_path() == str(installed)


def test_no_emoji_font_anywhere_is_not_an_error(tmp_path, monkeypatch):
    """Absence is a supported state: the MSI feature declined, the file
    deleted from the zip, a pip install, a source checkout."""
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(tmp_path / "absent.ttf"))
    assert cli.emoji_font_path() is None


def test_the_bundle_wins_over_the_installed_copy(bundle, tmp_path, monkeypatch):
    write_fonts(bundle, "NotoColorEmoji.ttf")
    other = tmp_path / "elsewhere.ttf"
    other.write_bytes(b"")
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(other))
    assert cli.emoji_font_path() == str(bundle / "fonts" / "NotoColorEmoji.ttf")


def test_emoji_font_css_names_the_family(tmp_path, monkeypatch):
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    installed = tmp_path / "NotoColorEmoji.ttf"
    installed.write_bytes(b"")
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(installed))
    css = cli.emoji_font_css()
    assert '@font-face' in css
    assert f'font-family: "{cli.EMOJI_FONT_FAMILY}"' in css
    assert installed.as_uri() in css


def test_emoji_font_css_is_empty_without_the_font(tmp_path, monkeypatch):
    """No font, no rule: the family does not resolve and the stack falls
    through, which is what md2pdf did before it carried a font."""
    monkeypatch.delenv("MD2PDF_BUNDLE", raising=False)
    monkeypatch.setattr(cli, "SYSTEM_EMOJI_FONT", str(tmp_path / "absent.ttf"))
    assert cli.emoji_font_css() == ""


def test_every_font_stack_reaches_the_emoji_family():
    """Four stacks: body, code, and the two of the footer template. Missing
    one renders emoji from a different font there than in the body."""
    stacks = [line for line in (cli.CSS_TEMPLATE + cli.PAGE_NUMBER_CSS).splitlines()
              if "font-family:" in line and "DejaVu" in line]
    assert len(stacks) == 4
    for line in stacks:
        assert cli.EMOJI_FONT_FAMILY in line, line
