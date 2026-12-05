import hashlib
import os
import subprocess

import pytest

from md2pdf import cli
from md2pdf.cli import PlantumlError

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" width="200px" height="100px" '
       'viewBox="0 0 200 100"><text x="1" y="12">Alice</text></svg>')
PIPE_ERROR = ("ERROR\n1\nSyntax Error? (Assumed diagram type: sequence)\n"
              "Error line 3 in standard input\n")


def done(rc=0, out=b"", err=b""):
    return subprocess.CompletedProcess([], rc, out, err)


class FakeRun:
    """Stands in for subprocess.run; records every call."""

    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        return self.handler(cmd, kw)


@pytest.fixture(autouse=True)
def reset_cache():
    cli._plantuml_resolved.clear()
    yield
    cli._plantuml_resolved.clear()


@pytest.fixture
def data_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def jar_bytes(monkeypatch):
    """A stand-in jar whose SHA-256 is the pinned one for the test."""
    content = b"not a real jar"
    monkeypatch.setattr(cli, "PLANTUML_JAR_SHA256", hashlib.sha256(content).hexdigest())
    return content


@pytest.fixture
def rendering(monkeypatch):
    """java and a jar are found; every diagram renders to SVG."""
    monkeypatch.setattr(cli, "get_plantuml", lambda jar=None: ("java", jar or "pinned.jar"))
    run = FakeRun(lambda cmd, kw: done(out=SVG.encode()))
    monkeypatch.setattr(cli.subprocess, "run", run)
    return run


def _read(path):
    with open(path, "rb") as f:
        return f.read()


def downloading(content):
    """A _download stand-in that writes *content*."""
    def download(url, dest, timeout):
        with open(dest, "wb") as f:
            f.write(content)
    return download


# --- the pinned jar ---------------------------------------------------------

def test_jar_path_is_under_data_home(data_home):
    assert cli.plantuml_jar_path() == str(
        data_home / "md2pdf" / f"plantuml-mit-{cli.PLANTUML_VERSION}.jar")


def test_jar_url_names_the_pinned_mit_build():
    assert cli.PLANTUML_JAR_URL.startswith("https://github.com/plantuml/plantuml/")
    assert f"/v{cli.PLANTUML_VERSION}/plantuml-mit-{cli.PLANTUML_VERSION}.jar" \
        in cli.PLANTUML_JAR_URL
    assert len(cli.PLANTUML_JAR_SHA256) == 64


def test_pinned_jar_in_place_is_not_downloaded(monkeypatch, data_home, jar_bytes):
    jar = data_home / "md2pdf" / cli.PLANTUML_JAR_NAME
    jar.parent.mkdir(parents=True)
    jar.write_bytes(jar_bytes)
    monkeypatch.setattr(cli, "_download", lambda *a: pytest.fail("downloaded"))
    assert cli.pinned_plantuml() == str(jar)


def test_pinned_jar_is_downloaded_once(monkeypatch, data_home, jar_bytes, capsys):
    calls = []

    def download(url, dest, timeout):
        calls.append((url, timeout))
        with open(dest, "wb") as f:
            f.write(jar_bytes)

    monkeypatch.setattr(cli, "_download", download)
    jar = cli.pinned_plantuml()
    assert _read(jar) == jar_bytes
    assert calls == [(cli.PLANTUML_JAR_URL, cli.PLANTUML_DOWNLOAD_TIMEOUT)]
    assert f"downloading PlantUML {cli.PLANTUML_VERSION}" in capsys.readouterr().err
    assert not os.path.exists(jar + ".part")
    assert cli.pinned_plantuml() == jar
    assert len(calls) == 1


def test_jar_with_another_digest_is_replaced(monkeypatch, data_home, jar_bytes):
    jar = data_home / "md2pdf" / cli.PLANTUML_JAR_NAME
    jar.parent.mkdir(parents=True)
    jar.write_bytes(b"tampered")
    monkeypatch.setattr(cli, "_download", downloading(jar_bytes))
    assert cli.pinned_plantuml() == str(jar)
    assert jar.read_bytes() == jar_bytes


def test_download_with_wrong_digest_is_refused_and_removed(monkeypatch, data_home, jar_bytes):
    monkeypatch.setattr(cli, "_download", downloading(b"something else"))
    with pytest.raises(PlantumlError, match="has SHA-256 .* expected .* not kept"):
        cli.pinned_plantuml()
    assert [p.name for p in (data_home / "md2pdf").iterdir()
            if not p.name.endswith(".lock")] == []


