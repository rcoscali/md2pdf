# Emoji, rendered the same on every platform — design

## Intent

md2pdf renders emoji differently depending on where it runs, and nothing in the
project says so or controls it. The differences were measured, not guessed.

- **Linux on Debian**, with the pinned WeasyPrint 67.0: colour. fontconfig
  falls back to the system Noto Color Emoji, whose CBDT bitmaps WeasyPrint
  writes into the PDF as RGB images with a soft mask. One image per emoji,
  skin-tone modifiers and variation selectors included.
- **Windows**, with the shipped 1.12.0 bundle: black and white. The bundle
  reaches the system Segoe UI Emoji and embeds it (`Segoe-UI-Emoji`, CID
  TrueType), but Segoe is a COLRv0 font — colour in layered vector form — and
  WeasyPrint 67 draws only its base layer. Measured by rendering a probe on
  `windows-latest` against the published ZIP: `pdfimages` finds no image at
  all. `🇫🇷` prints as the letters `FR`, the skin-tone sequence prints as an
  incoherent composite, and the ZWJ sequence overlaps.
- **Linux on Fedora** is a third behaviour, and it is the one that settles the
  design. Fedora's `google-noto-color-emoji-fonts` ships
  `/usr/share/fonts/google-noto-color-emoji-fonts/Noto-COLRv1.ttf` — COLR and
  CPAL, no CBDT. That is the same format WeasyPrint cannot compose, so Fedora
  renders monochrome exactly as Windows does.
- **A machine with no emoji font at all** shows empty boxes.

So the rendering depends on which font the machine happens to carry, and in
which of two incompatible colour formats. Asking a distribution for "an emoji
font" does not answer the question, because Debian and Fedora answer it
differently. The project has never made this choice; this design makes it, by
pinning one font and carrying it on every platform.

A second, smaller gap: pandoc is called without its `emoji` extension, so the
`:rocket:` shortcode is left as literal text.

## Goals

- The same document renders the same way on Linux and on Windows, and on any
  distribution: colour emoji, from a font md2pdf pins and ships, not from
  whatever the machine provides.
- Noto Color Emoji is pinned in `packaging/windows/components.json` like every
  other component: exact version, exact URL, SHA-256, SPDX licence. It then
  flows into the SBOM with no further work, since `packaging/sbom.py` reads
  that file.
- On Windows the font is an **optional part of the installation**. The user is
  shown the choice with its cost and can decline it.
- Declining it degrades, it does not break: without the font md2pdf renders as
  it does today on that platform.
- `:rocket:` and the other pandoc shortcodes produce emoji.
- A table whose cells hold emoji is laid out with their real width.

## Non-goals

- macOS. The project builds for Linux and Windows only (CI runs
  `ubuntu-latest` and `windows-latest`, and `install.sh` has no Darwin branch).
- Rendering ZWJ sequences perfectly. `👨‍👩‍👧` is imperfect on Linux today and
  will stay imperfect: it is a shaping question in Pango, not a font we pin.
- Making the font optional on Linux. A deb and an rpm have no dialog to ask
  with, and splitting out an `md2pdf-emoji` package was considered and
  declined: the machinery costs more than the 11 MB it would save. A user who
  does not want the file deletes it, which is a supported state (see Design).
- Letting the user pick an emoji font, or a monochrome mode, from the command
  line. If that is ever wanted it is a later feature; nothing here forecloses
  it.
- Emoji inside Graphviz, Mermaid or PlantUML diagrams, which render through
  their own programs and fonts.
- Reworking the installer's maintenance flow. See the Windows option below.

## Anti-goals

Things that would make this a failure even if emoji rendered:

- A Windows installation that silently grows by 11 MB. The user is told the
  cost before paying it; that is the point of the option.
- A font installed into the system font path, where it would compete with the
  distribution's own. md2pdf's copy lives under md2pdf's own directory and is
  reached by an explicit `@font-face`, so the system font is neither replaced
  nor shadowed.
- A code path that fails, or renders differently in some subtler way, when the
  font is absent. Absence is a supported configuration, not an error.
- A change that makes conversions fail for people who have no interest in
  emoji. In particular, passing an extension an older pandoc does not know
  would break *every* conversion, not just emoji ones.
