#Requires -Version 7.0
<#
.SYNOPSIS
Builds the self-contained Windows x64 package of md2pdf.

.DESCRIPTION
Downloads every component pinned in components.json (each checked against
its SHA-256), assembles the package tree in <OutDir>\stage\md2pdf and zips
it as <OutDir>\md2pdf-X.Y.Z-windows-x64.zip, X.Y.Z being __version__ of
src/md2pdf/cli.py, then builds <OutDir>\md2pdf-X.Y.Z-windows-x64.msi from
the same tree with WiX (md2pdf.wxs; WiX is installed as a global .NET tool if
absent). Downloads are kept in the cache directory and reused when their
checksum still matches. Exits with a non-zero code on any failure.

WeasyPrint is the exception among the components: upstream publishes only a
PyInstaller onefile executable, whose every launch unpacks ~29 MiB into %TEMP%
before it can render anything, and a conversion pays that before any useful
work. This script therefore BUILDS WeasyPrint as a onedir bundle from the
wheels pinned in components.json, so that the executable runs unpacked. That
needs a Python interpreter, an internet connection for the wheels and the GTK
DLLs of MSYS2 mingw64 (all pinned by version and SHA-256 in components.json),
and no MSYS2 installation: the packages are unpacked into the package tree.

.PARAMETER OutDir
Output directory (created if missing). Default: dist.

.PARAMETER CacheDir
Download cache. Default: <OutDir>\downloads.

.PARAMETER SkipMsi
Do not build the MSI (no WiX or .NET SDK needed).

.PARAMETER PythonExe
Python interpreter used to build the WeasyPrint bundle. Default: the python
of the PATH, then the py launcher. Its major.minor must be the one pinned as
weasyprint.build.python in components.json (3.12 today).

.EXAMPLE
pwsh packaging/windows/build.ps1 -OutDir dist -SkipMsi
#>
[CmdletBinding()]
param(
    [string] $OutDir = 'dist',
    [string] $CacheDir = '',
    [string] $PythonExe = '',
    [switch] $SkipMsi
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Native commands report failure through $LASTEXITCODE, checked after each.
$PSNativeCommandUseErrorActionPreference = $false
# The progress bar makes Invoke-WebRequest many times slower.
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).ProviderPath
$OutDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutDir)
if ($CacheDir) {
    $CacheDir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($CacheDir)
} else {
    $CacheDir = Join-Path $OutDir 'downloads'
}
$WorkDir = Join-Path $OutDir 'work'
$StageDir = Join-Path $OutDir 'stage'
$Bundle = Join-Path $StageDir 'md2pdf'

# The eight faces cli.py turns into @font-face rules (see bundle_font_css).
$FontFiles = @(
    'DejaVuSans.ttf', 'DejaVuSans-Bold.ttf', 'DejaVuSans-Oblique.ttf', 'DejaVuSans-BoldOblique.ttf',
    'DejaVuSansMono.ttf', 'DejaVuSansMono-Bold.ttf', 'DejaVuSansMono-Oblique.ttf', 'DejaVuSansMono-BoldOblique.ttf'
)

function Step([string] $Message) {
    Write-Host "==> $Message"
}

function New-CleanDirectory([string] $Path) {
    if (Test-Path -LiteralPath $Path) {
        Remove-Item -LiteralPath $Path -Recurse -Force
    }
    New-Item -ItemType Directory -Path $Path -Force | Out-Null
}

function Get-Sha256([string] $Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Get-PinnedFile([string] $Url, [string] $Sha256, [string] $FileName) {
    # Returns the path of the cached file, downloading it unless the cached
    # copy already has the expected SHA-256. Fails on a checksum mismatch.
    $dest = Join-Path $CacheDir $FileName
    if ((Test-Path -LiteralPath $dest -PathType Leaf) -and ((Get-Sha256 $dest) -eq $Sha256)) {
        Write-Host "    cached     $FileName"
        return $dest
    }
    Write-Host "    download   $Url"
    $part = "$dest.part"
    if (Test-Path -LiteralPath $part) {
        Remove-Item -LiteralPath $part -Force
    }
    Invoke-WebRequest -Uri $Url -OutFile $part -MaximumRetryCount 3 -RetryIntervalSec 5
    $actual = Get-Sha256 $part
    if ($actual -ne $Sha256) {
        Remove-Item -LiteralPath $part -Force
        throw "SHA-256 mismatch for $Url`n  expected $Sha256`n  actual   $actual"
    }
    Move-Item -LiteralPath $part -Destination $dest -Force
    return $dest
}

function Expand-Zip([string] $Archive, [string] $Destination) {
    # .NET rather than Expand-Archive, which refuses the .whl extension.
    # ExtractToDirectory rejects entries that would land outside Destination.
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    [System.IO.Compression.ZipFile]::ExtractToDirectory($Archive, $Destination, $true)
}

function Expand-Component([string] $Archive, [string] $Name) {
    # Extracts into the work directory; returns the content root, that is the
    # single top-level directory when the archive has one (pandoc-3.14\, ...).
    $dest = Join-Path $WorkDir $Name
    Expand-Zip $Archive $dest
    $entries = @(Get-ChildItem -LiteralPath $dest -Force)
    if ($entries.Count -eq 1 -and $entries[0].PSIsContainer) {
        return $entries[0].FullName
    }
    return $dest
}

function Assert-File([string] $Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Expected file not found: $Path"
    }
}

