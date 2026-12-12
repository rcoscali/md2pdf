#!/usr/bin/env bash
# Install the single-file md2pdf from a GitHub release.
#   install.sh [--version vX.Y.Z] [--prefix DIR]
#              [--no-cache | --cache-dir DIR | --cache-age AGE | --cache DIR]
# MD2PDF_RELEASE_BASE overrides the download base URL.
set -euo pipefail

REPO="rcoscali/md2pdf"
version="latest"
prefix="${PREFIX:-$HOME/.local}"
cache=default
cache_dir=""
cache_age=""

die() { echo "install.sh: $*" >&2; exit 1; }
warn() { echo "install.sh: warning: $*" >&2; }
usage() {
  cat <<'USAGE'
Install the single-file md2pdf from a GitHub release.
  install.sh [--version vX.Y.Z] [--prefix DIR]
             [--no-cache | --cache-dir DIR | --cache-age AGE | --cache DIR]

The cache options print the MD2PDF_CACHE* settings to add to your shell
profile; md2pdf needs no file of its own. Without them the cache is on, in
${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache, and an entry unused for 8h is
deleted. --cache AGE is shorthand for --cache-age AGE.
MD2PDF_RELEASE_BASE overrides the download base URL.
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    --version) [ $# -ge 2 ] || die "--version needs a value"; version="$2"; shift 2 ;;
    --prefix)  [ $# -ge 2 ] || die "--prefix needs a value";  prefix="$2";  shift 2 ;;
    --no-cache) cache=off; shift ;;
    --cache-dir) [ $# -ge 2 ] || die "--cache-dir needs a value"; cache_dir="$2"; shift 2 ;;
    --cache-age|--cache) [ $# -ge 2 ] || die "$1 needs a value"; cache_age="$2"; shift 2 ;;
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

# The cache: md2pdf reads it from the environment, so there is nothing to
# write here -- the settings are printed for the profile of the caller.
if [ "$cache" = off ] || [ -n "$cache_dir" ] || [ -n "$cache_age" ]; then
  echo
  echo "The render cache is configured by environment variables. Add these to"
  echo "your shell profile (e.g. ~/.profile) to keep this choice:"
  echo
  if [ "$cache" = off ]; then
    echo "  export MD2PDF_CACHE=0"
  fi
  [ -n "$cache_dir" ] && echo "  export MD2PDF_CACHE_DIR='$cache_dir'"
  [ -n "$cache_age" ] && echo "  export MD2PDF_CACHE_MAX_AGE='$cache_age'"
  echo
  echo "Until then, md2pdf keeps its defaults: the cache is on, in"
  echo "\${XDG_DATA_HOME:-~/.local/share}/md2pdf/cache, and an entry unused"
  echo "for 8h is deleted. --no-cache / --cache-dir / --cache-age also work"
  echo "on any single run."
fi
