Licences of the components embedded in md2pdf for Windows
==========================================================

md2pdf itself is distributed under the licence in ..\LICENSE.

VERSIONS.txt, next to md2pdf.cmd, gives the version and the download address
of each component.

Licence of each component, as published with it:

  python.txt        Python, embeddable distribution (directory python\)
                    Python Software Foundation License; the file also lists
                    the licences of the libraries built into Python.
  weasyprint.txt    WeasyPrint (directory weasyprint\), BSD 3-Clause.
  pandoc.txt        pandoc (directory pandoc\), GNU GPL version 2 or later:
                    copyright notice; the licence text is GPL-2.0.txt.
  graphviz.txt      Graphviz (directory graphviz\), Eclipse Public License 2.0.
  dejavu-fonts.txt  DejaVu fonts (directory fonts\), Bitstream Vera and Arev
                    font licences; DejaVu changes are in the public domain.
  fonttools.txt     fontTools (python\Lib\site-packages\fontTools), MIT.
  pillow.txt        Pillow (python\Lib\site-packages\PIL), MIT-CMU, followed
                    by the licences of the libraries built into Pillow.

Graphviz and WeasyPrint carry libraries of other projects (cairo, Pango,
GLib, FreeType, HarfBuzz, OpenSSL, the GCC and Microsoft runtimes, Python
packages, ...). THIRD-PARTY.txt lists them with their versions and licences
and names the file of this directory that holds each licence text. The other
files of this directory are those standard licence texts, named by their
SPDX identifier (GPL-2.0.txt, LGPL-2.1.txt, MIT.txt, ...).

Source code
-----------

The programs and libraries below are distributed here in binary form under
the GNU GPL or LGPL. Their source code is published at these addresses (the
versions are those given in VERSIONS.txt and THIRD-PARTY.txt):

  pandoc            https://github.com/jgm/pandoc/releases (tag of the
                    version), also https://hackage.haskell.org/package/pandoc
  Graphviz's        GLib https://download.gnome.org/sources/glib/
  libraries         Pango https://download.gnome.org/sources/pango/
                    cairo https://cairographics.org/releases/
                    GNU FriBidi https://github.com/fribidi/fribidi/releases
                    GNU libiconv https://ftp.gnu.org/gnu/libiconv/
                    GNU gettext https://ftp.gnu.org/gnu/gettext/
                    GTS https://gts.sourceforge.net/
                    ANN https://www.cs.umd.edu/~mount/ANN/
                    getopt-win https://github.com/ludvikjerabek/getopt-win
                    Build recipes: https://github.com/microsoft/vcpkg (ports)
                    and https://gitlab.com/graphviz/graphviz-windows-dependencies
  WeasyPrint's      The DLLs come from MSYS2 packages; the sources of each
  libraries         package are at https://repo.msys2.org/mingw/sources/ and
                    the build recipes at https://github.com/msys2/MINGW-packages.
                    PyInstaller bootloader:
                    https://github.com/pyinstaller/pyinstaller
                    GCC runtime libraries: https://gcc.gnu.org/