def test_download_failure_names_the_way_out(monkeypatch, data_home, jar_bytes):
    def download(url, dest, timeout):
        raise OSError("Network is unreachable")
    monkeypatch.setattr(cli, "_download", download)
    with pytest.raises(PlantumlError, match="cannot download .*unreachable.*--plantuml-jar"):
        cli.pinned_plantuml()


def test_get_plantuml_without_java(monkeypatch, data_home):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    monkeypatch.setattr(cli, "pinned_plantuml", lambda: pytest.fail("no java, no download"))
    with pytest.raises(PlantumlError, match="java not found"):
        cli.get_plantuml()


def test_get_plantuml_uses_a_given_jar_unchecked(monkeypatch, tmp_path):
    own = tmp_path / "own.jar"
    own.write_bytes(b"x")
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(cli, "pinned_plantuml", lambda: pytest.fail("pinned jar asked for"))
    assert cli.get_plantuml(str(own)) == ("/usr/bin/java", str(own))


def test_get_plantuml_given_jar_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/java")
    with pytest.raises(PlantumlError, match="--plantuml-jar: no such file"):
        cli.get_plantuml(str(tmp_path / "absent.jar"))


def test_get_plantuml_resolves_once(monkeypatch):
    calls = []
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(cli, "pinned_plantuml", lambda: calls.append(1) or "/x/p.jar")
    assert cli.get_plantuml() == cli.get_plantuml() == ("/usr/bin/java", "/x/p.jar")
    assert calls == [1]


# --- block source and options ----------------------------------------------

def test_body_alone_is_wrapped():
    assert cli.plantuml_document("Alice -> Bob") == ("@startuml\nAlice -> Bob\n@enduml\n", 1)


@pytest.mark.parametrize("source", ["@startuml\nA -> B\n@enduml",
                                    "\n  @startmindmap\n* root\n@endmindmap"])
def test_complete_description_is_kept(source):
    assert cli.plantuml_document(source) == (source + "\n", 0)


def test_block_options():
    assert cli.parse_plantuml_block_options("theme=cerulean page=landscape scale=none") \
        == {"theme": "cerulean", "page": "landscape", "scale": "none"}
    assert cli.parse_plantuml_block_options(None) == {}


@pytest.mark.parametrize("info,why", [
    ("cerulean", "expected KEY=VALUE"),
    ("engine=neato", "unknown option"),
    ("theme=../x", "not a theme name"),
    ("tree=text", "not a diagram option"),
])
def test_bad_block_option_is_ignored_with_a_warning(info, why, capsys):
    assert cli.parse_plantuml_block_options(info) == {}
    assert why in capsys.readouterr().err


def test_reason_from_pipe_error_counts_lines_of_the_block():
    assert cli._plantuml_reason(PIPE_ERROR, added_lines=1) \
        == "line 2: Syntax Error? (Assumed diagram type: sequence)"
    assert cli._plantuml_reason(PIPE_ERROR) \
        == "line 3: Syntax Error? (Assumed diagram type: sequence)"


def test_reason_from_a_jvm_failure():
    assert cli._plantuml_reason("Error: Unable to access jarfile /x.jar\n") \
        == "Error: Unable to access jarfile /x.jar"
    assert cli._plantuml_reason("") == "no error message"


# --- rendering one diagram ---------------------------------------------------

def test_render_command_is_sandboxed_and_reads_stdin(monkeypatch):
    run = FakeRun(lambda cmd, kw: done(out=SVG.encode()))
    monkeypatch.setattr(cli.subprocess, "run", run)
    assert cli.render_plantuml_svg("java", "p.jar", "Alice -> Bob", "cerulean") == SVG
    cmd, kw = run.calls[0]
    assert cmd[0] == "java"
    assert "-DPLANTUML_SECURITY_PROFILE=SANDBOX" in cmd
    assert "-Djava.awt.headless=true" in cmd
    assert cmd[cmd.index("-jar") + 1] == "p.jar"
    assert cmd[cmd.index("-jar") + 2:] == ["-pipe", "-tsvg", "-charset", "UTF-8",
                                           "-nometadata", "-theme", "cerulean"]
    assert kw["input"] == b"@startuml\nAlice -> Bob\n@enduml\n"
    assert kw["timeout"] == cli.PLANTUML_RENDER_TIMEOUT


