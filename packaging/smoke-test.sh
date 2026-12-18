#!/bin/sh
# Install a built md2pdf package in a fresh Debian or Fedora container,
# then convert a sample document with a DOT diagram.
#   smoke-test.sh PACKAGE VERSION
set -eu
[ $# -eq 2 ] || { echo "usage: smoke-test.sh PACKAGE VERSION" >&2; exit 2; }
pkg="$1"
version="$2"

case "$pkg" in
  *.deb) apt-get update -qq && apt-get install -y -qq "$pkg" >/dev/null ;;
  *.rpm) dnf install -y -q "$pkg" >/dev/null ;;
  *) echo "smoke-test.sh: unknown package type: $pkg" >&2; exit 2 ;;
esac

test "$(md2pdf --version)" = "md2pdf $version"
test -s /usr/share/man/man1/md2pdf.1.gz
test -s /usr/share/man/man7/md2pdf.7.gz
cd "$(mktemp -d)"
cat > smoke.md <<'MD'
# Smoke test

## Diagram

```dot
digraph G { A -> B; }
```
MD
md2pdf smoke.md
test -s smoke.pdf
echo "smoke test passed: $pkg"
