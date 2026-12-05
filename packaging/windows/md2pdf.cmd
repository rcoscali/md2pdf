@echo off
rem md2pdf launcher of the self-contained Windows package.
rem Runs md2pdf.py with the embedded Python. MD2PDF_BUNDLE tells md2pdf to
rem use the pandoc, Graphviz, WeasyPrint and fonts of this directory.
rem This file keeps CRLF line endings: cmd.exe can miss labels without them.
setlocal EnableExtensions DisableDelayedExpansion
call :set_bundle
set "PYTHONUTF8=1"
rem The embedded Python must not pick up the settings of another Python.
set "PYTHONHOME="
set "PYTHONPATH="
rem -B: no __pycache__ written into the package directory, which an MSI
rem uninstallation would leave behind (and which may not be writable).
rem -X utf8, like PYTHONUTF8=1: UTF-8 mode whatever the code page.
"%MD2PDF_BUNDLE%\python\python.exe" -B -X utf8 "%MD2PDF_BUNDLE%\md2pdf.py" %*
exit /b %ERRORLEVEL%

rem The directory of this file is read in a subroutine: in the main body, cmd.exe
rem gives the current directory when the launcher is invoked quoted through PATH
rem ("md2pdf" file.md). See https://bugs.winehq.org/show_bug.cgi?id=44369
rem and https://learn.microsoft.com/en-us/answers/questions/4233603/how-to-get-my-own-path-in-a-batch-file
:set_bundle
set "MD2PDF_BUNDLE=%~dp0"
if "%MD2PDF_BUNDLE:~-1%"=="\" set "MD2PDF_BUNDLE=%MD2PDF_BUNDLE:~0,-1%"
exit /b 0
