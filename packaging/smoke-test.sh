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

# Colour emoji. The package carries its own font because the distributions do
# not agree: Debian ships CBDT bitmaps, Fedora ships COLRv1, and weasyprint
# colours only the first. weasyprint writes a CBDT glyph as an image XObject,
# so an image in the PDF is the proof that the emoji came out in colour --
# readable with grep, where the container has no poppler. The document holds
# no diagram on purpose: a diagram's PNG would satisfy the marker by itself.
test -s /usr/share/md2pdf/fonts/NotoColorEmoji.ttf
cat > emoji.md <<'MD'
# Emoji

Shipped :rocket: and 🎉
MD
md2pdf emoji.md
test -s emoji.pdf
grep -q "/Image" emoji.pdf || { echo "emoji rendered without colour" >&2; exit 1; }

echo "smoke test passed: $pkg"