- An unpinned download. "Latest" URLs are rejected by
  `test_components_are_fully_pinned`, and rightly.

## Constraints

- **One file, no runtime dependency.** `src/md2pdf/cli.py` stays a single file
  whose `dependencies` are empty; nothing here adds an import outside the
  standard library.
- **`components.json` is tested for shape.** `test_components_are_fully_pinned`
  requires, for every component but `weasyprint`: an `https://` `url`, a
  64-hex `sha256`, a non-empty `version` and `license`, and the version
  appearing **inside the URL**. It also asserts the exact set of component
  names, so adding one means updating that set in the same commit.
- **Licence files come out of an archive.** `build.ps1` resolves
  `license_files` against the unpacked component root. Noto Color Emoji is
  pinned as a bare `.ttf`, which has no licence file beside it — see Design.
- **The MSI harvests the whole staged tree.** `Feature Id="Main"` includes
  `!(bindpath.Stage)\**`, so a file that must be optional has to be excluded
  from that glob and declared in its own feature.
- **The installer has no feature tree in its UI**, and declares
  `ARPNOMODIFY=1` ("One feature: nothing to change, only repair or remove").
  Its custom dialog set routes maintenance through Repair and Remove only.
- **`test_wix_source_invariants` asserts `"CustomAction" not in wxs`.** A
  `SetProperty` approach satisfies that; a custom action would not.
- **The font is not committed.** 11 MB of binary does not go into git; it is
  fetched at build time and checked against its hash, as every other component
  is.

## Approaches

Three ways to make the platforms agree were considered, with the evidence above
in hand.

**A — Pin and ship a colour emoji font (chosen).** Noto Color Emoji becomes a
pinned component, carried by the Windows bundle and by the Linux packages, and
named explicitly in the CSS. Same rendering everywhere, nothing taken away from
anyone, and the format lottery between distributions disappears. Costs about
11 MB on a 102 MB ZIP and about 11 MB on each Linux package; CBDT data is
already PNG-compressed, so it is real download.

**B — Monochrome everywhere.** The Noto Emoji variant weighs about 1 MB, is
arguably better suited to a printed technical manual, and would make the
platforms agree by levelling down. Rejected: a visible regression on Debian,
where colour works today, and the ask was consistency, not less.

**C — Document the difference and change nothing.** Free and honest, but it
does not do what was asked.

A was chosen. Within A, the Linux half was first drafted as "recommend the
distribution's font"; the Fedora measurement above killed that, and the user
chose to ship the pinned font on Linux too.

## Design

### The pin

A new component in `packaging/windows/components.json` — the file is named for
Windows but is now the project's single list of pinned third-party material,
which `packaging/sbom.py` already treats it as:

```json
"noto-emoji": {
  "version": "2.051",
  "url": "https://github.com/googlefonts/noto-emoji/raw/v2.051/fonts/NotoColorEmoji.ttf",
  "sha256": "72a635cb3d2f3524c51620cdde406b217204e8a6a06c6a096ff8ed4b5fd6e27b",
  "license": "OFL-1.1",
  "license_files": ["LICENSE"]
}
```

Downloaded and hashed while writing this: 10 673 480 bytes, first table `CBDT`,
`Version 2.051;GOOG;noto-emoji:20250818:e92753bf`. The version appears in the
URL, as the test requires.

The upstream releases carry no font asset, so the pin is a raw file at an
immutable tag. The tag could in principle be moved; the SHA-256 is what makes
that harmless, which is exactly why every component carries one.

**The licence.** The pinned file is a bare `.ttf` with no licence beside it, so
`license_files` cannot be resolved against an unpacked archive the way
`dejavu-fonts` is. `graphviz` already has this problem and `build.ps1`
special-cases it with `Write-LicenseFile`. Follow that precedent. What is fixed
here is the outcome: the bundle ships the OFL text as `licenses\noto-emoji.txt`,
and the Linux packages ship it as
`/usr/share/doc/md2pdf/LICENSE-noto-emoji`, as every other component ships its
licence.

### Where the font lives, and how md2pdf finds it

One new function, `emoji_font_path()`, returns the first of these that exists,
or `None`:

1. `<bundle>/fonts/NotoColorEmoji.ttf` — the Windows bundle, found through the
   existing `bundle_dir()`.
2. `/usr/share/md2pdf/fonts/NotoColorEmoji.ttf` — where the deb and the rpm put
   it.

`bundle_font_css()` is renamed or complemented so that the emoji rule is
emitted on both platforms, not only when a bundle exists:

```css
@font-face { font-family: "md2pdf Emoji"; src: url("file:///…/NotoColorEmoji.ttf"); }
```

Verified that this works: a page whose stack is
`"DejaVu Sans", "md2pdf Emoji", sans-serif`, rendered by the pinned WeasyPrint
from a file URI, embeds the font and emits one RGB image plus soft mask per
emoji — colour, including `🇫🇷` and the skin-tone sequence. It is the mechanism
the bundle already uses for DejaVu, so what holds on Linux holds on Windows.

**When no candidate exists, no rule is emitted.** That is the whole of the
graceful degradation, and it covers every case at once: the MSI feature
declined, the file deleted from the ZIP or from `/usr/share/md2pdf/fonts`, a
pip install, the single-file `md2pdf` asset, a source checkout. The family
simply does not resolve, the stack falls through, and fontconfig does what it
does today. No condition to write, no error path.

### The CSS stack

`md2pdf Emoji` is appended to the body and monospace stacks (`cli.py` lines
657, 666, 758, 768 in the version this was written against), after the DejaVu
entry and before the generic family. Appending rather than prepending matters:
a font-family list is consulted per character, so Latin text keeps coming from
DejaVu and only the characters DejaVu lacks reach the emoji font.

The stack is the same string on both platforms, which is what keeps them
honest.

### Shipping it on Linux

`packaging/build-packages.sh` downloads the pinned URL and verifies the SHA-256
before packaging — the same contract as the Windows build, and it fails the
build on a mismatch rather than shipping unknown bytes. `nfpm.yaml` gains the
font and its licence to `contents`, at the paths above.

No `depends` or `recommends` entry for a distribution emoji font: md2pdf now
carries its own, and naming the system one would reintroduce the Debian/Fedora
divergence this design exists to remove.

### The Windows option

A second MSI feature:

```xml
<Feature Id="Main" …>
  <Files Directory="InstallDir" Include="!(bindpath.Stage)\**"
         Exclude="!(bindpath.Stage)\fonts\NotoColorEmoji.ttf" />
  …
</Feature>
<Feature Id="EmojiFont" Title="Colour emoji font" Level="1" …>
  <Files Directory="InstallDir" Include="!(bindpath.Stage)\fonts\NotoColorEmoji.ttf" />
</Feature>
```

The choice is offered the way this installer already offers choices: a tick box
in a dialog of the custom set, laid out like `ExplorerMenuDlg`, ticked by
default, stating the size plainly — roughly "Install the colour emoji font
(adds about 11 MB). Without it, emoji are rendered in black and white." The box
sets a public property `EMOJIFONT`, and the feature's install level is driven
from it by `SetProperty`, not by a custom action.

`EMOJIFONT` rather than `ADDLOCAL` as the documented interface because the
installer's other two options are already public properties (`EXPLORERMENU`,
`CACHEMENU`): one idiom for scripted installs, documented in the same place.
`ADDLOCAL`/`REMOVE` keep working, as they do for any feature.

**The choice is made at install time only.** `ARPNOMODIFY=1` stays, there is no
Change entry, and the decline is not remembered across versions: a major
upgrade is an uninstall and reinstall, so the box is presented again, ticked
again, and a user who still does not want the font unticks it again. Offering
it through "Change" in Add/Remove Programs, and remembering a decline with a
registry marker the way `EXPLORERMENU` does, was considered and declined: it
would rework the maintenance dialog flow for every installation of md2pdf, far
beyond emoji. The cost of the chosen route is one extra untick per upgrade, and
the user is never charged 11 MB without being asked.

**The ZIP keeps the font unconditionally.** It has no installer to ask with,
and a portable archive is extracted, not installed: a user who does not want
the file deletes it, and `emoji_font_path()` then finds nothing. Same code
path, no second mechanism.