def test_render_without_theme_passes_none(monkeypatch):
    run = FakeRun(lambda cmd, kw: done(out=SVG.encode()))
    monkeypatch.setattr(cli.subprocess, "run", run)
    cli.render_plantuml_svg("java", "p.jar", "A -> B")
    assert "-theme" not in run.calls[0][0]


def test_render_error_picture_is_not_taken_for_a_diagram(monkeypatch):
    # PlantUML still writes an SVG (a drawing of the error) and exits 200.
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(
        lambda cmd, kw: done(rc=200, out=SVG.encode(), err=PIPE_ERROR.encode())))
    with pytest.raises(PlantumlError, match="line 2: Syntax Error"):
        cli.render_plantuml_svg("java", "p.jar", "Alice -> Bob\nfoo bar")


def test_render_timeout(monkeypatch):
    def handler(cmd, kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    with pytest.raises(PlantumlError, match="timed out"):
        cli.render_plantuml_svg("java", "p.jar", "A -> B")


def test_render_output_without_svg(monkeypatch):
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(
        lambda cmd, kw: done(err=b"Exception in thread main\n")))
    with pytest.raises(PlantumlError, match="Exception in thread main"):
        cli.render_plantuml_svg("java", "p.jar", "A -> B")


def test_gradients_become_their_mean_colour():
    svg = ('<svg><defs><linearGradient x1="0" id="g0"><stop stop-color="#000000" offset="0%"/>'
           '<stop stop-color="#FFFFFF" offset="100%"/></linearGradient></defs>'
           '<rect fill="url(#g0)" style="stroke:url(#g0);"/><rect fill="url(#other)"/></svg>')
    flat = cli.flatten_svg_gradients(svg)
    assert 'fill="#808080" style="stroke:#808080;"' in flat
    assert 'fill="url(#other)"' in flat
    assert cli.flatten_svg_gradients(SVG) == SVG


# --- size on the page --------------------------------------------------------

def test_svg_size():
    assert cli.svg_size_px(SVG) == (200.0, 100.0)
    assert cli.svg_size_px('<svg width="77.083px" height="196.875px">') == (77.083, 196.875)
    assert cli.svg_size_px("<svg>") is None


def test_small_diagram_keeps_its_size(capsys):
    block = cli.plantuml_img_html(SVG)
    assert block.startswith('<div class="dot-diagram plantuml-diagram"><img src="data:image/svg+xml;base64,')
    assert 'style="width:150.0pt"' in block   # 200 px at 96 dpi
    assert capsys.readouterr().err == ""


def test_wide_diagram_is_shrunk_to_the_page_with_a_note(capsys):
    wide = SVG.replace('width="200px"', 'width="2000px"')
    block = cli.plantuml_img_html(wide)
    width = cli.PAGE_CONTENT_PT[0]
    assert f'style="width:{width:.1f}pt"' in block
    err = capsys.readouterr().err
    assert "shown at 32%" in err and "about 3.4 pt" in err and "page=landscape" in err


def test_landscape_page_gives_more_width():
    wide = SVG.replace('width="200px"', 'width="2000px"')
    block = cli.plantuml_img_html(wide, page="landscape")
    assert block.startswith('<div class="md2pdf-landscape">')
    assert f'style="width:{cli.PAGE_CONTENT_PT[1]:.1f}pt"' in block


def test_tall_diagram_is_shrunk_to_the_page_height():
    tall = SVG.replace('height="100px"', 'height="4000px"')
    factor = cli.PAGE_CONTENT_PT[1] / 3000
    assert f'style="width:{150 * factor:.1f}pt"' in cli.plantuml_img_html(tall)


def test_scale_none_keeps_the_size_and_warns(capsys):
    wide = SVG.replace('width="200px"', 'width="2000px"')
    block = cli.plantuml_img_html(wide, scale="none")
    assert 'style="width:1500.0pt;max-width:none;max-height:none"' in block
    assert "larger than the page and is cut" in capsys.readouterr().err


# --- the pass over the document ----------------------------------------------

DOC = ("# T\n\n```plantuml\nAlice -> Bob\n```\n\ntext\n\n"
       "```puml theme=cerulean page=landscape\n@startuml\nclass A\n@enduml\n```\n")