function Copy-File([string] $Source, [string] $Destination) {
    Assert-File $Source
    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
}

function Write-LicenseFile([string] $Destination, [string[]] $Sources) {
    # Concatenates the licence files of one component, bytes unchanged,
    # each preceded by a line naming it.
    foreach ($src in $Sources) {
        Assert-File $src
    }
    $stream = [System.IO.File]::Create($Destination)
    try {
        foreach ($src in $Sources) {
            $header = [System.Text.Encoding]::ASCII.GetBytes(
                "===== $([System.IO.Path]::GetFileName($src)) =====`r`n`r`n")
            $stream.Write($header, 0, $header.Length)
            $bytes = [System.IO.File]::ReadAllBytes($src)
            $stream.Write($bytes, 0, $bytes.Length)
            $tail = [System.Text.Encoding]::ASCII.GetBytes("`r`n`r`n")
            $stream.Write($tail, 0, $tail.Length)
        }
    } finally {
        $stream.Dispose()
    }
}

function Get-PythonConstant([string] $Text, [string] $Name) {
    $m = [regex]::Match($Text, "(?m)^$Name\s*=\s*[""']([^""']+)[""']")
    if (-not $m.Success) {
        throw "No $Name in src/md2pdf/cli.py"
    }
    return $m.Groups[1].Value
}

function Find-Interpreter([string] $Requested) {
    # The Python that builds the weasyprint bundle. -PythonExe wins; otherwise
    # the one of the PATH, then the py launcher. Reports itself so that a
    # build log names the interpreter that produced the bundle.
    $found = $null
    if ($Requested) {
        # Resolve-Path, not Test-Path: it turns a relative path into the
        # absolute one the log should show. Its $null is checked before
        # .ProviderPath, which under StrictMode throws on $null.
        $resolved = Resolve-Path -LiteralPath $Requested -ErrorAction SilentlyContinue
        if ($null -eq $resolved) {
            throw "-PythonExe $Requested does not exist"
        }
        $found = $resolved.ProviderPath
        if (-not (Test-Path -LiteralPath $found -PathType Leaf)) {
            throw "-PythonExe $Requested is not a file"
        }
    } else {
        $cmd = Get-Command python -CommandType Application -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($cmd) {
            $found = $cmd.Source
        } else {
            $cmd = Get-Command py -CommandType Application -ErrorAction SilentlyContinue |
                Select-Object -First 1
            if ($cmd) {
                $found = $cmd.Source
            }
        }
        if (-not $found) {
            throw 'No Python interpreter found: put one on the PATH or pass -PythonExe'
        }
    }
    $version = (& $found -c 'import sys; print("%d.%d" % sys.version_info[:2])').Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "$found -c failed with code $LASTEXITCODE"
    }
    if ($version -ne $script:BuildPythonMM) {
        throw "$found is Python $version; the weasyprint bundle is built with $($script:BuildPythonMM) (components.json weasyprint.build.python)"
    }
    return $found
}

function Expand-Package([string] $Archive, [string] $Destination) {
    # A .pkg.tar.zst of MSYS2. Windows' tar (bsdtar) reads zstd natively, so no
    # zstd program is needed.
    New-Item -ItemType Directory -Path $Destination -Force | Out-Null
    & tar -xf $Archive -C $Destination
    if ($LASTEXITCODE -ne 0) {
        throw "tar -xf $Archive exited with code $LASTEXITCODE"
    }
}

function Save-NativeLibrary([string] $Source, [string] $Destination) {
    # Copies a DLL of the MSYS2 packages into the bundle when it is a file
    # (a package carries the same name as a symlink and as its target).
    if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
        return $false
    }
    $item = Get-Item -LiteralPath $Source
    # A symlink would not survive the zip and the MSI: copy the target's bytes.
    if ($item.LinkType) { return $false }
    Copy-Item -LiteralPath $Source -Destination $Destination -Force
    return $true
}

