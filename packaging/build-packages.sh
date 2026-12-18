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
for packager in deb rpm; do
  nfpm package --config packaging/nfpm.yaml --packager "$packager" --target "$outdir"
done
