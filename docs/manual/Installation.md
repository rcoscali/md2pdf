# Installation

md2pdf runs on Linux, macOS and Windows. Pick the section that matches the
machine you are installing on.

## What md2pdf needs

| Requirement | Needed for | Without it |
|:------------|:-----------|:-----------|
| Python ≥ 3.10 | md2pdf itself | it does not start |
| pandoc | everything | it does not convert |
| WeasyPrint's libraries | the PDF | it does not render |
| graphviz `dot` | `dot` blocks, trees, graph-shaped PlantUML | those blocks stay as code |
| Node.js ≥ 18.19 and npm | Mermaid, MathJax | those blocks stay as code |
| A Java runtime | PlantUML | PlantUML blocks stay as code |
| Pillow | the warning about oversized images | no such warning |

The optional ones fail soft: a missing program turns a block into a code
block and prints one warning, it never fails the conversion.

On Debian and Ubuntu the system libraries are:

```sh
sudo apt install libpango-1.0-0 libpangoft2-1.0-0
```

On Windows, the MSI holds everything in the table except what is marked
optional, so none of this applies.

## Debian and Ubuntu, from the apt repository

The signed repository at <https://packages.cohenscali.net/> tracks every
release. Its key fingerprint is:

```
4A6E 4096 F9BE 0B04 0883 D408 F8BE DAAC 9AB6 67D2
```

The same key is published on
[keys.openpgp.org](https://keys.openpgp.org/vks/v1/by-fingerprint/4A6E4096F9BE0B040883D408F8BEDAAC9AB667D2),
which is where to confirm it from a second source: the site and the key both
come from the maintainer, so comparing them proves nothing on its own.

1. Fetch the key and read its fingerprint back:

   ```sh
   sudo install -d -m 0755 /etc/apt/keyrings
   sudo curl -fsSL https://packages.cohenscali.net/md2pdf.asc \
     -o /etc/apt/keyrings/md2pdf.asc
   gpg --show-keys /etc/apt/keyrings/md2pdf.asc
   ```

2. Add the repository and install:

   ```sh
   echo "deb [signed-by=/etc/apt/keyrings/md2pdf.asc] https://packages.cohenscali.net/apt ./" \
     | sudo tee /etc/apt/sources.list.d/md2pdf.list
   sudo apt update
   sudo apt install md2pdf
   ```

3. Upgrade with the rest of the system, or md2pdf alone:

   ```sh
   sudo apt update && sudo apt install --only-upgrade md2pdf
   ```

4. Uninstall, and remove the entry and the key:

   ```sh
   sudo apt remove md2pdf
   sudo rm /etc/apt/sources.list.d/md2pdf.list /etc/apt/keyrings/md2pdf.asc
   ```

## Fedora, RHEL, Rocky and Alma

EL9 is not supported: its `python3` is 3.9. On RHEL-compatible systems, enable
EPEL first, because pandoc comes from there.

1. Add the repository:

   ```sh
   sudo curl -fsSL https://packages.cohenscali.net/rpm/md2pdf.repo \
     -o /etc/yum.repos.d/md2pdf.repo
   ```

2. Install. dnf shows the repository key on first use; accept it only if the
   fingerprint is the one above.

   ```sh
   sudo dnf install md2pdf
   ```

3. Upgrade with the system, or md2pdf alone:

   ```sh
   sudo dnf upgrade md2pdf
   ```

4. Uninstall, and remove the entry and the key:

   ```sh
   sudo dnf remove md2pdf
   sudo rm /etc/yum.repos.d/md2pdf.repo
   sudo rpm -e $(rpm -q gpg-pubkey --qf '%{nvr} %{summary}\n' \
     | awk '/md2pdf repository/ {print $1}')
   ```

[[Packages]] describes both repositories in more detail, including what their
indexes contain and how to check a download by hand.

## Other methods

With [uv](https://docs.astral.sh/uv/) or [pipx](https://pipx.pypa.io/):

```sh
uv tool install git+https://github.com/rcoscali/md2pdf@v1.10.0
pipx install git+https://github.com/rcoscali/md2pdf@v1.10.0
```

As a package file, from the
[release page](https://github.com/rcoscali/md2pdf/releases):

```sh
curl -fsSLO https://github.com/rcoscali/md2pdf/releases/download/v1.10.0/md2pdf_1.10.0-1_all.deb
sudo apt install ./md2pdf_1.10.0-1_all.deb

sudo dnf install https://github.com/rcoscali/md2pdf/releases/download/v1.10.0/md2pdf-1.10.0-1.noarch.rpm
```

As a single file in `~/.local/bin`:

```sh
curl -fsSL https://raw.githubusercontent.com/rcoscali/md2pdf/main/install.sh | bash
```

`install.sh` accepts `--version vX.Y.Z` and `--prefix DIR`, plus the three
cache options. It writes no configuration file, because md2pdf's settings are
environment variables; given a cache option it prints the `export` lines to
add to a shell profile and installs nothing else.

By hand, download `md2pdf` and `SHA256SUMS` from the release page, then:

```sh
sha256sum -c --ignore-missing SHA256SUMS        # Linux
shasum -a 256 -c --ignore-missing SHA256SUMS    # macOS
install -m 0755 md2pdf ~/.local/bin/md2pdf
```

## Windows

Windows x64 gets a self-contained package: the MSI, or a portable zip, both
carrying pandoc, WeasyPrint and a Python runtime. Neither needs Python,
pandoc or the system libraries installed first.

```powershell
winget install rcoscali.md2pdf
```

The MSI is signed with the maintainer's own certificate. It proves the
integrity of the file and who signed it only on a machine that has imported
that certificate; elsewhere Windows reports an unknown publisher. The release
page carries the `.cer` file and the README says how to check its SHA-256 and
trust it.

The portable zip is the same tree without the installer: unpack it anywhere
and run `md2pdf.exe` from the folder. It leaves no registry entry and no
uninstaller.

## Checking the installation

```sh
md2pdf --version
```

That prints the version and exits without touching pandoc or WeasyPrint. The
first real conversion is the one that builds the WeasyPrint venv, which needs
network access once; see [[Cache-and-engine]].