function Build-WeasyprintOnedir([string] $Destination) {
    <#
      Builds WeasyPrint as a PyInstaller onedir bundle into $Destination.

      Why build rather than download: upstream publishes a onefile executable,
      and a onefile self-extracts into %TEMP% on every launch. Measured on a
      windows-latest runner, a render takes 1.5-1.8 s from the onefile and
      0.4 s from the onedir: the extraction is what the difference is.

      What makes the build reproducible, since it is a build of a third-party
      tool and not a download of its output:
        - every wheel is pinned by URL and SHA-256 in components.json;
        - PyInstaller finds the GTK DLLs through ctypes.util.find_library, a
          PATH scan, so the DLLs are NOT taken from the runner: the MSYS2
          packages are downloaded at their pinned SHA-256 and unpacked, so the
          same bytes are bundled whatever the machine has installed;
        - the Pango closure that PyInstaller does not collect by itself (it
          collects only the libraries the weasyprint hook names) is copied.
    #>
    Step "Building the WeasyPrint $WeasyPrintVersion onedir bundle"

    $Weasy = $Components.weasyprint
    if (-not $Weasy.PSObject.Properties['build']) {
        throw 'components.json has no weasyprint.build section'
    }
    $Build = $Weasy.build

    # --- The build's own Python, in a throwaway virtual environment ----------
    $Py = Find-Interpreter $PythonExe
    $Venv = Join-Path $WorkDir 'weasyprint-venv'
    New-CleanDirectory $Venv
    & $Py -m venv $Venv
    if ($LASTEXITCODE -ne 0) {
        throw "$Py -m venv exited with code $LASTEXITCODE"
    }
    $VenvPy = Join-Path $Venv 'Scripts\python.exe'
    Assert-File $VenvPy

    # --- The wheels, pinned by hash -----------------------------------------
    # Downloaded through pip (which knows the platform tags) and then verified
    # against the pins, the way Get-PinnedFile verifies a component archive.
    $WheelDir = Join-Path $WorkDir 'weasyprint-wheels'
    New-CleanDirectory $WheelDir
    $Pins = @{}
    foreach ($pin in $Build.wheels) {
        $Pins[$pin.file] = $pin.sha256
    }
    $Wanted = @($Build.wheels | ForEach-Object { "$($_.name)==$($_.version)" })
    Write-Host "    resolving $($Wanted.Count) pinned wheels for win_amd64 / cp$PyTag"
    & $VenvPy -m pip download --quiet --dest $WheelDir --only-binary=:all: `
        --platform win_amd64 --python-version $script:BuildPythonMM --implementation cp --abi "cp$PyTag" `
        --no-cache-dir @Wanted
    if ($LASTEXITCODE -ne 0) {
        throw "pip download of the pinned wheels exited with code $LASTEXITCODE"
    }
    $Downloaded = @(Get-ChildItem -LiteralPath $WheelDir -File -Filter '*.whl')
    foreach ($wheel in $Downloaded) {
        if (-not $Pins.ContainsKey($wheel.Name)) {
            throw "pip downloaded $($wheel.Name), which components.json does not pin"
        }
        $actual = Get-Sha256 $wheel.FullName
        if ($actual -ne $Pins[$wheel.Name]) {
            throw "SHA-256 mismatch for $($wheel.Name)`n  expected $($Pins[$wheel.Name])`n  actual   $actual"
        }
    }
    $Missing = @($Pins.Keys | Where-Object { $Downloaded.Name -notcontains $_ })
    if ($Missing.Count -gt 0) {
        throw "pip did not download the pinned wheel(s): $($Missing -join ', ')"
    }
    Write-Host "    $($Downloaded.Count) wheels verified against their pins"

    & $VenvPy -m pip install --quiet --no-index --find-links $WheelDir @Wanted
    if ($LASTEXITCODE -ne 0) {
        throw "pip install of the pinned wheels exited with code $LASTEXITCODE"
    }

    # The licence files of the component. components.json names them relative
    # to the unpacked weasyprint wheel, which is not the package tree: the
    # wheel is unpacked into the work directory and the caller's licence loop
    # reads license_files from there, at the same relative path (so that this
    # entry means what it means for the downloaded components).
    $WheelRoot = Join-Path $WorkDir 'weasyprint-wheel'
    New-CleanDirectory $WheelRoot
    $WeasyPin = $Build.wheels | Where-Object { $_.name -eq 'weasyprint' }
    if (-not $WeasyPin) {
        throw 'components.json pins no weasyprint wheel'
    }
    $WeasyWheel = Join-Path $WheelDir $WeasyPin.file
    Assert-File $WeasyWheel
    Expand-Zip $WeasyWheel $WheelRoot
    foreach ($rel in $Weasy.license_files) {
        Assert-File (Join-Path $WheelRoot $rel)
    }
    $script:WeasyprintLicenseRoot = $WheelRoot

    # --- The GTK DLLs, pinned by version too --------------------------------
    # PyInstaller leaves these to ctypes.util.find_library, which scans the
    # PATH: the bundle would otherwise carry whatever GTK the machine happens
    # to have, and a machine without GTK would produce a broken bundle.
    $Mingw = Join-Path $WorkDir 'msys2-mingw64'
    New-CleanDirectory $Mingw
    foreach ($pkg in $Build.msys2.packages) {
        $url = "$($Build.msys2.repository)/$($pkg.file)"
        $archive = Get-PinnedFile $url $pkg.sha256 "msys2-$($pkg.name)-$($pkg.version).pkg.tar.zst"
        Expand-Package $archive $Mingw
    }
    $MingwBin = Join-Path $Mingw 'mingw64\bin'
    if (-not (Test-Path -LiteralPath $MingwBin)) {
        throw "The MSYS2 packages unpacked to no $MingwBin"
    }
    # ctypes.util.find_library, used by the weasyprint hook, looks the DLLs up
    # on the PATH only: prepend the unpacked package so PyInstaller sees them.
    $SavedPath = $env:PATH
    $env:PATH = "$MingwBin;$SavedPath"

    try {
        # --- PyInstaller ----------------------------------------------------
        # An entry point rather than upstream's sed of weasyprint/__main__.py:
        # the two relative imports of that file are absolute in the wheel, and
        # a three-line module needs no patching of a third-party file.
        $Entry = Join-Path $WorkDir 'weasyprint-entry.py'
        $EntrySource = @'
"""Entry point of the WeasyPrint bundled by md2pdf (built by build.ps1)."""

import sys

from weasyprint.__main__ import main

sys.exit(main() or 0)
'@
        [System.IO.File]::WriteAllText($Entry, $EntrySource.Replace("`r`n", "`n"), [System.Text.UTF8Encoding]::new($false))
        $DistDir = Join-Path $WorkDir 'weasyprint-dist'
        $PyInstWork = Join-Path $WorkDir 'weasyprint-pyinstaller'
        New-CleanDirectory $DistDir
        New-CleanDirectory $PyInstWork
        Write-Host '    running PyInstaller'
        & $VenvPy -m PyInstaller $Entry -n weasyprint -D --noconfirm `
            --distpath $DistDir --workpath $PyInstWork --specpath $PyInstWork
        if ($LASTEXITCODE -ne 0) {
            throw "PyInstaller exited with code $LASTEXITCODE"
        }
    } finally {
        $env:PATH = $SavedPath
    }

    $Built = Join-Path $DistDir 'weasyprint'
    $BuiltExe = Join-Path $Built 'weasyprint.exe'
    Assert-File $BuiltExe

    # --- The Pango closure the hook does not collect ------------------------
    # The weasyprint hook names pango, harfbuzz, gobject, fontconfig and the
    # harfbuzz subset; the libraries those depend on (glib, fribidi, pcre2,
    # freetype's own dependencies, ...) are found by the PATH scan above. They
    # are listed here so that the bundle does not depend on which of them the
    # scan happened to find: each of these is referenced by one of the
    # collected DLLs, and a missing one makes weasyprint fail to start.
    $NativeLibraries = @(
        'libbrotlicommon.dll', 'libbrotlidec.dll', 'libbz2-1.dll', 'libdatrie-1.dll',
        'libexpat-1.dll', 'libffi-8.dll', 'libfontconfig-1.dll', 'libfreetype-6.dll',
        'libfribidi-0.dll', 'libgcc_s_seh-1.dll', 'libgio-2.0-0.dll', 'libglib-2.0-0.dll',
        'libgmodule-2.0-0.dll', 'libgobject-2.0-0.dll', 'libgraphite2.dll',
        'libharfbuzz-0.dll', 'libharfbuzz-subset-0.dll', 'libiconv-2.dll', 'libintl-8.dll',
        'libpango-1.0-0.dll', 'libpangoft2-1.0-0.dll', 'libpcre2-8-0.dll', 'libpng16-16.dll',
        'libstdc++-6.dll', 'libthai-0.dll', 'libwinpthread-1.dll', 'zlib1.dll'
    )
    # PyInstaller puts the collected DLLs in _internal when it makes a onedir
    # bundle; a newer or older layout would put them beside the executable.
    $Internal = Join-Path $Built '_internal'
    $LibDir = if (Test-Path -LiteralPath $Internal) { $Internal } else { $Built }
    $Copied = 0
    $Unprovided = [System.Collections.Generic.List[string]]::new()
    foreach ($name in $NativeLibraries) {
        if (Save-NativeLibrary (Join-Path $MingwBin $name) (Join-Path $LibDir $name)) {
            $Copied++
        } else {
            $Unprovided.Add($name)
        }
    }
    # Fatal, not skipped: a DLL listed here and absent from the pinned
    # packages means the pins no longer cover what the build copies, and the
    # bundle would fail to start on a machine without GTK. That is how an
    # incomplete set of pins is caught, here, rather than at the customer's.
    if ($Unprovided.Count -gt 0) {
        throw ("The pinned MSYS2 packages provide no $($Unprovided -join ', '): " +
               'components.json weasyprint.build.msys2 is missing a package.')
    }
    Write-Host "    $Copied native libraries copied from the pinned MSYS2 packages"

    # --- Move the bundle into the package tree ------------------------------
    # The children of the built directory, enumerated rather than copied with
    # a wildcard: -LiteralPath does not glob, so "<dir>\*" would be looked up
    # as a file name.
    New-CleanDirectory $Destination
    Get-ChildItem -LiteralPath $Built -Force |
        Copy-Item -Destination $Destination -Recurse -Force
    $BundleExe = Join-Path $Destination 'weasyprint.exe'
    Assert-File $BundleExe
    $Bytes = (Get-ChildItem -LiteralPath $Destination -Recurse -File | Measure-Object -Property Length -Sum).Sum
    $Files = @(Get-ChildItem -LiteralPath $Destination -Recurse -File)
    Write-Host ("    {0} files, {1:N1} MB" -f $Files.Count, ($Bytes / 1MB))
}

# --- Version and pins --------------------------------------------------------

Step 'Reading the version and the pins'
$CliPath = Join-Path $RepoRoot 'src\md2pdf\cli.py'
$CliText = [System.IO.File]::ReadAllText($CliPath)
$Version = Get-PythonConstant $CliText '__version__'
$WeasyPrintVersion = Get-PythonConstant $CliText 'WEASYPRINT_VERSION'
Write-Host "    md2pdf $Version, WeasyPrint $WeasyPrintVersion"

$Components = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'components.json') -Raw | ConvertFrom-Json
foreach ($name in 'python', 'weasyprint', 'pandoc', 'graphviz', 'dejavu-fonts', 'fonttools', 'pillow') {
    if (-not $Components.PSObject.Properties[$name]) {
        throw "components.json has no '$name' entry"
    }
}
if ($Components.weasyprint.version -ne $WeasyPrintVersion) {
    throw "components.json pins WeasyPrint $($Components.weasyprint.version), cli.py expects $WeasyPrintVersion"
}
$PyVersion = [version] $Components.python.version
$PyTag = "$($PyVersion.Major)$($PyVersion.Minor)"            # 312
if ($Components.pillow.url -notmatch "-cp$PyTag-cp$PyTag-win_amd64\.whl$") {
    throw "The Pillow wheel must be cp$PyTag-win_amd64 to match Python $($Components.python.version)"
}

# The interpreter that builds the WeasyPrint bundle, from the pins so that
# Find-Interpreter can refuse one of another major.minor. Two forms: the full
# version as pinned, and its major.minor, which is what an interpreter reports
# and what pip's --python-version expects.
$script:BuildPython = [string] $Components.weasyprint.build.python
if ($script:BuildPython -notmatch '^(\d+)\.(\d+)(\.\d+)?$') {
    throw "weasyprint.build.python is not X.Y or X.Y.Z: $($script:BuildPython)"
}
$script:BuildPythonMM = "$($Matches[1]).$($Matches[2])"
if ($script:BuildPythonMM -ne [string] $Components.python.version.Substring(0, $script:BuildPythonMM.Length)) {
    throw "weasyprint.build.python is $($script:BuildPython) but the embedded Python is $($Components.python.version): the wheels of one cannot be used by the other"
}
if ($Components.weasyprint.build.pyinstaller -notmatch '^\d+\.\d+\.\d+$') {
    throw "components.json pins no weasyprint.build.pyinstaller version"
}

# --- Downloads ---------------------------------------------------------------

Step "Downloading the components into $CacheDir"
New-Item -ItemType Directory -Path $CacheDir -Force | Out-Null
$Files = @{}
foreach ($prop in $Components.PSObject.Properties) {
    $c = $prop.Value
    # weasyprint is built, not downloaded: its archives are the wheels and the
    # MSYS2 packages of its build section, fetched by Build-WeasyprintOnedir.
    if ($prop.Name -eq 'weasyprint') {
        continue
    }
    $leaf = [System.IO.Path]::GetFileName(([uri] $c.url).AbsolutePath)
    $Files[$prop.Name] = Get-PinnedFile $c.url $c.sha256 "$($prop.Name)-$($c.version)-$leaf"
}
# A component that is a bare file, or an archive with no licence inside it,
# pins its licence by URL instead (graphviz, noto-emoji). Fetch each here so
# the licence loop below needs to know no component by name.
$PinnedLicenses = @{}
foreach ($prop in $Components.PSObject.Properties) {
    $c = $prop.Value
    if ($c.PSObject.Properties['license_url']) {
        $PinnedLicenses[$prop.Name] = Get-PinnedFile $c.license_url $c.license_sha256 `
            "$($prop.Name)-$($c.version)-LICENSE"
    }
}

