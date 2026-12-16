#!/usr/bin/env bash
# Build the signed apt and yum repositories published on GitHub Pages.
#   build-repo.sh PKG_DIR OUT_DIR [MANUAL_PDF]
# Environment:
#   MD2PDF_REPO_KEY  signing key (fingerprint); its secret part must be in the
#                    keyring ($GNUPGHOME or ~/.gnupg), without passphrase
#   MD2PDF_REPO_URL  public base URL (default https://rcoscali.github.io/md2pdf)
set -euo pipefail

die() { echo "build-repo.sh: $*" >&2; exit 1; }

[ $# -eq 2 ] || [ $# -eq 3 ] || { echo "usage: build-repo.sh PKG_DIR OUT_DIR [MANUAL_PDF]" >&2; exit 2; }
# The manual is optional: a repository built without it lists no manual, which
# is better than a link to a file that is not there.
manual="${3:-}"
[ -z "$manual" ] || [ -f "$manual" ] || die "$manual is not a file"
here="$(cd "$(dirname "$0")" && pwd)"
[ -d "$1" ] || die "$1 is not a directory"
pkg_dir="$(cd "$1" && pwd)"
out="$2"
[ -n "${MD2PDF_REPO_KEY:-}" ] || die "MD2PDF_REPO_KEY is not set"
base="${MD2PDF_REPO_URL:-https://rcoscali.github.io/md2pdf}"
base="${base%/}"

for tool in apt-ftparchive createrepo_c rpmsign gpg; do
  command -v "$tool" >/dev/null || die "$tool not found"
done
fpr="$(gpg --batch --with-colons --list-secret-keys "$MD2PDF_REPO_KEY" 2>/dev/null \
  | awk -F: '/^fpr/ {print $10; exit}' || true)"
[ -n "$fpr" ] || die "secret key $MD2PDF_REPO_KEY is not in the keyring"

shopt -s nullglob
debs=("$pkg_dir"/*.deb)
rpms=("$pkg_dir"/*.rpm)
[ ${#debs[@]} -gt 0 ] || die "no .deb in $pkg_dir"
[ ${#rpms[@]} -gt 0 ] || die "no .rpm in $pkg_dir"
if [ -e "$out" ] && [ -n "$(ls -A "$out")" ]; then
  die "$out is not empty"
fi
mkdir -p "$out/apt" "$out/rpm"
out="$(cd "$out" && pwd)"
sign=(gpg --batch --yes --pinentry-mode loopback --local-user "$fpr")

gpg --batch --armor --export "$fpr" > "$out/md2pdf.asc"
if [ -n "$manual" ]; then
  manual_link=" The manual, as a PDF: <a href=\"$base/md2pdf-manual.pdf\">md2pdf-manual.pdf</a>."
else
  manual_link=""
fi
render() {
  sed -e "s|@BASE_URL@|$base|g" -e "s|@KEY_FPR@|$fpr|g" \
      -e "s|@MANUAL@|$manual_link|" "$1" > "$2"
}
render "$here/index.html.in" "$out/index.html"
render "$here/md2pdf.repo.in" "$out/rpm/md2pdf.repo"
if [ -n "$manual" ]; then
  install -m 0644 "$manual" "$out/md2pdf-manual.pdf"
fi

# apt: flat repository; Release is generated outside apt/ so it does not list itself
cp "${debs[@]}" "$out/apt/"
(
  cd "$out/apt"
  apt-ftparchive packages . > Packages
  gzip -9kn Packages
  apt-ftparchive -o APT::FTPArchive::Release::Origin=md2pdf \
    -o APT::FTPArchive::Release::Label=md2pdf release . > ../Release.tmp
  mv ../Release.tmp Release
  "${sign[@]}" --clearsign --output InRelease Release
  "${sign[@]}" --armor --detach-sign --output Release.gpg Release
)

# dnf/yum: signed packages and signed repodata
cp "${rpms[@]}" "$out/rpm/"
(
  cd "$out/rpm"
  rpmsign --define "__gpg $(command -v gpg)" --define "_gpg_name $fpr" \
    --define "_gpg_path ${GNUPGHOME:-$HOME/.gnupg}" --addsign ./*.rpm >/dev/null
  createrepo_c --quiet .
  "${sign[@]}" --armor --detach-sign --output repodata/repomd.xml.asc repodata/repomd.xml
)

# GitHub Pages has no directory listing: write one per repository directory
listing() {
  local dir="$1" name="$2" entry
  {
    printf '<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>md2pdf %s</title></head>\n' "$name"
    printf '<body><h1>md2pdf %s</h1>\n<ul>\n<li><a href="../">../</a></li>\n' "$name"
    for entry in "$dir"/*; do
      entry="$(basename "$entry")"
      [ "$entry" = index.html ] && continue
      [ -d "$dir/$entry" ] && entry="$entry/"
      printf '<li><a href="%s">%s</a></li>\n' "$entry" "$entry"
    done
    printf '</ul></body></html>\n'
  } > "$dir/index.html"
}
listing "$out/apt" apt
listing "$out/rpm" rpm

# The screenshots in images/ are part of the published site; screenshots.html
# is the gallery, screenshots.md its Markdown counterpart.
images_src="$here/../../images"
if [ -d "$images_src" ] && [ -n "$(ls -A "$images_src")" ]; then
  mkdir -p "$out/images"
  find "$images_src" -maxdepth 1 -type f -exec cp {} "$out/images/" \;
  listing "$out/images" images
fi

echo "repositories built in $out for $base"
