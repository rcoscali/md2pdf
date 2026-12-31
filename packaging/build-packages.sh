#!/usr/bin/env bash
# Build the md2pdf deb and rpm packages with nfpm.
#   packaging/build-packages.sh [OUTDIR]   (default: dist)
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
outdir="${1:-dist}"

command -v nfpm >/dev/null || { echo "build-packages.sh: nfpm is required (https://nfpm.goreleaser.com)" >&2; exit 1; }

mkdir -p "$outdir"
outdir="$(cd "$outdir" && pwd)"
version="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$root/src/md2pdf/cli.py")"
[ -n "$version" ] || { echo "build-packages.sh: no __version__ in src/md2pdf/cli.py" >&2; exit 1; }
export MD2PDF_VERSION="$version"

cd "$root"
packaging/build-man.sh
# The documents the packages install are compressed, as Debian's policy asks
# for the larger ones; -n keeps the name and the date out of the archive, so
# a rebuild is the same bytes. The licences stay readable as they are.
mkdir -p packaging/build/doc
for doc in README.md CHANGELOG.md; do
  gzip -9n < "$doc" > "packaging/build/doc/$doc.gz"
done
# The colour emoji font. md2pdf carries its own because the distributions do
# not agree on the format: Debian ships Noto Color Emoji as CBDT bitmaps,
# which weasyprint writes into the PDF as images, while Fedora ships
# Noto-COLRv1.ttf, whose layers weasyprint does not compose -- so asking the
# machine for an emoji font gives a different document per distribution.
# Pinned in components.json, which is also what the Windows build and the
# SBOM read. 11 MB of binary stays out of git, so it is fetched here, and
# unverified bytes never reach a package.
mkdir -p packaging/build/fonts
font="packaging/build/fonts/NotoColorEmoji.ttf"
read -r font_url font_sha font_lic_url font_lic_sha <<EOF
$(python3 -c 'import json
c = json.load(open("packaging/windows/components.json"))["noto-emoji"]
print(c["url"], c["sha256"], c["license_url"], c["license_sha256"])')
EOF
fetch_pinned() {
  # $1 url, $2 sha256, $3 destination
  if [ -f "$3" ] && printf '%s  %s\n' "$2" "$3" | sha256sum -c - >/dev/null 2>&1; then
    return 0
  fi
  curl -sSL --fail -o "$3" "$1"
  printf '%s  %s\n' "$2" "$3" | sha256sum -c - >/dev/null \
    || { echo "build-packages.sh: $3 does not match its pin" >&2; exit 1; }
}
fetch_pinned "$font_url" "$font_sha" "$font"
fetch_pinned "$font_lic_url" "$font_lic_sha" packaging/build/fonts/LICENSE-noto-emoji

for packager in deb rpm; do
  nfpm package --config packaging/nfpm.yaml --packager "$packager" --target "$outdir"
done
