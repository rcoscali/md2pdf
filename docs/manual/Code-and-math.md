# Code and math

## Syntax highlighting

Code blocks are coloured by pandoc's highlighter. A block tagged with a
language uses it. An untagged fenced block gets a language only when md2pdf
finds a strong clue:

| Language | Clue |
|:---------|:-----|
| `diff` | `diff --git`, a `From <sha>` patch header, `--- a/` with `+++ b/`, or an `@@ -n,m +n,m @@` hunk |
| `xml` | starts with `<?xml` |
| `html` | starts with `<!DOCTYPE html` or `<html`, or a common element with its closing tag |
| `cmake` | `cmake_minimum_required(`, `add_executable(`, `add_library(`, `target_*(`, `find_package(`, `add_subdirectory(` |
| `makefile` | `.PHONY:`, or a `target:` line followed by a tab-indented recipe |
| `bash` | a sh/bash/dash/zsh shebang, `$ ` or `# ` prompts on half the lines, or `fi`/`done`/`esac` |
| `cpp` | `std::`, `#include <header>` without `.h`, `template <`, `namespace`, `nullptr`, `public:` |
| `c` | `#include <x.h>` or `#include "x"`, `#define`, `int main(` |
| `javascript` | `console.`, `require(`, `import … from '…'`, `export default/const/function`, `document.`, `=>` with `const`/`let` |

Without a clue the block stays plain. Indented code blocks are never guessed:
they carry no tag to contradict the guess, so a wrong one would be
uncorrectable.

Tag a block to force its language, or tag it `text` to keep it plain:

`````markdown
````text
This is left alone, even though it looks like a shell session.
````
`````

`--highlight-style` selects one of pandoc's styles. The dark ones —
`espresso`, `zenburn`, `breezedark` — also darken the background of the
highlighted blocks. `--no-highlight` turns colours and guessing off.

## A language pandoc does not know

pandoc colours the languages of its own list (`pandoc
--list-highlight-languages`). For another one, give md2pdf a syntax
definition in the KDE format — the XML files Kate uses:

```sh
md2pdf --syntax-definition ./my-lang.xml doc.md
```

`--syntax-definition` is repeatable, so a project can ship several. A
block tagged with the language name then gets coloured.

## The syntax directory

Definitions placed in the syntax directory are loaded without an option, so a
project does not have to repeat `--syntax-definition` on every run:

| Platform | Directory |
|:---------|:----------|
| Linux, macOS | `${XDG_DATA_HOME:-~/.local/share}/md2pdf/syntax/` |
| Windows | `%LOCALAPPDATA%\md2pdf\syntax\` |

md2pdf does not create the directory; create it and copy the definitions
into it. Its sub-directories are not read. `MD2PDF_SYNTAX_DIR` names another
directory, which then replaces this one, and `--no-syntax-dir` ignores the
directory for one conversion.

The files are given in the order of their names, after those of
`--syntax-definition`: pandoc keeps the first definition of a language, so
the one named on the command line is used rather than the directory's.

md2pdf reads a directory of its own, not Kate's
(`~/.local/share/org.kde.syntax-highlighting/syntax/`). A file pandoc cannot
read makes every conversion fail with pandoc's message naming it, and a
definition can replace one of pandoc's own languages; a directory filled for
an editor would bring both without anybody asking. To use Kate's directory
all the same, set `MD2PDF_SYNTAX_DIR` to it.

## Math

Formulas written as `$…$` or `$$…$$` are rendered as vector images.

| Engine | Needs | Behaviour |
|:-------|:------|:----------|
| `mathjax` (default) | Node.js ≥ 18.19, npm | MathJax 3.2.2 installed with npm on first use, which needs network access |
| `latex` | `latex` and `dvisvgm` | TeX's own typesetting, with amsmath and amssymb loaded |
| `none` | nothing | the TeX source, in a code font |

`--math latex` falls back to MathJax when the tools are missing, and renders
with MathJax a formula LaTeX rejects: a formula rendered by the wrong engine
is still a formula. `latex` runs with shell escape disabled and file access
limited to its working directory, `dvisvgm` with all specials disabled.

`\tag{…}` on a display formula is shown as a right-aligned label.

A formula that cannot be rendered stays as TeX source and md2pdf prints a
warning; the conversion never fails because of math. A literal dollar next to
a digit or a word can be read by pandoc as a delimiter — write it `\$`.

On Debian and Ubuntu, LaTeX needs:

```sh
sudo apt install texlive-latex-base texlive-base dvisvgm
```