def test_blocks_become_images(rendering):
    out = cli.preprocess_plantuml_blocks(DOC, cli_theme="sketchy")
    assert "```" not in out
    assert out.count('alt="PlantUML diagram"') == 2
    assert out.index("plantuml-diagram") < out.index("text") < out.index("md2pdf-landscape")
    themes = sorted(cmd[cmd.index("-theme") + 1] for cmd, _kw in rendering.calls)
    assert themes == ["cerulean", "sketchy"]   # the block's theme wins


def test_given_jar_is_used(rendering):
    cli.preprocess_plantuml_blocks(DOC, jar="/opt/own.jar")
    assert all(cmd[cmd.index("-jar") + 1] == "/opt/own.jar" for cmd, _kw in rendering.calls)


def test_off_or_no_block_runs_nothing(monkeypatch):
    monkeypatch.setattr(cli, "get_plantuml", lambda jar=None: pytest.fail("resolved"))
    assert cli.preprocess_plantuml_blocks(DOC, use_plantuml=False) == DOC
    other = "```python\nprint(1)\n```\n"
    assert cli.preprocess_plantuml_blocks(other) == other


def test_failed_diagram_stays_as_code_the_others_are_drawn(monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_plantuml", lambda jar=None: ("java", "p.jar"))

    def handler(cmd, kw):
        if b"class A" in kw["input"]:
            return done(rc=200, out=SVG.encode(), err=PIPE_ERROR.encode())
        return done(out=SVG.encode())
    monkeypatch.setattr(cli.subprocess, "run", FakeRun(handler))
    out = cli.preprocess_plantuml_blocks(DOC)
    assert out.count('alt="PlantUML diagram"') == 1
    assert "```plantuml\n@startuml\nclass A\n@enduml\n```" in out   # options dropped
    assert "PlantUML diagram 2 left as code: line 3: Syntax Error" in capsys.readouterr().err


def test_without_java_every_block_stays_as_code_with_one_warning(monkeypatch, capsys):
    def no_java(jar=None):
        raise PlantumlError("java not found (PlantUML needs a Java runtime)")
    monkeypatch.setattr(cli, "get_plantuml", no_java)
    out = cli.preprocess_plantuml_blocks(DOC)
    assert out.count("```plantuml\n") == 2 and "theme=" not in out
    assert capsys.readouterr().err.count("left as code: java not found") == 1


def test_verbose_names_the_jar_and_each_diagram(rendering, monkeypatch, capsys):
    monkeypatch.setattr(cli, "VERBOSE", True)
    cli.preprocess_plantuml_blocks(DOC)
    err = capsys.readouterr().err
    assert "PlantUML: 2 diagram(s) rendered by java -jar pinned.jar" in err
    assert "PlantUML diagram 2 rendered in" in err and "theme cerulean" in err
    assert "200x100 px shown at 100% on landscape pages" in err


# --- command line -------------------------------------------------------------

def test_command_line_options():
    args = cli.build_parser().parse_args(
        ["--no-plantuml", "--plantuml-theme", "cerulean", "--plantuml-jar", "p.jar", "a.md"])
    assert (args.no_plantuml, args.plantuml_theme, args.plantuml_jar) \
        == (True, "cerulean", "p.jar")
    defaults = cli.build_parser().parse_args(["a.md"])
    assert (defaults.no_plantuml, defaults.plantuml_theme, defaults.plantuml_jar) \
        == (False, None, None)


def test_theme_that_is_not_a_name_is_refused(capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--plantuml-theme", "a b", "a.md"])
    assert "not a theme name" in capsys.readouterr().err


# --- through a server ---------------------------------------------------------

def test_encoding_is_deflate_in_plantuml_base64():
    import base64
    import zlib
    source = "@startuml\nBob -> Alice : héllo\n@enduml\n"
    encoded = cli.plantuml_encode(source)
    assert encoded.startswith("SoWkIImgAStDuN")   # how every PlantUML URL of a @startuml begins
    assert len(encoded) % 4 == 0 and set(encoded) <= set(
        "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_")
    back = bytes.maketrans(
        b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_",
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")
    inflate = zlib.decompressobj(-15)
    assert inflate.decompress(base64.b64decode(encoded.encode().translate(back))) \
        .decode("utf-8") == source


def test_theme_goes_after_the_start_line():
    assert cli.plantuml_with_theme("@startuml\nA -> B\n@enduml\n", "cerulean") \
        == "@startuml\n!theme cerulean\nA -> B\n@enduml\n"
    assert cli.plantuml_with_theme("@startuml\n", None) == "@startuml\n"


def test_server_header_from_the_environment(monkeypatch):
    monkeypatch.delenv(cli.PLANTUML_SERVER_HEADER_ENV, raising=False)
    assert cli.plantuml_server_header() is None
    monkeypatch.setenv(cli.PLANTUML_SERVER_HEADER_ENV, "Authorization: Bearer a:b ")
    assert cli.plantuml_server_header() == ("Authorization", "Bearer a:b")


@pytest.mark.parametrize("raw", ["token", "Bad Name: x", "X-Token:", "X: a\nY: b"])
def test_bad_server_header_is_refused_without_showing_it(monkeypatch, raw):
    monkeypatch.setenv(cli.PLANTUML_SERVER_HEADER_ENV, raw)
    with pytest.raises(PlantumlError) as info:
        cli.plantuml_server_header()
    assert "must be 'Name: value'" in str(info.value) and raw not in str(info.value)


class FakeServer:
    def __init__(self, answers):
        self.answers = answers      # format -> (status, headers, body)
        self.calls = []

    def __call__(self, url, header):
        self.calls.append((url, header))
        fmt = url.rsplit("/", 2)[1]
        return self.answers[fmt]


def test_server_request_and_svg(monkeypatch):
    server = FakeServer({"svg": (200, {}, SVG.encode())})
    monkeypatch.setattr(cli, "_plantuml_server_get", server)
    out = cli.render_plantuml_server("http://h/plantuml/", "A -> B", "cerulean", ("X-T", "s"))
    assert out == SVG
    encoded = cli.plantuml_encode("@startuml\n!theme cerulean\nA -> B\n@enduml\n")
    assert server.calls == [(f"http://h/plantuml/svg/{encoded}", ("X-T", "s"))]


def test_server_without_svg_gives_png(monkeypatch):
    png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + (300).to_bytes(4, "big") + (200).to_bytes(4, "big")
    server = FakeServer({"svg": (404, {}, b"not found"), "png": (200, {}, png)})
    monkeypatch.setattr(cli, "_plantuml_server_get", server)
    assert cli.render_plantuml_server("http://h", "A -> B") == png
    assert [url.rsplit("/", 2)[1] for url, _h in server.calls] == ["svg", "png"]
    assert 'src="data:image/png;base64,' in cli.plantuml_png_html(png)


def test_server_syntax_error_gives_the_line_of_the_block(monkeypatch):
    headers = {"X-PlantUML-Diagram-Error": "Syntax Error?",
               "X-PlantUML-Diagram-Error-Line": "4"}
    monkeypatch.setattr(cli, "_plantuml_server_get",
                        FakeServer({"svg": (400, headers, SVG.encode())}))
    with pytest.raises(PlantumlError, match=r"^line 2: Syntax Error\?$"):
        # two lines added before the block's own: @startuml and !theme
        cli.render_plantuml_server("http://h", "A -> B\nfoo", "cerulean")


@pytest.mark.parametrize("status,headers,expected", [
    (302, {"Location": "http://elsewhere/x"}, "redirects to http://elsewhere/x, which is not followed"),
    (403, {}, "refused the request (HTTP 403)"),
    (414, {}, "too long for a URL"),
    (500, {}, "answered HTTP 500"),
])
def test_server_refusals(monkeypatch, status, headers, expected):
    monkeypatch.setattr(cli, "_plantuml_server_get",
                        FakeServer({"svg": (status, headers, b"")}))
    with pytest.raises(PlantumlError) as info:
        cli.render_plantuml_server("http://h", "A -> B")
    assert expected in str(info.value)


def test_server_that_is_not_plantuml(monkeypatch):
    page = (200, {}, b"<html>welcome</html>")
    monkeypatch.setattr(cli, "_plantuml_server_get", FakeServer({"svg": page, "png": page}))
    with pytest.raises(PlantumlError, match="did not answer with a diagram"):
        cli.render_plantuml_server("http://h", "A -> B")


def test_server_unreachable(monkeypatch):
    def get(url, header):
        raise OSError("Connection refused")
    monkeypatch.setattr(cli, "_plantuml_server_get", get)
    with pytest.raises(PlantumlError, match="cannot reach http://h: Connection refused"):
        cli.render_plantuml_server("http://h/", "A -> B")


def test_redirect_is_not_followed():
    handler = cli._NoRedirect()
    assert handler.redirect_request(None, None, 302, "Found", {}, "http://x/") is None


def test_with_a_server_neither_java_nor_jar_is_looked_for(monkeypatch, capsys):
    monkeypatch.delenv(cli.PLANTUML_SERVER_HEADER_ENV, raising=False)
    monkeypatch.setattr(cli, "get_plantuml", lambda jar=None: pytest.fail("jar resolved"))
    monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: pytest.fail("process started"))
    monkeypatch.setattr(cli, "_plantuml_server_get", FakeServer({"svg": (200, {}, SVG.encode())}))
    monkeypatch.setattr(cli, "VERBOSE", True)
    out = cli.preprocess_plantuml_blocks(DOC, server="http://h/plantuml")
    assert out.count('alt="PlantUML diagram"') == 2 and "```" not in out
    assert "the source of 2 diagram(s) is sent to http://h/plantuml" in capsys.readouterr().err


def test_same_failure_is_reported_once(monkeypatch, capsys):
    monkeypatch.delenv(cli.PLANTUML_SERVER_HEADER_ENV, raising=False)

    def get(url, header):
        raise OSError("Connection refused")
    monkeypatch.setattr(cli, "_plantuml_server_get", get)
    out = cli.preprocess_plantuml_blocks(DOC, server="http://h")
    assert out.count("```plantuml\n") == 2
    err = capsys.readouterr().err
    assert err.count("Warning") == 1
    assert "PlantUML diagrams 1, 2 left as code: cannot reach http://h" in err


def test_token_is_sent_and_never_printed(monkeypatch, capsys):
    monkeypatch.setenv(cli.PLANTUML_SERVER_HEADER_ENV, "Authorization: Bearer s3cret")
    server = FakeServer({"svg": (403, {}, b"")})
    monkeypatch.setattr(cli, "_plantuml_server_get", server)
    monkeypatch.setattr(cli, "VERBOSE", True)
    cli.preprocess_plantuml_blocks(DOC, server="http://h")
    assert all(h == ("Authorization", "Bearer s3cret") for _u, h in server.calls)
    err = capsys.readouterr().err
    assert "s3cret" not in err and cli.PLANTUML_SERVER_HEADER_ENV in err


@pytest.mark.parametrize("url", ["ftp://h/x", "plantuml.com", "http://h/x?a=1", "http://h/x#f"])
def test_server_option_refuses_what_is_not_a_server_address(url, capsys):
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["--plantuml-server", url, "a.md"])
    assert "not the http(s) address" in capsys.readouterr().err


def test_server_option():
    args = cli.build_parser().parse_args(["--plantuml-server", "https://h/plantuml/", "a.md"])
    assert args.plantuml_server == "https://h/plantuml"
    assert cli.build_parser().parse_args(["a.md"]).plantuml_server is None


def test_zero_radius_arcs_become_straight_lines():
    # The outline of a note: PlantUML draws its sides and its fold with arcs of
    # radius 0, which are straight lines, but weasyprint bends them.
    svg = ('<svg width="200px" height="100px"><path d="M10,10 A0,0 0 0 0 10,40 '
           'L60,40 L60,15 L50,10 L10,10 A0,0 0 0 0 10,10" fill="#FEFFDD"/></svg>')
    out = cli.svg_for_weasyprint(svg)
    assert "A0,0" not in out
    assert 'd="M10,10 L10,40 L60,40 L60,15 L50,10 L10,10 L10,10"' in out


def test_positive_radius_arcs_are_kept():
    svg = '<svg><path d="M0,0 A5,5 0 0 1 10,10 Z"/></svg>'
    assert cli.svg_for_weasyprint(svg) == svg


def test_rounded_box_keeps_its_corners():
    # A rounded rectangle, as PlantUML draws every box: radii are not 0.
    svg = ('<svg><path d="M7,7 C7,2 12,2 12,2" fill="#F1F1F1"/>'
           '<path d="M0,0 A2.5,2.5 0 0 1 5,0 Z"/></svg>')
    out = cli.svg_for_weasyprint(svg)
    assert 'A2.5,2.5 0 0 1 5,0' in out