# --- Package tree ------------------------------------------------------------

Step "Assembling $Bundle"
New-CleanDirectory $WorkDir
New-CleanDirectory $StageDir
New-Item -ItemType Directory -Path $Bundle | Out-Null

# Launcher, md2pdf itself (a copy of the checked-out cli.py, verified by hash)
# and its documents.
Copy-File (Join-Path $PSScriptRoot 'md2pdf.cmd') (Join-Path $Bundle 'md2pdf.cmd')
# The Explorer menu's command, in a subdirectory: the directory of md2pdf.cmd
# goes on the PATH and must hold that one program only.
New-Item -ItemType Directory -Path (Join-Path $Bundle 'explorer') | Out-Null
Copy-File (Join-Path $PSScriptRoot 'explorer\convert.cmd') (Join-Path $Bundle 'explorer\convert.cmd')
Copy-File $CliPath (Join-Path $Bundle 'md2pdf.py')
if ((Get-Sha256 $CliPath) -ne (Get-Sha256 (Join-Path $Bundle 'md2pdf.py'))) {
    throw 'md2pdf.py differs from src/md2pdf/cli.py'
}
foreach ($doc in 'README.md', 'CHANGELOG.md', 'LICENSE', 'LICENSE-docs') {
    Copy-File (Join-Path $RepoRoot $doc) (Join-Path $Bundle $doc)
}

