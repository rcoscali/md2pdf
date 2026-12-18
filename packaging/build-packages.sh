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
for packager in deb rpm; do
  nfpm package --config packaging/nfpm.yaml --packager "$packager" --target "$outdir"
done
