"""The render cache: keys, storage, the sweep and the settings around them.

The autouse fixture of conftest.py turns the cache off for every test; the
ones here turn it back on, with a directory of their own.
"""

import os
import time

import pytest

from md2pdf import cli


@pytest.fixture
def cache(tmp_path, monkeypatch):
    """A cache turned on, in a directory of its own."""
    root = tmp_path / "cache"
    monkeypatch.setenv("MD2PDF_CACHE", "1")
    monkeypatch.setenv("MD2PDF_CACHE_DIR", str(root))
    monkeypatch.delenv("MD2PDF_CACHE_MAX_AGE", raising=False)
    monkeypatch.setattr(cli, "_cache_ok", [])
    monkeypatch.setattr(cli, "_cache_age", [])
    monkeypatch.setattr(cli, "_cache_swept", [])
    monkeypatch.setattr(cli, "_cache_stats", {})
    return root


def test_cache_is_on_by_default(monkeypatch):
    monkeypatch.delenv("MD2PDF_CACHE", raising=False)
    monkeypatch.setattr(cli, "_cache_ok", [])
    assert cli.cache_enabled()
    assert not cli.cache_forced()


@pytest.mark.parametrize("value", ["0", "off", "no", "false", "none", "disabled", "OFF", " 0 "])
def test_cache_is_off_when_asked(value, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE", value)
    monkeypatch.setattr(cli, "_cache_ok", [])
    assert not cli.cache_enabled()
    assert cli.cache_forced()


def test_cache_dir_defaults_under_the_data_home(monkeypatch):
    monkeypatch.delenv("MD2PDF_CACHE_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", "/data")
    assert cli.cache_dir() == os.path.join("/data", "md2pdf", "cache")


def test_cache_dir_can_be_moved(monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE_DIR", "/elsewhere/cache")
    assert cli.cache_dir() == "/elsewhere/cache"


def test_cache_key_changes_with_any_part():
    base = cli.cache_key("dot", ["2.43.0", "dot", 150, "digraph G {}"])
    assert base == cli.cache_key("dot", ["2.43.0", "dot", 150, "digraph G {}"])
    assert base != cli.cache_key("mermaid", ["2.43.0", "dot", 150, "digraph G {}"])
    assert base != cli.cache_key("dot", ["2.44.0", "dot", 150, "digraph G {}"])
    assert base != cli.cache_key("dot", ["2.43.0", "neato", 150, "digraph G {}"])
    assert base != cli.cache_key("dot", ["2.43.0", "dot", 96, "digraph G {}"])
    assert base != cli.cache_key("dot", ["2.43.0", "dot", 150, "digraph H {}"])


def test_cache_key_separates_joined_parts():
    # Without the separator, ["a", "b"] and ["ab"] would collide.
    assert cli.cache_key("dot", ["a", "b"]) != cli.cache_key("dot", ["ab"])


def test_put_then_get_round_trips(cache):
    cli.cache_put("dot", ["150", "digraph G {}"], b"\x89PNG payload")
    assert cli.cache_get("dot", ["150", "digraph G {}"]) == b"\x89PNG payload"


def test_get_misses_an_entry_never_written(cache):
    assert cli.cache_get("dot", ["150", "digraph G {}"]) is None


def test_a_disabled_cache_writes_nothing(cache, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    monkeypatch.setattr(cli, "_cache_ok", [])
    cli.cache_put("dot", ["150", "digraph G {}"], b"payload")
    assert not cache.exists() or not any(cache.rglob("*.*"))


def test_a_disabled_cache_reads_nothing(tmp_path, monkeypatch):
    # Written while on, then read while off: the file is there, the cache
    # must not look at it.
    monkeypatch.setenv("MD2PDF_CACHE", "1")
    monkeypatch.setenv("MD2PDF_CACHE_DIR", str(tmp_path / "cache"))
    cli.cache_put("dot", ["150", "x"], b"payload")
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    monkeypatch.setattr(cli, "_cache_ok", [])
    assert cli.cache_get("dot", ["150", "x"]) is None


def test_cached_png_renders_once(cache):
    calls = []

    def render():
        calls.append(1)
        return b"png bytes"

    assert cli.cached_png("dot", ["150", "x"], render) == b"png bytes"
    assert cli.cached_png("dot", ["150", "x"], render) == b"png bytes"
    assert len(calls) == 1


def test_cached_png_caches_nothing_it_could_not_render(cache):
    calls = []

    def render():
        calls.append(1)

    assert cli.cached_png("dot", ["150", "x"], render) is None
    assert cli.cached_png("dot", ["150", "x"], render) is None
    assert len(calls) == 2  # a failure is not remembered


def test_cached_text_round_trips(cache):
    svg = "<svg>é</svg>"
    calls = []

    def render():
        calls.append(1)
        return svg

    assert cli.cached_text("plantuml", ["1", "x"], render) == svg
    assert cli.cached_text("plantuml", ["1", "x"], render) == svg
    assert len(calls) == 1


def test_resource_report_counts_hits_and_misses(cache):
    cli.cache_stats_reset()
    cli.cached_png("dot", ["150", "x"], lambda: b"png")
    cli.cached_png("dot", ["150", "x"], lambda: b"png")
    cli.cached_png("dot", ["150", "y"], lambda: b"png")
    assert cli.cache_report() == "dot 1 reused/2 rendered"


def test_resource_report_is_empty_without_hits(cache):
    cli.cache_stats_reset()
    cli.cached_png("dot", ["150", "x"], lambda: b"png")
    assert cli.cache_report() == ""


def test_settings_describe_an_enabled_cache(cache):
    assert cli.cache_settings() == f"{cache} (8h)"


def test_settings_say_off(cache, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    monkeypatch.setattr(cli, "_cache_ok", [])
    assert cli.cache_settings() == "off"


@pytest.mark.parametrize("text,seconds", [
    ("900", 900), ("90s", 90), ("45m", 2700), ("8h", 28800),
    ("7d", 604800), ("1w", 604800), ("0", 0), (" 8h ", 28800),
    ("1.5h", 5400), ("8H", 28800),
])
def test_parse_age(text, seconds):
    assert cli.parse_age(text) == seconds


@pytest.mark.parametrize("text", ["", "abc", "8 hours", "-1h", "h", "8 h 3"])
def test_parse_age_refuses_what_it_cannot_read(text):
    with pytest.raises(ValueError):
        cli.parse_age(text)


@pytest.mark.parametrize("seconds,text", [
    (28800, "8h"), (2700, "45m"), (604800, "7d"), (90, "90s"), (86400, "1d"),
])
def test_format_age_round_trips(seconds, text):
    assert cli.format_age(seconds) == text


def test_format_age_falls_back_to_seconds():
    assert cli.format_age(3600 + 1) == "3601s"


def test_max_age_defaults_to_eight_hours(monkeypatch):
    monkeypatch.delenv("MD2PDF_CACHE_MAX_AGE", raising=False)
    monkeypatch.setattr(cli, "_cache_age", [])
    assert cli.cache_max_age() == 8 * 3600


def test_max_age_empty_is_unset(monkeypatch):
    # A package that has nothing to say leaves an empty variable, not a value.
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "")
    monkeypatch.setattr(cli, "_cache_age", [])
    assert cli.cache_max_age() == 8 * 3600


def test_max_age_reads_the_variable(monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "45m")
    monkeypatch.setattr(cli, "_cache_age", [])
    assert cli.cache_max_age() == 2700


def test_max_age_warns_and_keeps_the_default(monkeypatch, capsys):
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "8 hours")
    monkeypatch.setattr(cli, "_cache_age", [])
    assert cli.cache_max_age() == 8 * 3600
    assert "MD2PDF_CACHE_MAX_AGE" in capsys.readouterr().err


def test_sweep_removes_only_the_old_entries(cache, monkeypatch):
    for name, hours in (("old", 9), ("edge", 7), ("new", 0)):
        path = cache / "dot" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
        stamp = time.time() - hours * 3600
        os.utime(path, (stamp, stamp))
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "8h")
    assert cli._sweep_cache(str(cache), cli.cache_max_age()) == 1
    assert sorted(os.listdir(cache / "dot")) == ["edge", "new"]


def test_sweep_skips_what_is_not_a_file(cache):
    (cache / "dot" / "subdirectory").mkdir(parents=True)
    (cache / "stray").write_bytes(b"x")
    assert cli._sweep_cache(str(cache), 0.001) == 0
    assert (cache / "dot" / "subdirectory").is_dir()


def test_sweep_of_a_missing_directory_is_not_an_error(tmp_path):
    assert cli._sweep_cache(str(tmp_path / "nothing-here"), 3600) == 0


def test_sweep_runs_in_the_background_once_per_process(cache, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "8h")
    path = cache / "dot" / "old"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"x")
    stamp = time.time() - 9 * 3600
    os.utime(path, (stamp, stamp))
    future = cli.cache_sweep_start()
    assert future is not None
    assert future.result(timeout=30) == 1
    assert not path.exists()
    assert cli.cache_sweep_start() is None  # once per process


