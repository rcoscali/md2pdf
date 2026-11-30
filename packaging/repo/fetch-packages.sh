#!/usr/bin/env bash
# Download the deb and rpm packages of every published md2pdf release and
# check them against that release's SHA256SUMS.
#   fetch-packages.sh OUT_DIR
# Needs gh (GH_TOKEN in CI). MD2PDF_GH_REPO overrides rcoscali/md2pdf.
set -euo pipefail

die() { echo "fetch-packages.sh: $*" >&2; exit 1; }

[ $# -eq 1 ] || { echo "usage: fetch-packages.sh OUT_DIR" >&2; exit 2; }
repo="${MD2PDF_GH_REPO:-rcoscali/md2pdf}"
out="$1"
mkdir -p "$out"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

count=0
for tag in $(gh release list -R "$repo" --limit 1000 --exclude-drafts \
               --json tagName --jq '.[].tagName'); do
  dir="$work/$tag"
  gh release download "$tag" -R "$repo" -D "$dir" \
    -p '*.deb' -p '*.rpm' -p SHA256SUMS
  for pkg in "$dir"/*.deb "$dir"/*.rpm; do
    [ -e "$pkg" ] || continue
    name="$(basename "$pkg")"
    sum="$(awk -v f="$name" '$2 == f {print $1}' "$dir/SHA256SUMS")"
    [ -n "$sum" ] || die "$tag: $name is not in SHA256SUMS"
    echo "$sum  $pkg" | sha256sum -c --quiet - || die "$tag: bad checksum for $name"
    mv "$pkg" "$out/"
    count=$((count + 1))
  done
done
[ "$count" -gt 0 ] || die "no package found in the releases of $repo"
echo "fetched $count packages into $out"
