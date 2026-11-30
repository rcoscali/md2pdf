#!/usr/bin/env bash
# Install the single-file md2pdf from a GitHub release.
#   install.sh [--version vX.Y.Z] [--prefix DIR]
# MD2PDF_RELEASE_BASE overrides the download base URL.
set -euo pipefail

REPO="rcoscali/md2pdf"
version="latest"
prefix="${PREFIX:-$HOME/.local}"

die() { echo "install.sh: $*" >&2; exit 1; }
warn() { echo "install.sh: warning: $*" >&2; }
usage() {
  cat <<'USAGE'
Install the single-file md2pdf from a GitHub release.
  install.sh [--version vX.Y.Z] [--prefix DIR]
MD2PDF_RELEASE_BASE overrides the download base URL.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --version) [ $# -ge 2 ] || die "--version needs a value"; version="$2"; shift 2 ;;
    --prefix)  [ $# -ge 2 ] || die "--prefix needs a value";  prefix="$2";  shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

if [ -n "${MD2PDF_RELEASE_BASE:-}" ]; then
  base="$MD2PDF_RELEASE_BASE"
elif [ "$version" = "latest" ]; then
  base="https://github.com/$REPO/releases/latest/download"
else
  base="https://github.com/$REPO/releases/download/$version"
fi

command -v curl >/dev/null || die "curl is required"
if command -v sha256sum >/dev/null; then
  sha256() { sha256sum "$@"; }
elif command -v shasum >/dev/null; then
  sha256() { shasum -a 256 "$@"; }
else
  die "sha256sum or shasum is required"
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$base/md2pdf" -o "$tmp/md2pdf" || die "download failed: $base/md2pdf"
curl -fsSL "$base/SHA256SUMS" -o "$tmp/SHA256SUMS" || die "download failed: $base/SHA256SUMS"
grep -E '  md2pdf$' "$tmp/SHA256SUMS" > "$tmp/md2pdf.sum" || die "no md2pdf entry in SHA256SUMS"
(cd "$tmp" && sha256 -c --quiet md2pdf.sum) || die "checksum mismatch, nothing installed"

install -d "$prefix/bin"
install -m 0755 "$tmp/md2pdf" "$prefix/bin/md2pdf"
echo "md2pdf installed in $prefix/bin/md2pdf"

python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null \
  || warn "python3 >= 3.10 is required"
command -v pandoc >/dev/null || warn "pandoc not found (required): e.g. sudo apt install pandoc"
command -v dot >/dev/null || warn "graphviz 'dot' not found (optional: DOT diagrams and trees stay as code)"
case ":$PATH:" in *":$prefix/bin:"*) ;; *) warn "$prefix/bin is not in PATH" ;; esac
