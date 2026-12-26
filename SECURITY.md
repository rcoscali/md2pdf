# Security policy

## Reporting a vulnerability

Report it privately, through GitHub:

**<https://github.com/rcoscali/md2pdf/security/advisories/new>**

That form is private between you and the maintainer. Please do not open a
public issue, a pull request or a discussion for a vulnerability: an issue is
world-readable from the moment it is filed, and a pull request shows the fix
and the flaw together before anyone can install the fix.

Useful in a report, as far as you have it: the version (`md2pdf --version`),
the platform, the smallest document or command line that shows the problem,
what you expected and what happened instead, and what an attacker gains.
A document that reproduces it is worth more than a description of one.

md2pdf is maintained by one person, in his own time. The honest
expectations are:

| | |
|---|---|
| Acknowledgement | within 7 days |
| First assessment, in or out of scope | within 14 days |
| Fix, for something in scope | in the next release, which is usually days away |
| Reward | none; this project pays nothing |

If you have had no answer at all after 14 days, say so in the same thread
before going public.

## Supported versions

Only the latest release is supported: **1.12.0** at the time of writing, and
whatever `md2pdf --version` reports for the newest tag otherwise. Releases are
frequent and the whole tool is a single Python file, so a fix ships as a new
release rather than as a patch to an older one. There is no long-term support
branch, and no backport to an earlier `X.Y`.

Before reporting, please check that the problem is still there on the latest
release.

## What is in scope

The interesting surface is **a document md2pdf is asked to render**. A
Markdown file is data, and the tool treats it as data, but turning it into a
PDF means handing parts of it to pandoc, to WeasyPrint, to graphviz, to a
PlantUML jar and to the Chromium that renders Mermaid. Anything in a document
that escapes that intent is a vulnerability here. For example:

- a document that runs a command, writes outside the output path, or reads a
  file the user did not point it at;
- a diagram fence (` ```dot `, ` ```mermaid `, ` ```plantuml `), an image, a
  stylesheet or a math formula that reaches the network or the filesystem
  when nothing asked it to;
- a crafted file name, heading or link that is taken as an option or as shell
  syntax;
- a document that hangs the tool or exhausts the machine where a plain failure
  was in order.

Also in scope:

- **the install path**: `install.sh`, the MSI and the zip, and the apt and dnf
  repositories, including anything that would let an attacker serve a package
  the signature should have rejected;
- **the release pipeline**: the workflows under `.github/workflows/`, the
  pinned downloads in `packaging/windows/components.json`, and anything that
  would let a third party put their own code in a release;
- **the signing material**: a way to obtain or misuse the repository key, the
  code-signing certificate or any CI secret.

## What is out of scope

- **What the user explicitly points the tool at.** `--css`, `--plantuml-jar`,
  `--pdf-engine` and `--plantuml-server` name a file or a host to trust;
  pointing them at something hostile is the user's own doing, not a flaw.
- **Vulnerabilities in pandoc, WeasyPrint, graphviz, PlantUML or mermaid-cli
  themselves.** Report those upstream. What *is* in scope is md2pdf pinning a
  version known to be vulnerable, or calling one of them in a way that defeats
  a protection it offers.
- **A missing hardening measure with no path to impact**, a scanner's output
  with no reachable call, or a report that amounts to "this dependency has a
  CVE" without saying how md2pdf reaches it.
- Anything requiring the attacker to already run code as the user, or to
  already be able to write to the installation.

## Verifying what you install

Every release carries `SHA256SUMS`, covering each asset. `install.sh` checks
the single-file binary against it before installing anything.

The apt and dnf repositories at <https://packages.cohenscali.net> are signed
with the repository key in
[`packaging/repo/md2pdf.asc`](packaging/repo/md2pdf.asc):

```
4A6E 4096 F9BE 0B04 0883  D408 F8BE DAAC 9AB6 67D2
```

Release tags are signed with the maintainer's own key: `git tag -v vX.Y.Z`.

Each release also carries `md2pdf-X.Y.Z-sbom.cdx.json`, a CycloneDX 1.6
inventory of everything the Windows package contains, with the version, the
SHA-256 and the licence of each component, and the project identified as
`pkg:github/rcoscali/md2pdf@vX.Y.Z`. It is derived from the build's own pins,
so it says what was actually shipped. If an advisory names one of those
components, the SBOM is where you check whether this release carries the
affected version.

A package or a repository that fails one of these checks is itself worth
reporting through the form above.

## Disclosure

Fixes are coordinated through a GitHub security advisory on this repository:
the advisory is published with the release that carries the fix, and it
credits the reporter unless the reporter asks otherwise. If a report is still
unfixed after 90 days, you are free to publish it; tell the thread when you
intend to, and it will not be held against you.