# python\: the embeddable distribution, as published (no top-level directory).
$PythonDir = Join-Path $Bundle 'python'
Expand-Zip $Files['python'] $PythonDir
$EmbeddedPython = Join-Path $PythonDir 'python.exe'
Assert-File $EmbeddedPython

# weasyprint\: built here, as a PyInstaller onedir bundle.
#
# Upstream publishes only a onefile executable (one file, self-extracting:
# every launch unpacks ~29 MiB into %TEMP% and deletes it afterwards, which a
# conversion pays before any work starts). A onedir bundle unpacks nothing, so
# the render starts at once: measured at 1.5-1.8 s per render for the onefile
# against 0.4 s for the onedir (docs/pdfs/windows-perf measurements).
#
# We therefore build it: the wheels are pinned in components.json, PyInstaller
# resolves the Python DLLs itself, and the GTK/Pango DLLs of MSYS2's mingw64
# are bundled by hand because PyInstaller cannot find those.
$WeasyExe = Join-Path $Bundle 'weasyprint\weasyprint.exe'
Build-WeasyprintOnedir (Join-Path $Bundle 'weasyprint')

# pandoc\: pandoc.exe only (the archive also holds the manual).
$PandocRoot = Expand-Component $Files['pandoc'] 'pandoc'
Copy-File (Join-Path $PandocRoot 'pandoc.exe') (Join-Path $Bundle 'pandoc\pandoc.exe')

