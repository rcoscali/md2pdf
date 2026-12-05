#Requires -Version 7.0
<#
.SYNOPSIS
Builds the self-contained Windows x64 package of md2pdf.

.DESCRIPTION
Downloads every component pinned in components.json (each checked against
its SHA-256), assembles the package tree in <OutDir>\stage\md2pdf and zips
it as <OutDir>\md2pdf-X.Y.Z-windows-x64.zip, X.Y.Z being __version__ of
src/md2pdf/cli.py. Downloads are kept in the cache directory and reused when
their checksum still matches. Exits with a non-zero code on any failure.

.PARAMETER OutDir
Output directory (created if missing). Default: dist.

.PARAMETER CacheDir
Download cache. Default: <OutDir>\downloads.

.PARAMETER SkipMsi
Do not build the MSI.

.EXAMPLE
pwsh packaging/windows/build.ps1 -OutDir dist -SkipMsi
#>
[CmdletBinding()]
param(
    [string] $OutDir = 'dist',
    [string] $CacheDir = '',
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

# --- Downloads ---------------------------------------------------------------

Step "Downloading the components into $CacheDir"
New-Item -ItemType Directory -Path $CacheDir -Force | Out-Null
$Files = @{}
foreach ($prop in $Components.PSObject.Properties) {
    $c = $prop.Value
    $leaf = [System.IO.Path]::GetFileName(([uri] $c.url).AbsolutePath)
    $Files[$prop.Name] = Get-PinnedFile $c.url $c.sha256 "$($prop.Name)-$($c.version)-$leaf"
}
$GraphvizLicense = Get-PinnedFile $Components.graphviz.license_url $Components.graphviz.license_sha256 `
    "graphviz-$($Components.graphviz.version)-LICENSE"

# --- Package tree ------------------------------------------------------------

Step "Assembling $Bundle"
New-CleanDirectory $WorkDir
New-CleanDirectory $StageDir
New-Item -ItemType Directory -Path $Bundle | Out-Null

# Launcher, md2pdf itself (byte-for-byte copy of cli.py) and its documents.
Copy-File (Join-Path $PSScriptRoot 'md2pdf.cmd') (Join-Path $Bundle 'md2pdf.cmd')
Copy-File $CliPath (Join-Path $Bundle 'md2pdf.py')
if ((Get-Sha256 $CliPath) -ne (Get-Sha256 (Join-Path $Bundle 'md2pdf.py'))) {
    throw 'md2pdf.py differs from src/md2pdf/cli.py'
}
foreach ($doc in 'README.md', 'CHANGELOG.md', 'LICENSE') {
    Copy-File (Join-Path $RepoRoot $doc) (Join-Path $Bundle $doc)
}

# python\: the embeddable distribution, as published (no top-level directory).
$PythonDir = Join-Path $Bundle 'python'
Expand-Zip $Files['python'] $PythonDir
$PythonExe = Join-Path $PythonDir 'python.exe'
Assert-File $PythonExe

# weasyprint\: the executable is dist\weasyprint.exe in the archive.
$WeasyRoot = Expand-Component $Files['weasyprint'] 'weasyprint'
$WeasyExe = Join-Path $Bundle 'weasyprint\weasyprint.exe'
Copy-File (Join-Path $WeasyRoot 'dist\weasyprint.exe') $WeasyExe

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
    'weasyprint'   = $WeasyRoot
    'pandoc'       = $PandocRoot
    'dejavu-fonts' = $FontsRoot
    'fonttools'    = $SitePackages
    'pillow'       = $SitePackages
}
foreach ($prop in $Components.PSObject.Properties) {
    $name = $prop.Name
    $dest = Join-Path $LicensesDir "$name.txt"
    if ($name -eq 'graphviz') {
        Write-LicenseFile $dest @($GraphvizLicense)
    } else {
        $sources = @($prop.Value.license_files | ForEach-Object { Join-Path $LicenseRoots[$name] $_ })
        if ($sources.Count -eq 0) {
            throw "components.json gives no license_files for $name"
        }
        Write-LicenseFile $dest $sources
    }
}

# VERSIONS.txt: name, version and source of each component, md2pdf first.
$Versions = [System.Collections.Generic.List[string]]::new()
$Versions.Add(('{0,-14} {1,-10} {2}' -f 'md2pdf', $Version, 'https://github.com/rcoscali/md2pdf'))
foreach ($prop in $Components.PSObject.Properties) {
    $Versions.Add(('{0,-14} {1,-10} {2}' -f $prop.Name, $prop.Value.version, $prop.Value.url))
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
& $PythonExe -c 'import fontTools.ttLib, PIL.Image; print(fontTools.version, PIL.__version__)'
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

# --- MSI ---------------------------------------------------------------------

if (-not $SkipMsi) {
    Write-Warning 'This build.ps1 does not build the MSI yet; pass -SkipMsi to build the zip only.'
}

Step 'Done'
Write-Host "    $ZipPath"
