#!/usr/bin/env bash
# Build the repositories from PKG_DIR with a throwaway key, serve them over
# HTTP on localhost, then install md2pdf with apt (debian:stable) and dnf
# (fedora:latest) in containers.
#   check-repo.sh PKG_DIR VERSION
set -euo pipefail

[ $# -eq 2 ] || { echo "usage: check-repo.sh PKG_DIR VERSION" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
pkg_dir="$1"
version="$2"
port=8765
base="http://127.0.0.1:$port"
work="$(mktemp -d)"
server=""
cleanup() {
  [ -z "$server" ] || kill "$server"
  GNUPGHOME="$work/gnupg" gpgconf --kill gpg-agent || true
  rm -rf "$work"
}
trap cleanup EXIT

export GNUPGHOME="$work/gnupg"
install -d -m 0700 "$GNUPGHOME"
gpg --batch --pinentry-mode loopback --passphrase '' \
  --quick-gen-key 'md2pdf test <test@example.invalid>' ed25519 sign never 2>/dev/null
key="$(gpg --with-colons --list-secret-keys | awk -F: '/^fpr/ {print $10; exit}')"
MD2PDF_REPO_KEY="$key" MD2PDF_REPO_URL="$base" \
  "$here/build-repo.sh" "$pkg_dir" "$work/site"

python3 -m http.server "$port" --bind 127.0.0.1 --directory "$work/site" >/dev/null 2>&1 &
server=$!
for _ in $(seq 50); do
  curl -fs "$base/md2pdf.asc" >/dev/null && break
  sleep 0.2
done

docker run --rm -i --network host debian:stable sh -s -- "$base" "$version" <<'SH'
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl ca-certificates >/dev/null
install -d /etc/apt/keyrings
curl -fsSL "$1/md2pdf.asc" -o /etc/apt/keyrings/md2pdf.asc
echo "deb [signed-by=/etc/apt/keyrings/md2pdf.asc] $1/apt ./" > /etc/apt/sources.list.d/md2pdf.list
apt-get update -qq
apt-get install -y -qq md2pdf >/dev/null
test "$(md2pdf --version)" = "md2pdf $2"
echo "apt install ok"
SH

docker run --rm -i --network host fedora:latest sh -s -- "$base" "$version" <<'SH'
set -eu
curl -fsSL "$1/rpm/md2pdf.repo" -o /etc/yum.repos.d/md2pdf.repo
dnf install -y -q md2pdf >/dev/null
test "$(md2pdf --version)" = "md2pdf $2"
echo "dnf install ok"
SH

echo "repository check passed"