# graphviz\: bin\ (programs, DLLs, plugin configuration config8) and share\;
# include\ and lib\ only serve to build against Graphviz.
$GraphvizRoot = Expand-Component $Files['graphviz'] 'graphviz'
Assert-File (Join-Path $GraphvizRoot 'bin\dot.exe')
Assert-File (Join-Path $GraphvizRoot 'bin\config8')
$GraphvizDir = Join-Path $Bundle 'graphviz'
New-Item -ItemType Directory -Path $GraphvizDir | Out-Null
foreach ($sub in 'bin', 'share') {
    Copy-Item -LiteralPath (Join-Path $GraphvizRoot $sub) -Destination $GraphvizDir -Recurse
}
Assert-File (Join-Path $GraphvizDir 'bin\dot.exe')

# python\Lib\site-packages: the two wheels, unzipped, then made visible to the
# embeddable Python, which ignores PYTHONPATH and reads only its ._pth file.
$SitePackages = Join-Path $PythonDir 'Lib\site-packages'
Expand-Zip $Files['fonttools'] $SitePackages
Expand-Zip $Files['pillow'] $SitePackages
Get-ChildItem -LiteralPath $SitePackages -Directory -Filter '*.data' |
    Remove-Item -Recurse -Force                                # man pages only
$PthFile = Join-Path $PythonDir "python$PyTag._pth"
Assert-File $PthFile
$PthLines = [System.Collections.Generic.List[string]]::new()
$PthLines.AddRange([System.IO.File]::ReadAllLines($PthFile))
$Dot = $PthLines.IndexOf('.')
if ($Dot -lt 0) {
    throw "Unexpected content in $PthFile (no '.' line)"
}
if (-not $PthLines.Contains('Lib\site-packages')) {
    $PthLines.Insert($Dot + 1, 'Lib\site-packages')
}
[System.IO.File]::WriteAllLines($PthFile, $PthLines.ToArray())

# fonts\: DejaVu Sans and Sans Mono, regular, bold, oblique, bold-oblique.
$FontsRoot = Expand-Component $Files['dejavu-fonts'] 'dejavu-fonts'
foreach ($font in $FontFiles) {
    Copy-File (Join-Path $FontsRoot "ttf\$font") (Join-Path $Bundle "fonts\$font")
}
# The colour emoji font, a bare .ttf rather than an archive. It is what makes
# a document render the same here as on Linux; the MSI leaves it optional, and
# md2pdf falls back to the system font when it is not there.
Copy-File $Files['noto-emoji'] (Join-Path $Bundle 'fonts\NotoColorEmoji.ttf')

# licenses\: the committed files of packaging\windows\licenses (index,
# THIRD-PARTY.txt, standard licence texts), then one file per component.
$LicensesDir = Join-Path $Bundle 'licenses'
New-Item -ItemType Directory -Path $LicensesDir | Out-Null
$Committed = @(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'licenses') -File -Filter '*.txt')
foreach ($file in $Committed) {
    if ($Components.PSObject.Properties[$file.BaseName]) {
        throw "licenses\$($file.Name) would be overwritten by the licence of component $($file.BaseName)"
    }
    Copy-File $file.FullName (Join-Path $LicensesDir $file.Name)
}
Assert-File (Join-Path $LicensesDir 'THIRD-PARTY.txt')
$LicenseRoots = @{
    'python'       = $PythonDir
    # The built bundle has no licence file of its own: the licenses come out
    # of the unpacked weasyprint wheel, whose paths license_files names.
    'weasyprint'   = $script:WeasyprintLicenseRoot
    'pandoc'       = $PandocRoot
    'dejavu-fonts' = $FontsRoot
    'fonttools'    = $SitePackages
    'pillow'       = $SitePackages
}
foreach ($prop in $Components.PSObject.Properties) {
    $name = $prop.Name
    $dest = Join-Path $LicensesDir "$name.txt"
    if ($PinnedLicenses.ContainsKey($name)) {
        Write-LicenseFile $dest @($PinnedLicenses[$name])
    } else {
        $sources = @($prop.Value.license_files | ForEach-Object { Join-Path $LicenseRoots[$name] $_ })
        if ($sources.Count -eq 0) {
            throw "components.json gives no license_files for $name"
        }
        Write-LicenseFile $dest $sources
    }
}

