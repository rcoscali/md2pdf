@echo off
rem md2pdf launcher of the self-contained Windows package.
rem Runs md2pdf.py with the embedded Python. MD2PDF_BUNDLE tells md2pdf to
rem use the pandoc, Graphviz, WeasyPrint and fonts of this directory.
setlocal EnableExtensions DisableDelayedExpansion
set "MD2PDF_BUNDLE=%~dp0"
if "%MD2PDF_BUNDLE:~-1%"=="\" set "MD2PDF_BUNDLE=%MD2PDF_BUNDLE:~0,-1%"
set "PYTHONUTF8=1"
rem The embedded Python must not pick up the settings of another Python.
set "PYTHONHOME="
set "PYTHONPATH="
"%MD2PDF_BUNDLE%\python\python.exe" "%MD2PDF_BUNDLE%\md2pdf.py" %*
exit /b %ERRORLEVEL%