def test_sweep_is_not_started_without_a_limit(cache, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE_MAX_AGE", "0")
    assert cli.cache_sweep_start() is None


def test_sweep_is_not_started_when_the_cache_is_off(cache, monkeypatch):
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    monkeypatch.setattr(cli, "_cache_ok", [])
    assert cli.cache_sweep_start() is None


def test_cache_options_fill_in_the_environment(monkeypatch):
    monkeypatch.delenv("MD2PDF_CACHE", raising=False)
    monkeypatch.delenv("MD2PDF_CACHE_DIR", raising=False)
    monkeypatch.delenv("MD2PDF_CACHE_MAX_AGE", raising=False)
    parser = cli.build_parser()
    args = parser.parse_args(["--no-cache", "--cache-dir", "here", "--cache-max-age", "45m", "a.md"])
    monkeypatch.setattr(cli, "_cache_ok", [])
    monkeypatch.setattr(cli, "_cache_age", [])
    monkeypatch.setattr(cli, "_cache_swept", [])
    cli.apply_cache_args(parser, args)
    assert os.environ["MD2PDF_CACHE"] == "0"
    assert os.environ["MD2PDF_CACHE_DIR"] == os.path.abspath("here")
    assert os.environ["MD2PDF_CACHE_MAX_AGE"] == "45m"
    assert not cli.cache_enabled()


def test_the_environment_wins_over_the_options(monkeypatch):
    # An installer, or a shell profile, said what to do: an option fills in
    # the default rather than overriding it.
    monkeypatch.setenv("MD2PDF_CACHE", "0")
    parser = cli.build_parser()
    args = parser.parse_args(["--cache", "a.md"])
    monkeypatch.setattr(cli, "_cache_ok", [])
    monkeypatch.setattr(cli, "_cache_age", [])
    monkeypatch.setattr(cli, "_cache_swept", [])
    cli.apply_cache_args(parser, args)
    assert not cli.cache_enabled()


def test_a_bad_cache_age_option_is_reported(monkeypatch, capsys):
    parser = cli.build_parser()
    args = parser.parse_args(["--cache-max-age", "8 hours", "a.md"])
    with pytest.raises(SystemExit) as exc:
        cli.apply_cache_args(parser, args)
    assert exc.value.code == 2
    assert "--cache-max-age" in capsys.readouterr().err


def test_the_help_names_the_settings(capsys):
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--help"])
    out = capsys.readouterr().out
    for needle in ("--cache", "--no-cache", "--cache-dir", "--cache-max-age",
                   "MD2PDF_CACHE", "MD2PDF_CACHE_DIR", "MD2PDF_CACHE_MAX_AGE"):
        assert needle in out, needle
