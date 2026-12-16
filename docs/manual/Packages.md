# The apt and dnf repositories

md2pdf is published as signed Debian and RPM repositories at
<https://packages.cohenscali.net/>, alongside the release assets. Both track
every release, so an upgrade is part of the system's own upgrade.

The signing key's fingerprint is:

```
4A6E 4096 F9BE 0B04 0883 D408 F8BE DAAC 9AB6 67D2
```

[[Installation]] gives the commands to enable them. This page says what they
contain and how to check a download without trusting the site.

## What the repositories hold

Both carry every release since 1.0.1, which means an old version can be
pinned if a newer one breaks a document. They are rebuilt after each release
from the assets of every published release, not only the newest, which is why
an old version does not disappear when a new one is published.

The apt repository also serves the
[screenshots](https://packages.cohenscali.net/images/screenshots.html) of the
rendered output, the `md2pdf.asc` key, and this manual as
[md2pdf-manual.pdf](https://packages.cohenscali.net/md2pdf-manual.pdf).

## The apt index is flat

The apt `Filename` entries are relative to the repository root:

```
Filename: ./md2pdf_1.10.2-1_all.deb
```

There is no `pool/main/…` tree. A URL built by hand from the package name must
therefore be `https://packages.cohenscali.net/apt/md2pdf_1.10.2-1_all.deb`; the
Debian-pool shape returns 404. This is not a defect — a flat repository is
what the `deb … ./` source line above selects.

## Verifying a download by hand

Every entry in `Packages` carries the size and the SHA-256 of the file it
describes, so a download can be checked without installing it:

```sh
curl -fsSLO https://packages.cohenscali.net/apt/md2pdf_1.10.2-1_all.deb
curl -fsS https://packages.cohenscali.net/apt/Packages | grep -A4 '^Version: 1.10.2-1'
sha256sum md2pdf_1.10.2-1_all.deb
```

The RPM metadata carries the same information as a `pkgid` checksum per
package. `dnf download md2pdf` and `rpm -K md2pdf-*.rpm` check it for you,
which is easier than reading `repodata/`.

## Verifying the metadata signature

apt and dnf verify the repository metadata themselves, so this is only useful
on a machine whose package manager is not the one being debugged — and it
needs the key in your own keyring first:

```sh
curl -fsSL https://packages.cohenscali.net/md2pdf.asc | gpg --import
curl -fsSLO https://packages.cohenscali.net/apt/InRelease
gpg --verify InRelease
```

The RPM metadata signature is served as `repodata/repomd.xml.asc` and is
checked because `md2pdf.repo` sets `repo_gpgcheck=1` alongside `gpgcheck=1`.

## Checking the key

The site and the key come from the same maintainer, so comparing them proves
nothing on its own. Confirm the fingerprint against
[keys.openpgp.org](https://keys.openpgp.org/vks/v1/by-fingerprint/4A6E4096F9BE0B040883D408F8BEDAAC9AB667D2),
which is a separate service, and against the value printed in the README.

## The release assets

Besides the repositories, each release page carries the same packages, plus
the wheel, the sdist, the single-file `md2pdf`, the Windows zip and MSI, and a
`SHA256SUMS` file listing every asset except the signing certificate:

```sh
sha256sum -c --ignore-missing SHA256SUMS
```
