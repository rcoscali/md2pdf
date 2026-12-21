# Contributing to md2pdf

Thank you for looking. Issues, documents that reproduce a bug and pull
requests are all welcome.

Found a *vulnerability* rather than a bug? Do not open an issue: see
[SECURITY.md](SECURITY.md).

## The one constraint that shapes everything

md2pdf is **a single Python file with no runtime dependency beyond the
standard library**. `pyproject.toml` says `dependencies = []`, and that is
not an accident: the tool is published as one file that runs wherever Python
3.10 does, and anyone can read the whole thing.

So, before reaching for a library: a change that adds a runtime dependency
will not be merged in that form. Pillow is an optional extra (`images`),
pytest and pypdf are test-only, and WeasyPrint is pinned and installed into
a venv of its own at first use — none of them is imported at start-up.
External programs (pandoc, graphviz, PlantUML, mermaid-cli) are called as
subprocesses and are always optional: when one is missing, the tool must
degrade, not crash.

`src/md2pdf/cli.py` is consequently a long file, and that is fine. Put a
change where its neighbours are.

## Getting set up

```sh
uv sync
uv run --extra test pytest        # 689 tests, a few seconds
```

The full suite needs a few programs. On Debian or Ubuntu, what CI installs:

```sh
sudo apt-get install -y pandoc graphviz libpango-1.0-0 libpangoft2-1.0-0 \
    shellcheck texlive-latex-base texlive-base dvisvgm
```

Tests marked `integration` install the pinned WeasyPrint and need the
network, once. Skip them while iterating:

```sh
uv run --extra test pytest -m "not integration"
```

Shell scripts are checked too, exactly as CI does it:

```sh
shellcheck install.sh packaging/*.sh packaging/repo/*.sh
```

## Tests come with the change

Every fix carries the test that fails without it. This is the project's
habit, not a formality: a bug that was worth fixing is worth keeping fixed,
and the suite is how an option added two releases ago still behaves.

Two things to know about the fixtures in `tests/conftest.py`, which apply to
every test automatically: they point the syntax directory and the render
cache away from whoever runs the suite, and they hide the caller's `GIT_*`
environment and git configuration. A test must never read or write the
machine it runs on. Follow that when you add one: a test that passes only on
your machine, or that leaves something behind, is a test that will fail on
someone else's.

Tests live in `tests/`, one file per area (`test_tables.py`,
`test_mermaid.py`, `test_history.py`, …). Add to the file that already
covers the area.

## Pull requests

Branch off `main`, named after the work (`feat/bookmarks-and-history`,
`fix/nested-diagrams`), and open a pull request.

CI must be green. It runs the suite on Python 3.10, 3.11, 3.12 and 3.13 and
on Windows, builds and installs the deb and rpm packages in Debian and
Fedora containers, and builds the Windows zip and MSI and then installs,
runs and uninstalls them. A change touching only `README.md`, `CHANGELOG.md`
or `RELEASE.md` skips the tests, by design.

Two things a pull request should **not** do:

- **bump `__version__`** in `src/md2pdf/cli.py`, or add a `## [X.Y.Z]`
  section to `CHANGELOG.md`. Releases are cut separately; see
  [RELEASE.md](RELEASE.md).
- **regenerate packaging pins** (`packaging/windows/components.json`) as a
  side effect. A pin changes on purpose, with its hash, in a commit that says
  why.

## Commit messages

Conventional Commits with a scope, a lowercase subject, and a body that
explains *why*:

```
fix(history): the wording of an amendment is read wherever it stands
feat(cli): --history, the amendments of a document read from git
test(man): do not depend on how pandoc escapes roff, and skip without bash
```

The types in use are `feat`, `fix`, `docs`, `test`, `build` and `chore`.

Write the body for someone reading it in a year. The subject says what
changed; the body says what was wrong, or what the alternative was and why it
lost. There is a concrete reason to care here: **the last chapter of the
manual is the project's history, read from git**, so these messages are
published. A message that only says "fix bug" becomes a line of the manual
that says nothing.

## Documentation

- `README.md` is the reference for the options, and it ships as the
  distribution's description. It is CC BY-SA 4.0, not MIT; the code is MIT.
- `docs/manual/` builds the PDF manual
  (`uv sync && .venv/bin/python docs/manual/build-manual.py`).
  `tests/test_manual.py::test_the_outline_of_the_manual_is_checked` reads that
  outline, so a new chapter is noticed.
- `docs/man/` holds `md2pdf(1)` and `md2pdf(7)`, built with pandoc.
- A new option belongs in the README option table, in `--help`, and in the
  manual chapter that covers its area.

## Code

Match the code around you rather than a style guide: CI runs no Python
formatter and no Python linter, only `shellcheck` on the shell scripts. One
thing the codebase does consistently and is
worth keeping: **comments say why, not what**. The reason a call is ordered
the way it is, the failure that made a check necessary, the thing that looks
redundant and is not — that is what the comments in this project carry, and
it is why they are still true.