### Shortcodes

pandoc gains the `emoji` extension, which means naming the reader format where
it was left to pandoc's default. There are **two** call sites, and both need
it:

- the main conversion, `-f markdown+emoji` (or `-f json` when the AST path is
  taken, unaffected);
- the maths pre-pass at `cli.py:4119`, `pandoc <file> -t json`, which runs
  whenever the document contains `$`. Without `+emoji` there, shortcodes would
  stay literal in every document that also has a formula — a silent, puzzling
  inconsistency.

Verified that the extension produces
`<span class="emoji" data-emoji="rocket">🚀</span>`.

Naming the reader format explicitly pins what had been pandoc's default. That
is deliberate: the default was never chosen either, and `markdown` is what
pandoc already used.

**No version floor is declared.** The `emoji` extension has existed since
pandoc 2.0; Debian stable carries 3.1.11.1 and the bundle pins 3.14, both of
which list it. Should a pandoc somewhere not know it, the failure is loud —
pandoc exits 23 with "The extension emoji is not supported for markdown" —
rather than silent, which is the failure mode worth avoiding.

### Width of an emoji in a table

`TABLE_FILTER_LUA`'s `char_width` returns `0.65` em for any multi-byte
character. An emoji advances about one em. The function gains a branch before
that one: a code point at or above U+1F300, or in the pictographic ranges that
sit lower (U+2600–U+27BF, U+2B00–U+2BFF), counts as `1.0`. The existing `0.65`
stays for everything else multi-byte, which is accented Latin and the like.

### Box-art drawings

`box_art_svg_text` measures a line with `len(line)` in code points against a
fixed monospace advance, so an emoji inside a drawing shifts the figure. The
same width rule applies: count a pictographic code point as two columns.

## Verification

- `test_components_are_fully_pinned` gains `noto-emoji` in its expected set,
  which is the test noticing the new component by design.
- `emoji_font_path()`: finds the bundle copy, finds the Linux copy, returns
  `None` when neither exists.
- `bundle_font_css()` emits the emoji rule when the font is found and emits
  nothing when it is not — the degradation is the behaviour most worth pinning.
- The CSS stacks name `md2pdf Emoji`, so a future edit to the stacks does not
  silently drop it.
- The emoji width branch returns a wider value than the generic multi-byte one,
  exercised through the Lua filter as the table tests do.
- `packaging/sbom.py` needs no change; `tests/test_sbom.py` already asserts
  that every pinned component appears in the SBOM, so it covers the new one.
- **Colour on Windows** is only provable on Windows. `smoke-test.ps1` converts
  a document holding an emoji and asserts the PDF contains an image XObject.
  `windows-latest` has no poppler, and adding an unpinned download to a build
  whose every input is hash-checked would be wrong, so the assertion scans the
  PDF for `/Subtype` `/Image` with the bundle's own Python. This is the only
  thing that would catch a WeasyPrint upgrade losing CBDT support.
- **The declined feature** gets its own smoke-test scenario: install with
  `EMOJIFONT=0`, convert the same document, assert it still succeeds and that
  the PDF has no image. That is the anti-goal "absence is a supported
  configuration" turned into a test.
- The Debian and Fedora container steps of `ci.yml` assert the same thing for
  the deb and the rpm, which is what proves the Fedora divergence is closed.

## Left to the builder

- Which of the two existing licence mechanics to use for `noto-emoji`
  (`Write-LicenseFile` as for `graphviz`, or pinning the OFL text as a second
  file), given that the bundle must ship `licenses\noto-emoji.txt`.
- Whether `emoji_font_path()` is a new function beside `bundle_font_css()` or a
  widening of it, and how the Linux prefix is derived (a constant, or relative
  to `sys.argv[0]`).
- The exact wording and geometry of the installer dialog, following
  `ExplorerMenuDlg`, and where it sits in the dialog sequence.
- The exact set of code point ranges counted as pictographic, and whether to
  share one helper between the Lua filter and `box_art_svg_text` or to keep two
  small rules.
- Documentation: `README.md` gains a short section on emoji, the man page
  records `EMOJIFONT`, and `packaging/windows/README.md` records the optional
  feature.