# VERSIONS.txt: name, version and source of each component, md2pdf first.
# A component that is built rather than downloaded has no archive url: its
# source field says where its sources come from.
$Versions = [System.Collections.Generic.List[string]]::new()
$Versions.Add(('{0,-14} {1,-10} {2}' -f 'md2pdf', $Version, 'https://github.com/rcoscali/md2pdf'))
foreach ($prop in $Components.PSObject.Properties) {
    $source = if ($prop.Value.PSObject.Properties['url']) { $prop.Value.url } else { $prop.Value.source }
    $Versions.Add(('{0,-14} {1,-10} {2}' -f $prop.Name, $prop.Value.version, $source))
}
[System.IO.File]::WriteAllLines((Join-Path $Bundle 'VERSIONS.txt'), $Versions.ToArray())

# --- Checks ------------------------------------------------------------------

Step 'Checking the embedded WeasyPrint'
$WeasyOutput = (& $WeasyExe --version | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    throw "weasyprint.exe --version exited with code $LASTEXITCODE"
}
Write-Host "    $WeasyOutput"
if ($WeasyOutput -notmatch "(^|\s)$([regex]::Escape($WeasyPrintVersion))(\s|$)") {
    throw "The embedded WeasyPrint reports '$WeasyOutput', expected version $WeasyPrintVersion"
}

Step 'Checking the embedded Python'
# No double quotes in the code: their escaping differs between PowerShell versions.
# -B: the imports must not leave __pycache__ directories in the stage.
& $EmbeddedPython -B -c 'import fontTools.ttLib, PIL.Image; print(fontTools.version, PIL.__version__)'
if ($LASTEXITCODE -ne 0) {
    throw "The embedded Python cannot import fontTools and PIL (exit code $LASTEXITCODE)"
}

Remove-Item -LiteralPath $WorkDir -Recurse -Force

# --- Zip ---------------------------------------------------------------------

$ZipPath = Join-Path $OutDir "md2pdf-$Version-windows-x64.zip"
Step "Creating $ZipPath"
if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
# includeBaseDirectory: every entry starts with md2pdf/.
[System.IO.Compression.ZipFile]::CreateFromDirectory(
    $Bundle, $ZipPath, [System.IO.Compression.CompressionLevel]::Optimal, $true)
$Zip = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
try {
    $Names = @($Zip.Entries | ForEach-Object { $_.FullName })
} finally {
    $Zip.Dispose()
}
$Outside = @($Names | Where-Object { -not $_.StartsWith('md2pdf/') })
if ($Outside.Count -gt 0) {
    throw "Zip entries outside md2pdf/: $($Outside -join ', ')"
}
if ($Names -notcontains 'md2pdf/md2pdf.cmd') {
    throw 'The zip has no md2pdf/md2pdf.cmd'
}
if ($Names -notcontains 'md2pdf/explorer/convert.cmd') {
    throw 'The zip has no md2pdf/explorer/convert.cmd'
}

# --- MSI ---------------------------------------------------------------------

# WiX, a .NET tool, and its UI extension, both pinned. smoke-test.ps1 builds a
# second MSI with the same arguments (keep both in step).
$WixVersion = '5.0.2'
$WixUiExtension = "WixToolset.UI.wixext/$WixVersion"
$MsiPath = Join-Path $OutDir "md2pdf-$Version-windows-x64.msi"
$MsiWorkDir = Join-Path $OutDir 'msi'

