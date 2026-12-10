@echo off
rem "Convert to PDF with md2pdf", the entry the MSI adds to the right-click
rem menu of .md and .markdown files in Explorer. Explorer runs this file with
rem the path of the file that was clicked.
rem
rem It converts that file with the launcher of the package, md2pdf.cmd, one
rem directory up; the PDF is written next to the file. The options in the
rem environment variable MD2PDF_EXPLORER_OPTIONS, if it is set, are passed
rem before the file name. When the conversion fails, the window stays open
rem until a key is pressed, so that the messages can be read.
rem
rem It lives in a subdirectory because the directory of md2pdf.cmd is on the
rem PATH and must expose that one program only.
rem This file keeps CRLF line endings: cmd.exe can miss labels without them.
setlocal EnableExtensions DisableDelayedExpansion
call :set_package
if "%~1"=="" goto usage
call "%MD2PDF_EXPLORER_PACKAGE%\md2pdf.cmd" %MD2PDF_EXPLORER_OPTIONS% "%~1"
set "MD2PDF_EXPLORER_STATUS=%ERRORLEVEL%"
if "%MD2PDF_EXPLORER_STATUS%"=="0" exit /b 0
echo.
echo md2pdf could not convert "%~1" (exit code %MD2PDF_EXPLORER_STATUS%).
echo The messages above say why. Press a key to close this window.
pause >nul
exit /b %MD2PDF_EXPLORER_STATUS%

:usage
echo Usage: convert.cmd FILE.md
echo Converts FILE.md to a PDF next to it. This is what the Explorer menu
echo "Convert to PDF with md2pdf" runs; from a terminal, use md2pdf.
exit /b 2

rem The package directory is the parent of this file's. %~dp0 is read in a
rem subroutine for the reason given in md2pdf.cmd, and the for loop turns
rem "explorer\.." into the plain path of the package.
:set_package
for %%I in ("%~dp0..") do set "MD2PDF_EXPLORER_PACKAGE=%%~fI"
exit /b 0
