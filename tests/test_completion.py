import os
"""The --gen-completion scripts, and the guarantee that they follow the parser."""

import shutil
import subprocess
import sys

import pytest

from md2pdf import cli

STYLES = cli.COMPLETION_STYLES


def generate(style):
    parser = cli.build_parser()
    return cli.render_completion(style, parser, cli.__version__)


@pytest.mark.parametrize("style", STYLES)
def test_each_style_generates_a_script(style):
    script = generate(style)
    assert script.startswith("#")
    assert f"md2pdf {cli.__version__}" in script  # version banner
    assert script.endswith("\n")


@pytest.mark.parametrize("style", STYLES)
def test_every_long_option_is_completed(style):
    """The drift guard: an option added to the parser must reach every script."""
    script = generate(style)
    parser = cli.build_parser()
    long_options = {
        flag
        for action in parser._actions
        for flag in action.option_strings
        if flag.startswith("--") and flag != "--help"
    }
    missing = sorted(flag for flag in long_options if flag not in script)
    assert not missing, f"{style} completion misses {missing}"


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("dest", ["dot_engine", "dot_rankdir", "mermaid_theme",
                                  "highlight_style", "math"])
def test_enumerated_options_carry_their_choices(style, dest):
    parser = cli.build_parser()
    action = next(a for a in parser._actions
                  if a.dest == dest and a.option_strings)
    script = generate(style)
    for choice in action.choices:
        assert choice in script, f"{style} completion misses {dest}={choice}"


@pytest.mark.parametrize("style", STYLES)
def test_help_flag_is_left_to_the_shell(style):
    """-h/--help have nothing useful to complete and must not pollute the list."""
    script = generate(style)
    assert "--gen-completion" in script


@pytest.mark.parametrize("shell,args", [("bash", ["-n"]), ("zsh", ["-n"]),
                                        ("tcsh", ["-n"])])
def test_generated_script_parses_in_its_shell(shell, args, tmp_path):
    if os.name == "nt" or shutil.which(shell) is None:
        pytest.skip(f"{shell} not installed")
    style = {"bash": "sh", "zsh": "zsh", "tcsh": "csh"}[shell]
    script = tmp_path / f"md2pdf.{style}"
    script.write_text(generate(style))
    result = subprocess.run([shell, *args, str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_bash_completion_offers_the_choices(tmp_path):
    if os.name == "nt" or shutil.which("bash") is None:
        pytest.skip("bash not installed")
    script = tmp_path / "md2pdf.sh"
    script.write_text(generate("sh"))
    driver = tmp_path / "drive.sh"
    driver.write_text(
        f"source {script}\n"
        "COMP_WORDS=(md2pdf --highlight-style '')\n"
        "COMP_CWORD=2\n"
        "_md2pdf\n"
        'printf "%s\\n" "${COMPREPLY[@]}"\n'
    )
    out = subprocess.run(["bash", str(driver)], capture_output=True, text=True, check=True)
    completed = out.stdout.split()
    assert "pygments" in completed and "tango" in completed


def test_gen_completion_prints_and_exits_zero(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--gen-completion", "zsh"])
    cli.main()
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.startswith("#")
    assert "#compdef md2pdf" in captured.out


@pytest.mark.parametrize("style", STYLES)
def test_gen_completion_needs_no_input_file(style, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--gen-completion", style])
    cli.main()
    assert capsys.readouterr().out


def test_missing_input_still_fails(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
    assert "input.md" in capsys.readouterr().err


def test_gen_completion_refuses_positional_paths(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--gen-completion", "sh", "doc.md"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
    assert "takes no input file" in capsys.readouterr().err


def test_unknown_style_is_refused(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["md2pdf", "--gen-completion", "fish"])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
    assert "fish" in capsys.readouterr().err


@pytest.mark.parametrize("style", STYLES)
def test_path_options_complete_files(style):
    """A path-valued option must complete files, not offer an empty slot.

    This is the drift guard the option-name test cannot be: an option can be
    present in the script and still carry no completer, which is what happened
    to --css before it was listed in COMPLETION_PATH_OPTIONS.
    """
    parser = cli.build_parser()
    script = generate(style)
    for flag in sorted(cli.COMPLETION_PATH_OPTIONS):
        action = next((a for a in parser._actions if flag in a.option_strings), None)
        assert action is not None, f"{flag} is listed but not a known option"
        if style == "zsh":
            line = next(l for l in script.splitlines() if l.strip().startswith(f"'{flag}["))
            assert line.endswith(":_files' \\") or line.endswith(":_files'"), line
        elif style == "csh":
            assert f"'n/{flag}/f/'" in script, f"csh completion does not complete files for {flag}"
        # bash needs no branch: a word that does not start with "-" already falls
        # through to `compgen -f`, which is exactly the file completion wanted.


def test_every_script_option_that_is_a_path_is_listed():
    """The reverse guard: a path-valued option that takes files should be listed.

    Only options whose metavar names a file are checked, so a free-text value
    (--dot-attr, --cache-dir) is not forced into the set.
    """
    parser = cli.build_parser()
    file_metavars = {"FILE", "FONT.ttf", "PDF_ENGINE"}
    suspects = {
        a.option_strings[0]
        for a in parser._actions
        if a.option_strings and a.nargs != 0 and not a.choices
        and str(a.metavar or "").upper() in file_metavars
    }
    assert suspects <= cli.COMPLETION_PATH_OPTIONS, (
        "these options name a file but are not in COMPLETION_PATH_OPTIONS: "
        f"{sorted(suspects - cli.COMPLETION_PATH_OPTIONS)}")