function Get-Wix {
    # Returns the path of wix.exe at $WixVersion, installing it as a global
    # .NET tool if absent, with the UI extension in the global WiX cache.
    $toolsDir = Join-Path $env:USERPROFILE '.dotnet\tools'
    if (($env:PATH -split ';') -notcontains $toolsDir) {
        $env:PATH = "$toolsDir;$env:PATH"
    }
    $cmd = Get-Command wix -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) {
        Write-Host "    dotnet tool install --global wix --version $WixVersion"
        & dotnet tool install --global wix --version $WixVersion | Out-Host
        if ($LASTEXITCODE -ne 0) {
            throw "dotnet tool install wix $WixVersion exited with code $LASTEXITCODE"
        }
        $cmd = Get-Command wix -CommandType Application -ErrorAction Stop | Select-Object -First 1
    }
    $wix = $cmd.Source
    $actual = (& $wix --version | Out-String).Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "$wix --version exited with code $LASTEXITCODE"
    }
    # wix --version prints e.g. 5.0.2+aa65968c.
    if ($actual -notmatch "^$([regex]::Escape($WixVersion))(\+|$)") {
        throw "$wix is WiX $actual, $WixVersion is required (dotnet tool update --global wix --version $WixVersion)"
    }
    Write-Host "    WiX $actual ($wix)"
    # With no extension cached yet, WiX 5.0.2 makes `extension list` fail
    # (exit code 2 on a fresh runner): a failure means "nothing cached", and
    # the add below is the step that must succeed.
    $cached = (& $wix extension list --global 2>$null | Out-String)
    if ($LASTEXITCODE -ne 0) {
        $cached = ''
    }
    if ($cached -notmatch "(?m)^\s*$([regex]::Escape(($WixUiExtension -replace '/', ' ')))\s*$") {
        & $wix extension add --global $WixUiExtension | Out-Host
        if ($LASTEXITCODE -ne 0) {
            throw "wix extension add $WixUiExtension exited with code $LASTEXITCODE"
        }
    }
    return $wix
}

function ConvertTo-Rtf([string] $Source, [string] $Destination) {
    # Plain UTF-8 text to RTF, the format of the licence shown by the WiX
    # dialogs: one paragraph per line, non-ASCII characters as \uN escapes.
    $text = [System.IO.File]::ReadAllText($Source, [System.Text.Encoding]::UTF8)
    $sb = [System.Text.StringBuilder]::new()
    [void] $sb.Append("{\rtf1\ansi\ansicpg1252\deff0\uc1{\fonttbl{\f0\fswiss Tahoma;}}`r`n\viewkind4\pard\f0\fs16 ")
    foreach ($ch in $text.Replace("`r`n", "`n").ToCharArray()) {
        $code = [int] $ch
        if ($ch -eq "`n") {
            [void] $sb.Append("\par`r`n")
        } elseif ($ch -eq '\' -or $ch -eq '{' -or $ch -eq '}') {
            [void] $sb.Append('\').Append($ch)
        } elseif ($code -gt 126) {
            # \uN takes a signed 16-bit number; '?' is the fallback for
            # readers without Unicode.
            $signed = if ($code -gt 32767) { $code - 65536 } else { $code }
            [void] $sb.Append("\u${signed}?")
        } elseif ($code -ge 32 -or $ch -eq "`t") {
            [void] $sb.Append($ch)
        }
    }
    [void] $sb.Append("}`r`n")
    [System.IO.File]::WriteAllText($Destination, $sb.ToString(), [System.Text.Encoding]::ASCII)
}

if ($SkipMsi) {
    Step 'Skipping the MSI (-SkipMsi)'
} else {
    Step "Building $MsiPath with WiX $WixVersion"
    $Wix = Get-Wix
    New-CleanDirectory $MsiWorkDir
    $LicenseRtf = Join-Path $MsiWorkDir 'License.rtf'
    ConvertTo-Rtf (Join-Path $Bundle 'LICENSE') $LicenseRtf
    if (Test-Path -LiteralPath $MsiPath) {
        Remove-Item -LiteralPath $MsiPath -Force
    }
    # -wx8600..8602: a Files harvest that finds nothing, misses its directory
    # or meets a file twice fails the build instead of warning.
    & $Wix build (Join-Path $PSScriptRoot 'md2pdf.wxs') `
        -arch x64 `
        -culture en-US `
        -ext $WixUiExtension `
        -d "Version=$Version" `
        -d "LicenseRtf=$LicenseRtf" `
        -bindpath "Stage=$Bundle" `
        -intermediatefolder (Join-Path $MsiWorkDir 'obj') `
        -pdb (Join-Path $MsiWorkDir 'md2pdf.wixpdb') `
        -wx8600 -wx8601 -wx8602 `
        -o $MsiPath
    if ($LASTEXITCODE -ne 0) {
        throw "wix build exited with code $LASTEXITCODE"
    }
    Assert-File $MsiPath

    # wix build (v5) runs no ICE; wix msi validate runs the standard set
    # (darice.cub) and fails on any ICE error.
    Step "Validating $MsiPath (ICE)"
    New-Item -ItemType Directory -Path (Join-Path $MsiWorkDir 'validate') -Force | Out-Null
    & $Wix msi validate `
        -pdb (Join-Path $MsiWorkDir 'md2pdf.wixpdb') `
        -intermediateFolder (Join-Path $MsiWorkDir 'validate') `
        $MsiPath
    if ($LASTEXITCODE -ne 0) {
        throw "wix msi validate exited with code $LASTEXITCODE"
    }
    $StageCount = @(Get-ChildItem -LiteralPath $Bundle -Recurse -File -Force).Count
    Write-Host ("    {0:N1} MB, from the {1} files of the package tree" -f `
        ((Get-Item -LiteralPath $MsiPath).Length / 1MB), $StageCount)
}

Step 'Done'
Write-Host "    $ZipPath"
if (-not $SkipMsi) {
    Write-Host "    $MsiPath"
}
