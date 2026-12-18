#!/usr/bin/env bash
# Build the md2pdf man pages: docs/man/md2pdf.N.md, compiled by pandoc into
# compressed roff, as the packages install them.
#   packaging/build-man.sh [OUTDIR]   (default: packaging/build/man)
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
outdir="${1:-$root/packaging/build/man}"

command -v pandoc >/dev/null || { echo "build-man.sh: pandoc is required" >&2; exit 1; }

version="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$root/src/md2pdf/cli.py")"
[ -n "$version" ] || { echo "build-man.sh: no __version__ in src/md2pdf/cli.py" >&2; exit 1; }
# The date of the latest released version in the changelog: the pages do not
# change when they are rebuilt, so the packages stay reproducible.
date="$(sed -n 's/^## \[[0-9][^]]*\] - \([0-9-]*\).*/\1/p' "$root/CHANGELOG.md" | head -n 1)"
[ -n "$date" ] || { echo "build-man.sh: no released version in CHANGELOG.md" >&2; exit 1; }

mkdir -p "$outdir"
for section in 1 7; do
  pandoc --standalone --to man \
    --metadata "date=$date" --metadata "footer=md2pdf $version" \
    "$root/docs/man/md2pdf.$section.md" |
    gzip -9n > "$outdir/md2pdf.$section.gz"
done
