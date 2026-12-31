#Requires -Version 7.0
<#
.SYNOPSIS
Smoke test of the Windows x64 package of md2pdf: the zip and the MSI.

.DESCRIPTION
Uses what build.ps1 left in the dist directory (md2pdf-X.Y.Z-windows-x64.zip,
md2pdf-X.Y.Z-windows-x64.msi, stage\md2pdf, msi\License.rtf). Scenarios:

  1. zip unpacked under a directory with spaces and an accent;
  2. per-user MSI installation, then uninstallation;
  3. per-machine MSI installation (ALLUSERS=1), then uninstallation;
  4. upgrade from an older MSI (-PreviousMsi, or the same MSI rebuilt with
     the patch number incremented) and refused downgrade;
  5. the PATH entries the MSI adds expose md2pdf only.

Scenarios 2 to 4 also check the Explorer menu the MSI adds to .md and
.markdown files: its registry entries in the hive of the scope, the options
variable, the marker of a declined menu, what an upgrade keeps of them, and
that nothing of it is left after the uninstallation. The command the registry
holds is run as Explorer runs it, started directly with the path of a file in
place of %1.

Every md2pdf run but one is a cmd.exe child process whose PATH is Windows'
own directories plus the package directory, without PYTHONHOME or
PYTHONPATH, started from another working directory, with the launcher quoted
("md2pdf" ...) so that it is resolved through PATH. The exception checks
$LASTEXITCODE: it runs md2pdf.cmd by its full path from this PowerShell
session, with the same PATH, from another working directory.

Prints one 'ok' or 'FAILED' line per check. Exit code 0 only if every check
passes. Needs administrator rights (per-machine scenario) and, without
-PreviousMsi, WiX (as installed by build.ps1).

.PARAMETER Dist
The output directory of build.ps1.

.PARAMETER PreviousMsi
An MSI of an older version of md2pdf, to test the upgrade from it.

.EXAMPLE
pwsh packaging/windows/smoke-test.ps1 -Dist dist
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Dist,
    [string] $PreviousMsi = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Native commands report failure through their exit code, checked after each.
$PSNativeCommandUseErrorActionPreference = $false
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class Md2pdfSmoke
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern uint GetLongPathNameW(string shortPath, StringBuilder longPath, uint size);

    [DllImport("msi.dll", CharSet = CharSet.Unicode)]
    private static extern uint MsiEnumRelatedProductsW(string upgradeCode, uint reserved, uint index, StringBuilder productCode);

    [DllImport("msi.dll", CharSet = CharSet.Unicode)]
    private static extern uint MsiGetProductInfoW(string product, string property, StringBuilder value, ref uint size);

    // The long form of an existing path (no 8.3 names); the path unchanged otherwise.
    public static string LongPath(string path)
    {
        var buffer = new StringBuilder(32768);
        uint length = GetLongPathNameW(path, buffer, (uint)buffer.Capacity);
        return (length > 0 && length < buffer.Capacity) ? buffer.ToString() : path;
    }

    // Product codes of the installed products with this upgrade code
    // (per-machine, and per-user for the current user).
    public static string[] RelatedProducts(string upgradeCode)
    {
        var found = new List<string>();
        for (uint index = 0; ; index++)
        {
            var code = new StringBuilder(39);
            if (MsiEnumRelatedProductsW(upgradeCode, 0, index, code) != 0)
            {
                break;   // ERROR_NO_MORE_ITEMS, or an error: nothing more to list
            }
            found.Add(code.ToString());
        }
        return found.ToArray();
    }

    // An installed product's property (VersionString, AssignmentType...), or null.
    public static string ProductInfo(string productCode, string property)
    {
        uint size = 1024;
        var value = new StringBuilder((int)size);
        return MsiGetProductInfoW(productCode, property, value, ref size) == 0 ? value.ToString() : null;
    }
}
'@

$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).ProviderPath
$Dist = (Resolve-Path -LiteralPath $Dist).ProviderPath
$Example = Join-Path $RepoRoot 'example\example.md'
$WindowsPath = "$env:SystemRoot\System32;$env:SystemRoot"
$UserInstallDir = Join-Path $env:LOCALAPPDATA 'Programs\md2pdf'
$MachineInstallDir = Join-Path $env:ProgramFiles 'md2pdf'
$Work = Join-Path ([System.IO.Path]::GetTempPath()) 'md2pdf-smoke'
$LogDir = Join-Path $Work 'logs'
# The workflows keep the msiexec logs of a failed run: they say where to write them.
if ($env:MD2PDF_SMOKE_LOGS) {
    $LogDir = $env:MD2PDF_SMOKE_LOGS
}
# No command of this test may hang the job: each one is killed after this long.
$CommandTimeoutSeconds = 300
$MsiexecTimeoutSeconds = 600
$Tools = 'python', 'pandoc', 'dot', 'weasyprint'
# The Explorer menu: its verb on each extension, the marker of a declined
# menu, and the variable that holds its options (all as in md2pdf.wxs).
$MenuVerbKeys = 'Software\Classes\SystemFileAssociations\.md\shell\md2pdf',
                'Software\Classes\SystemFileAssociations\.markdown\shell\md2pdf'
$MenuTitle = 'Convert to PDF with md2pdf'
$MenuMarkerKey = 'Software\md2pdf'
$MenuOptionsVariable = 'MD2PDF_EXPLORER_OPTIONS'
# The render cache: the three variables the installer writes when the cache
# is chosen (CACHECONFIRMED), and the marker of a declined one.
$CacheDirVariable = 'MD2PDF_CACHE_DIR'
$CacheAgeVariable = 'MD2PDF_CACHE_MAX_AGE'
$CacheVariable = 'MD2PDF_CACHE'
$script:Failures = 0
$script:WorkCount = 0

# --- Helpers -----------------------------------------------------------------

function Step([string] $Message) {
    Write-Host "==> $Message"
}

function Check([string] $Name, [bool] $Passed, [string] $Detail = '') {
    if ($Passed) {
        Write-Host "ok      $Name"
    } else {
        $suffix = if ($Detail) { " ($Detail)" } else { '' }
        Write-Host "FAILED  $Name$suffix"
        $script:Failures++
    }
}

function Show-Tail([string] $Text, [int] $Lines = 40) {
    $all = @($Text -split "`r?`n")
    $all | Select-Object -Last $Lines | ForEach-Object { Write-Host "        | $_" }
}

function New-WorkDirectory {
    # A fresh directory, never the package directory: md2pdf runs from here.
    $script:WorkCount++
    $dir = Join-Path $Work "run$($script:WorkCount)"
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    return $dir
}

function ConvertTo-NormalPath([string] $Path) {
    # For comparisons: expanded, long form, no trailing backslash.
    $p = [Environment]::ExpandEnvironmentVariables($Path.Trim().Trim('"'))
    return [Md2pdfSmoke]::LongPath($p).TrimEnd('\')
}

function Test-SamePath([string] $A, [string] $B) {
    return [string]::Equals((ConvertTo-NormalPath $A), (ConvertTo-NormalPath $B),
        [System.StringComparison]::OrdinalIgnoreCase)
}

function Get-PathEntries([string] $Target) {
    # Entries of the user ('User', HKCU\Environment) or system ('Machine') PATH
    # as stored in the registry, not this process's copy.
    $value = [Environment]::GetEnvironmentVariable('Path', $Target)
    if (-not $value) {
        return @()
    }
    return @($value -split ';' | Where-Object { $_.Trim() })
}

function Get-PathEntriesFor([string] $Target, [string] $Dir) {
    return @(Get-PathEntries $Target | Where-Object { Test-SamePath $_ $Dir })
}

function Invoke-InCmd([string] $CommandLine, [string] $PackageDir, [string] $WorkDir) {
    # Runs $CommandLine with cmd.exe in $WorkDir, PATH reduced to Windows'
    # directories plus $PackageDir; returns its exit code and output.
    # /s: cmd.exe removes the outer quotes and runs the rest as written, so
    # '"md2pdf" ...' finds the launcher through PATH, quoted.
    #
    # The output goes to a file and the input comes from NUL, not through
    # pipes: a process left behind by the command would keep a pipe open and
    # make this wait for ever, and a program asking a question would wait
    # for an answer. A command that is not over after $CommandTimeoutSeconds
    # is killed with its children, and what it printed is shown.
    $capture = Join-Path ([System.IO.Path]::GetTempPath()) "md2pdf-smoke-$([guid]::NewGuid().ToString('N')).out"
    $psi = [System.Diagnostics.ProcessStartInfo]::new((Join-Path $env:SystemRoot 'System32\cmd.exe'))
    $psi.Arguments = "/d /s /c `"$CommandLine > `"$capture`" 2>&1 < NUL`""
    $psi.WorkingDirectory = $WorkDir
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    foreach ($name in @($psi.Environment.Keys)) {
        if ($name -in 'PATH', 'PYTHONHOME', 'PYTHONPATH', 'MD2PDF_BUNDLE') {   # -in ignores case
            [void] $psi.Environment.Remove($name)
        }
    }
    $psi.Environment['PATH'] = "$WindowsPath;$PackageDir"
    Write-Host "    run     $CommandLine"
    $process = [System.Diagnostics.Process]::Start($psi)
    try {
        $finished = $process.WaitForExit($CommandTimeoutSeconds * 1000)
        if (-not $finished) {
            $process.Kill($true)
            [void] $process.WaitForExit(30000)
        }
        $output = ''
        if (Test-Path -LiteralPath $capture) {
            # The file may still be held for a moment by a killed child.
            for ($try = 0; $try -lt 10; $try++) {
                try {
                    $output = [System.IO.File]::ReadAllText($capture, [System.Text.UTF8Encoding]::new($false))
                    break
                } catch [System.IO.IOException] {
                    Start-Sleep -Milliseconds 500
                }
            }
        }
        if (-not $finished) {
            Write-Host "    timed out after $CommandTimeoutSeconds s; what it printed:"
            Show-Tail $output 80
            throw "Timed out after $CommandTimeoutSeconds s: $CommandLine"
        }
        return [pscustomobject]@{
            ExitCode = $process.ExitCode
            Output   = $output
        }
    } finally {
        $process.Dispose()
        Remove-Item -LiteralPath $capture -Force -ErrorAction SilentlyContinue
    }
}

function Expand-Zlib([byte[]] $Bytes, [int] $Offset, [int] $Count) {
    # Inflates a FlateDecode stream; returns what could be read (possibly nothing).
    $source = [System.IO.MemoryStream]::new($Bytes, $Offset, $Count)
    $zlib = [System.IO.Compression.ZLibStream]::new($source, [System.IO.Compression.CompressionMode]::Decompress)
    $output = [System.IO.MemoryStream]::new()
    $buffer = [byte[]]::new(65536)
    try {
        while (($n = $zlib.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $output.Write($buffer, 0, $n)
        }
    } catch {
        # Not a zlib stream, or trailing bytes: keep what was inflated.
    } finally {
        $zlib.Dispose()
    }
    return , $output.ToArray()
}

function Test-PdfMentions([byte[]] $Bytes, [string] $Pattern) {
    # True if $Pattern matches the PDF's bytes or one of its inflated streams.
    # WeasyPrint compresses the font dictionaries into object streams, so the
    # font names are rarely visible in the raw bytes.
    $latin1 = [System.Text.Encoding]::Latin1
    $text = $latin1.GetString($Bytes)
    if ($text -match $Pattern) {
        return $true
    }
    foreach ($m in [regex]::Matches($text, '(?<!end)stream\r?\n')) {
        $start = $m.Index + $m.Length
        $end = $text.IndexOf('endstream', $start, [System.StringComparison]::Ordinal)
        if ($end -lt 0) {
            break
        }
        $inflated = Expand-Zlib $Bytes $start ($end - $start)
        if ($inflated.Length -gt 0 -and $latin1.GetString($inflated) -match $Pattern) {
            return $true
        }
    }
    return $false
}

function Test-Pdf([string] $Label, [string] $Pdf) {
    $exists = Test-Path -LiteralPath $Pdf -PathType Leaf
    Check "${Label}: PDF written" $exists $Pdf
    if (-not $exists) {
        return
    }
    $bytes = [System.IO.File]::ReadAllBytes($Pdf)
    $magic = $bytes.Length -ge 4 -and [System.Text.Encoding]::ASCII.GetString($bytes, 0, 4) -eq '%PDF'
    Check "${Label}: file starts with %PDF" $magic
    # PDF font names are DejaVuSans (PostScript name) or DejaVu-Sans (WeasyPrint).
    # The lookahead keeps DejaVu Sans Mono alone (code blocks) from passing.
    Check "${Label}: PDF embeds DejaVu Sans" (Test-PdfMentions $bytes 'DejaVu-?Sans(?!-?Mono)')
}

function Test-EmojiColour([string] $Label, [string] $InstallDir, [string] $PathEntry, [bool] $Expected) {
    # Colour emoji, which is the whole point of shipping the font: weasyprint
    # writes the font's CBDT bitmaps as image XObjects, so an image in the PDF
    # means the emoji came out in colour. Without the font, Windows falls back
    # to Segoe UI Emoji, a COLR font whose layers weasyprint does not compose:
    # the glyphs are drawn, in black and white, and no image appears.
    #
    # The document holds no diagram on purpose -- a diagram's PNG would
    # satisfy the marker by itself -- and the check reads the PDF with
    # PowerShell, since the runner has no poppler and every input of this
    # build is pinned.
    $font = Join-Path $InstallDir 'fonts\NotoColorEmoji.ttf'
    Check "${Label}: emoji font $(if ($Expected) { 'installed' } else { 'declined' })" `
        ((Test-Path -LiteralPath $font -PathType Leaf) -eq $Expected) $font

    $work = New-WorkDirectory
    Set-Content -LiteralPath (Join-Path $work 'emoji.md') -Encoding utf8 `
        -Value @('# Emoji', '', "Shipped :rocket: and $([char]::ConvertFromUtf32(0x1F389))")
    $r = Invoke-InCmd '"md2pdf" emoji.md emoji.pdf' $PathEntry $work
    # Declining the font must not break a conversion: absence is a supported
    # state, not an error.
    Check "${Label}: emoji conversion exits with 0" ($r.ExitCode -eq 0) "exit code $($r.ExitCode)"
    if ($r.ExitCode -ne 0) {
        Show-Tail $r.Output
        return
    }
    $pdf = Join-Path $work 'emoji.pdf'
    if (-not (Test-Path -LiteralPath $pdf -PathType Leaf)) {
        Check "${Label}: emoji PDF written" $false $pdf
        return
    }
    $bytes = [System.IO.File]::ReadAllBytes($pdf)
    $coloured = Test-PdfMentions $bytes '/Image'
    Check "${Label}: emoji rendered $(if ($Expected) { 'in colour' } else { 'without colour' })" `
        ($coloured -eq $Expected) "image XObject present: $coloured"
}

function Test-Conversion([string] $Label, [string] $PackageDir, [string] $PathEntry) {
    # A good conversion of example.md by the package in $PackageDir, found
    # through the PATH entry $PathEntry (as written by the MSI, or the zip's
    # directory).
    $work = New-WorkDirectory
    Copy-Item -LiteralPath $Example -Destination (Join-Path $work 'example.md')
    $r = Invoke-InCmd '"md2pdf" -v example.md example.pdf' $PathEntry $work
    Check "${Label}: conversion exits with 0" ($r.ExitCode -eq 0) "exit code $($r.ExitCode)"
    if ($r.ExitCode -ne 0) {
        Show-Tail $r.Output
    }
    Test-Pdf $Label (Join-Path $work 'example.pdf')

    $expectedDot = Join-Path $PackageDir 'graphviz\bin\dot.exe'
    $dot = [regex]::Match($r.Output, '(?i)graphviz (.+?\\dot\.exe)')
    Check "${Label}: -v shows graphviz $expectedDot" ($dot.Success -and (Test-SamePath $dot.Groups[1].Value $expectedDot)) `
        $(if ($dot.Success) { "shows $($dot.Groups[1].Value)" } else { 'no graphviz path in the output' })
    # Finding dot.exe is not enough: the DOT block of example.md must come
    # back from it as a picture. md2pdf -v prints this line only when dot
    # returned a PNG, and one of these warnings when dot failed.
    Check "${Label}: -v shows the DOT diagram laid out with dot" ($r.Output -match 'Diagram laid out with dot') `
        'no "Diagram laid out with dot" in the output'
    $dotFailure = [regex]::Match($r.Output, 'dot rendering failed|dot execution error')
    Check "${Label}: no dot failure in the output" (-not $dotFailure.Success) $dotFailure.Value
    $bundle = [regex]::Match($r.Output, '(?m), bundle (.+?)\r?$')
    Check "${Label}: -v shows bundle $PackageDir" ($bundle.Success -and (Test-SamePath $bundle.Groups[1].Value $PackageDir)) `
        $(if ($bundle.Success) { "shows $($bundle.Groups[1].Value)" } else { 'no bundle in the output' })

    # The cmd.exe case the launcher works around (%~dp0 of a script invoked
    # quoted through PATH): run from another directory, "md2pdf" --version.
    $r = Invoke-InCmd '"md2pdf" --version' $PathEntry (New-WorkDirectory)
    Check "${Label}: `"md2pdf`" --version through PATH" ($r.ExitCode -eq 0 -and $r.Output -match [regex]::Escape($Version)) `
        "exit code $($r.ExitCode), output: $($r.Output.Trim())"
}

function Get-RegistryString([string] $Target, [string] $Key, [string] $Name) {
    # The value $Name ('' for the default value) of $Key in HKCU ('User') or
    # HKLM ('Machine'), 64-bit view, unexpanded; $null when it is absent.
    $hive = if ($Target -eq 'Machine') { [Microsoft.Win32.RegistryHive]::LocalMachine }
            else { [Microsoft.Win32.RegistryHive]::CurrentUser }
    $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey($hive, [Microsoft.Win32.RegistryView]::Registry64)
    try {
        $sub = $base.OpenSubKey($Key)
        if ($null -eq $sub) {
            return $null
        }
        try {
            return $sub.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        } finally {
            $sub.Dispose()
        }
    } finally {
        $base.Dispose()
    }
}

function Get-MenuCommand([string] $InstallDir) {
    # The command md2pdf.wxs registers for an installation in $InstallDir.
    return "`"$env:SystemRoot\System32\cmd.exe`" /d /c `"`"$InstallDir\explorer\convert.cmd`" `"%1`"`""
}

function Test-ExplorerMenu([string] $Label, [string] $Target, [string] $InstallDir) {
    # The menu is registered in the hive of $Target ('User' or 'Machine') for
    # an installation in $InstallDir, and not in the other hive; $Target
    # 'None': in neither.
    foreach ($key in $MenuVerbKeys) {
        $extension = ($key -split '\\')[3]
        foreach ($hive in 'User', 'Machine') {
            $title = Get-RegistryString $hive $key ''
            $command = Get-RegistryString $hive "$key\command" ''
            if ($hive -eq $Target) {
                Check "${Label}: $extension menu entry in the $hive hive" ($title -eq $MenuTitle) "title: $title"
                $expected = Get-MenuCommand $InstallDir
                Check "${Label}: $extension menu command in the $hive hive" ($command -eq $expected) `
                    "found: $command; expected: $expected"
            } else {
                Check "${Label}: no $extension menu entry in the $hive hive" ($null -eq $title -and $null -eq $command) `
                    "title: $title; command: $command"
            }
        }
    }
}

function Test-MenuSettings([string] $Label, [string] $Target, [string] $Options, [bool] $Declined) {
    # The options variable holds $Options in the environment of $Target (absent
    # when $Options is empty) and is absent from the other one; the marker of
    # a declined menu is there, or not, in the hive of $Target, never in the
    # other. $Target 'None': nothing anywhere.
    foreach ($hive in 'User', 'Machine') {
        $value = [Environment]::GetEnvironmentVariable($MenuOptionsVariable, $hive)
        $marker = Get-RegistryString $hive $MenuMarkerKey 'ExplorerMenu'
        if ($hive -eq $Target) {
            if ($Options) {
                Check "${Label}: $MenuOptionsVariable is '$Options' in the $hive environment" ($value -ceq $Options) "found: $value"
            } else {
                Check "${Label}: no $MenuOptionsVariable in the $hive environment" (-not $value) "found: $value"
            }
            if ($Declined) {
                Check "${Label}: declined menu remembered in the $hive hive" ($marker -eq '0') "found: $marker"
            } else {
                Check "${Label}: no declined-menu marker in the $hive hive" ($null -eq $marker) "found: $marker"
            }
        } else {
            Check "${Label}: no $MenuOptionsVariable in the $hive environment" (-not $value) "found: $value"
            Check "${Label}: no declined-menu marker in the $hive hive" ($null -eq $marker) "found: $marker"
        }
    }
}

function Test-CacheSettings([string] $Label, [string] $Target, [string] $Dir, [string] $Age, [bool] $Off) {
    # $Target 'None': no cache variable anywhere, the conversion uses md2pdf's
    # defaults. 'User' or 'Machine': the variables in that environment and in
    # no other. $Off: MD2PDF_CACHE is "0" and the declined-cache marker is
    # there; otherwise it is "1" with $Dir and $Age beside it.
    foreach ($hive in 'User', 'Machine') {
        $on = [Environment]::GetEnvironmentVariable($CacheVariable, $hive)
        $dir = [Environment]::GetEnvironmentVariable($CacheDirVariable, $hive)
        $age = [Environment]::GetEnvironmentVariable($CacheAgeVariable, $hive)
        $marker = Get-RegistryString $hive $MenuMarkerKey 'Cache'
        if ($hive -eq $Target) {
            if ($Off) {
                Check "${Label}: $CacheVariable is '0' in the $hive environment" ($on -ceq '0') "found: $on"
                Check "${Label}: declined cache remembered in the $hive hive" ($marker -eq '0') "found: $marker"
            } else {
                Check "${Label}: $CacheVariable is '1' in the $hive environment" ($on -ceq '1') "found: $on"
                Check "${Label}: $CacheDirVariable is '$Dir' in the $hive environment" ($dir -ceq $Dir) "found: $dir"
                Check "${Label}: $CacheAgeVariable is '$Age' in the $hive environment" ($age -ceq $Age) "found: $age"
                Check "${Label}: no declined-cache marker in the $hive hive" ($null -eq $marker) "found: $marker"
            }
        } else {
            Check "${Label}: no $CacheVariable in the $hive environment" (-not $on) "found: $on"
            Check "${Label}: no $CacheDirVariable in the $hive environment" (-not $dir) "found: $dir"
            Check "${Label}: no $CacheAgeVariable in the $hive environment" (-not $age) "found: $age"
            Check "${Label}: no declined-cache marker in the $hive hive" ($null -eq $marker) "found: $marker"
        }
    }
}

function Invoke-MenuCommand([string] $Target, [string] $File, [string] $Options) {
    # Runs the menu command registered for .md in the hive of $Target on
    # $File, as Explorer does: %1 replaced by the path, then the program
    # started directly with the rest as its command line, no shell in between
    # (a shell would read the "&" of a file name). The environment is the one
    # of Invoke-InCmd, without the package directory on the PATH, plus the
    # options variable when $Options is given. Returns the exit code and what
    # was printed, or $null when there is no usable command.
    #
    # The input is closed at once, so that the "press a key" of a failed
    # conversion does not wait; the output is read while the command runs,
    # and a command that is not over after $CommandTimeoutSeconds is killed
    # with its children.
    $registered = Get-RegistryString $Target "$($MenuVerbKeys[0])\command" ''
    $parts = [regex]::Match([string] $registered, '^"([^"]+)" (.+)$')
    if (-not $parts.Success) {
        return $null
    }
    $psi = [System.Diagnostics.ProcessStartInfo]::new($parts.Groups[1].Value)
    $psi.Arguments = $parts.Groups[2].Value.Replace('%1', $File)
    $psi.WorkingDirectory = Split-Path -Parent $File
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    foreach ($name in @($psi.Environment.Keys)) {
        if ($name -in 'PATH', 'PYTHONHOME', 'PYTHONPATH', 'MD2PDF_BUNDLE', $MenuOptionsVariable) {
            [void] $psi.Environment.Remove($name)
        }
    }
    $psi.Environment['PATH'] = $WindowsPath
    if ($Options) {
        $psi.Environment[$MenuOptionsVariable] = $Options
    }
    Write-Host "    run     `"$($psi.FileName)`" $($psi.Arguments)"
    $process = [System.Diagnostics.Process]::Start($psi)
    try {
        $process.StandardInput.Close()
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        $finished = $process.WaitForExit($CommandTimeoutSeconds * 1000)
        if (-not $finished) {
            $process.Kill($true)
            [void] $process.WaitForExit(30000)
        }
        $output = ''
        if ([System.Threading.Tasks.Task]::WaitAll(@($stdout, $stderr), 30000)) {
            $output = $stdout.Result + $stderr.Result
        }
        if (-not $finished) {
            Write-Host "    timed out after $CommandTimeoutSeconds s; what it printed:"
            Show-Tail $output 80
            throw "Timed out after $CommandTimeoutSeconds s: the Explorer menu command on $File"
        }
        return [pscustomobject]@{
            ExitCode = $process.ExitCode
            Output   = $output
        }
    } finally {
        $process.Dispose()
    }
}

function Test-MenuConversion([string] $Label, [string] $Target, [string] $InstallDir, [string] $Options) {
    # The menu command converts a file whose name has a space, "&" and
    # parentheses, and writes the PDF next to it; with '-v' as $Options the
    # output is the verbose one, without options it is not; on a file that
    # does not exist it fails, says so, and does not wait for a key.
    $work = New-WorkDirectory
    $file = Join-Path $work 'menu & example (1).md'
    Copy-Item -LiteralPath $Example -Destination $file
    $r = Invoke-MenuCommand $Target $file $Options
    Check "${Label}: the menu command is registered and can be run" ($null -ne $r)
    if ($null -eq $r) {
        return
    }
    Check "${Label}: menu conversion exits with 0" ($r.ExitCode -eq 0) "exit code $($r.ExitCode)"
    if ($r.ExitCode -ne 0) {
        Show-Tail $r.Output
    }
    Test-Pdf "$Label (menu)" (Join-Path $work 'menu & example (1).pdf')
    $bundle = [regex]::Match($r.Output, '(?m), bundle (.+?)\r?$')
    if ($Options -eq '-v') {
        Check "${Label}: the menu passes $MenuOptionsVariable (-v shows bundle $InstallDir)" `
            ($bundle.Success -and (Test-SamePath $bundle.Groups[1].Value $InstallDir)) `
            $(if ($bundle.Success) { "shows $($bundle.Groups[1].Value)" } else { 'no bundle in the output' })
    } else {
        Check "${Label}: the menu passes no option of its own" (-not $bundle.Success) 'the output is the verbose one'
    }

    $missing = Join-Path $work 'no such file.md'
    $r = Invoke-MenuCommand $Target $missing $Options
    Check "${Label}: menu conversion of a missing file fails" ($null -ne $r -and $r.ExitCode -ne 0) `
        "exit code $(if ($null -ne $r) { $r.ExitCode })"
    Check "${Label}: it says so and asks for a key" `
        ($null -ne $r -and $r.Output -match 'md2pdf could not convert' -and $r.Output -match 'Press a key') `
        'no such message in the output'
}

function Test-OnlyLauncher([string] $Label, [string] $PathEntry) {
    # Scenario 5: a PATH entry added by the MSI exposes md2pdf and nothing else.
    $dir = ConvertTo-NormalPath $PathEntry
    $extensions = @($env:PATHEXT -split ';' | Where-Object { $_ })
    $programs = @(Get-ChildItem -LiteralPath $dir -File -Force |
        Where-Object { $_.Extension -in $extensions } | ForEach-Object { $_.Name })
    Check "5 (${Label}): only md2pdf.cmd is a program in $dir" `
        ($programs.Count -eq 1 -and $programs[0] -eq 'md2pdf.cmd') "found: $($programs -join ', ')"
    foreach ($tool in $Tools) {
        $r = Invoke-InCmd "where $tool" $PathEntry (New-WorkDirectory)
        Check "5 (${Label}): '$tool' does not resolve through PATH" ($r.ExitCode -ne 0) $r.Output.Trim()
    }
}

function Show-MsiFailure([string] $Log) {
    # The cause of a failed msiexec run is not at the end of its log but
    # around the first action that returned 3: shows that, then the end.
    if (-not (Test-Path -LiteralPath $Log)) {
        Write-Host "    no log at $Log"
        return
    }
    $lines = @(Get-Content -LiteralPath $Log)
    $first = -1
    for ($n = 0; $n -lt $lines.Count; $n++) {
        if ($lines[$n] -match 'Return value 3') { $first = $n; break }
    }
    if ($first -ge 0) {
        Write-Host "    first 'Return value 3' at line $($first + 1) of ${Log}:"
        $lines[([Math]::Max(0, $first - 40))..$first] | ForEach-Object { Write-Host "        | $_" }
    }
    Write-Host "    end of ${Log}:"
    $lines | Select-Object -Last 25 | ForEach-Object { Write-Host "        | $_" }
}

function Invoke-Msiexec([string] $Arguments, [string] $LogName) {
    # Runs msiexec silently with a verbose log; shows the log's relevant
    # parts when it fails. Returns its exit code (0, or 3010: done, reboot
    # advised).
    #
    # msiexec is started directly (no shell) and its end is polled: the
    # wait is bounded whatever msiexec or the installer service does, a
    # line every minute shows that the test is alive, and after
    # $MsiexecTimeoutSeconds the process tree is killed with taskkill.
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
    $log = Join-Path $LogDir "$LogName.log"
    $all = "$Arguments /qn /norestart /l*v `"$log`""
    Write-Host "    msiexec $all"
    # A program of the package that is still running is what a removal
    # trips on: name it before msiexec starts.
    foreach ($running in @(Get-Process -ErrorAction SilentlyContinue | Where-Object {
                $_.Path -and ($_.Path.StartsWith($UserInstallDir, 'OrdinalIgnoreCase') -or
                    $_.Path.StartsWith($MachineInstallDir, 'OrdinalIgnoreCase')) })) {
        Write-Host "    still running: $($running.Path) (pid $($running.Id))"
    }
    $psi = [System.Diagnostics.ProcessStartInfo]::new((Join-Path $env:SystemRoot 'System32\msiexec.exe'))
    $psi.Arguments = $all
    $psi.UseShellExecute = $false
    $process = [System.Diagnostics.Process]::Start($psi)
    try {
        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        $nextNote = 60
        while (-not $process.WaitForExit(2000)) {
            $elapsed = [int] $watch.Elapsed.TotalSeconds
            if ($elapsed -ge $MsiexecTimeoutSeconds) {
                Write-Host "    msiexec still running after $elapsed s: killing it"
                & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /F /T /PID $process.Id 2>&1 |
                    ForEach-Object { Write-Host "        | $_" }
                Show-MsiFailure $log
                throw "Timed out after $MsiexecTimeoutSeconds s: msiexec $Arguments"
            }
            if ($elapsed -ge $nextNote) {
                Write-Host "    ... msiexec running for $elapsed s"
                $nextNote += 60
            }
        }
        $code = $process.ExitCode
    } finally {
        $process.Dispose()
    }
    if (Test-Path -LiteralPath $log) {
        # What the installer found in use, and what it did about it.
        Select-String -LiteralPath $log -Pattern 'RESTART MANAGER|RmShutdown|is being held in use|InstallValidate\. Return' |
            Select-Object -First 12 | ForEach-Object { Write-Host "        | $($_.Line)" }
    }
    if ($code -ne 0 -and $code -ne 3010) {
        Write-Host "    msiexec exited with code $code"
        Show-MsiFailure $log
    }
    return $code
}

function Get-Md2pdfProducts {
    # The installed md2pdf products (this MSI's UpgradeCode), in any scope
    # visible to this user.
    foreach ($code in [Md2pdfSmoke]::RelatedProducts($UpgradeCode)) {
        [pscustomobject]@{
            ProductCode = $code
            Version     = [Md2pdfSmoke]::ProductInfo($code, 'VersionString')
            PerMachine  = [Md2pdfSmoke]::ProductInfo($code, 'AssignmentType') -eq '1'
        }
    }
}

function Get-ArpEntries {
    # Add/Remove Programs entries named md2pdf, wherever Windows put them.
    $roots = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'
    foreach ($root in $roots) {
        if (-not (Test-Path -LiteralPath $root)) {
            continue
        }
        foreach ($key in Get-ChildItem -LiteralPath $root -ErrorAction SilentlyContinue) {
            $p = Get-ItemProperty -LiteralPath $key.PSPath -ErrorAction SilentlyContinue
            if ($p -and $p.PSObject.Properties['DisplayName'] -and $p.DisplayName -eq 'md2pdf') {
                [pscustomobject]@{
                    Key     = $key.Name
                    Version = if ($p.PSObject.Properties['DisplayVersion']) { $p.DisplayVersion } else { '' }
                }
            }
        }
    }
}

function Remove-Md2pdfProducts([string] $LogName) {
    # Uninstalls every installed md2pdf product; returns the exit codes.
    $codes = @()
    $i = 0
    foreach ($product in @(Get-Md2pdfProducts)) {
        $i++
        $codes += Invoke-Msiexec "/x $($product.ProductCode)" "$LogName-$i"
    }
    return , $codes
}

function Test-Uninstalled([string] $Label, [string] $Dir, [string] $Target) {
    Check "${Label}: no md2pdf product left" (@(Get-Md2pdfProducts).Count -eq 0)
    Check "${Label}: $Dir removed" (-not (Test-Path -LiteralPath $Dir))
    Check "${Label}: $Dir no longer in the $Target PATH" (@(Get-PathEntriesFor $Target $Dir).Count -eq 0)
    Test-ExplorerMenu $Label 'None' $Dir
    Test-MenuSettings $Label 'None' '' $false
    Test-CacheSettings $Label 'None' '' '' $false
}

function Invoke-Scenario([string] $Name, [scriptblock] $Body) {
    # Runs one scenario; an exception fails it without stopping the others,
    # and whatever it left installed is removed.
    Step $Name
    try {
        & $Body
    } catch {
        Check "$Name ran to its end" $false "$($_.Exception.Message) at $($_.InvocationInfo.PositionMessage)"
    } finally {
        if (@(Get-Md2pdfProducts).Count -gt 0) {
            Write-Host '    cleaning up: uninstalling what is left'
            try {
                [void] (Remove-Md2pdfProducts 'cleanup')
            } catch {
                Check "${Name}: cleanup" $false $_.Exception.Message
            }
        }
    }
}

function Get-WixExe {
    $toolsDir = Join-Path $env:USERPROFILE '.dotnet\tools'
    if (($env:PATH -split ';') -notcontains $toolsDir) {
        $env:PATH = "$toolsDir;$env:PATH"
    }
    $cmd = Get-Command wix -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cmd) {
        throw 'wix not found: run build.ps1 (without -SkipMsi) first'
    }
    return $cmd.Source
}

function New-UpgradeMsi([string] $NewVersion) {
    # The MSI of this tree rebuilt as $NewVersion, with build.ps1's arguments.
    $buildScript = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'build.ps1'))
    $m = [regex]::Match($buildScript, "(?m)^\`$WixVersion = '([^']+)'")
    if (-not $m.Success) {
        throw 'No $WixVersion in build.ps1'
    }
    $wix = Get-WixExe
    $stage = Join-Path $Dist 'stage\md2pdf'
    $licenseRtf = Join-Path $Dist 'msi\License.rtf'
    foreach ($path in $stage, $licenseRtf) {
        if (-not (Test-Path -LiteralPath $path)) {
            throw "$path not found: run build.ps1 (without -SkipMsi) first"
        }
    }
    $outDir = Join-Path $Work 'upgrade'
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
    $msi = Join-Path $outDir "md2pdf-$NewVersion-windows-x64.msi"
    & $wix build (Join-Path $PSScriptRoot 'md2pdf.wxs') `
        -arch x64 `
        -culture en-US `
        -ext "WixToolset.UI.wixext/$($m.Groups[1].Value)" `
        -d "Version=$NewVersion" `
        -d "LicenseRtf=$licenseRtf" `
        -bindpath "Stage=$stage" `
        -intermediatefolder (Join-Path $outDir 'obj') `
        -pdb (Join-Path $outDir 'md2pdf.wixpdb') `
        -wx8600 -wx8601 -wx8602 `
        -o $msi | Out-Host
    if ($LASTEXITCODE -ne 0) {
        throw "wix build exited with code $LASTEXITCODE"
    }
    return $msi
}

# --- Inputs ------------------------------------------------------------------

Step "Inputs from $Dist"
$Zips = @(Get-ChildItem -LiteralPath $Dist -File -Filter 'md2pdf-*-windows-x64.zip')
$Msis = @(Get-ChildItem -LiteralPath $Dist -File -Filter 'md2pdf-*-windows-x64.msi')
if ($Zips.Count -ne 1 -or $Msis.Count -ne 1) {
    throw "Expected one md2pdf-*-windows-x64.zip and one .msi in $Dist, found $($Zips.Count) and $($Msis.Count)"
}
$Zip = $Zips[0].FullName
$Msi = $Msis[0].FullName
$VersionMatch = [regex]::Match($Msis[0].Name, '^md2pdf-(\d+)\.(\d+)\.(\d+)-windows-x64\.msi$')
if (-not $VersionMatch.Success) {
    throw "Cannot read X.Y.Z from $($Msis[0].Name)"
}
$Version = "$($VersionMatch.Groups[1].Value).$($VersionMatch.Groups[2].Value).$($VersionMatch.Groups[3].Value)"
if ($Zips[0].Name -ne "md2pdf-$Version-windows-x64.zip") {
    throw "$($Zips[0].Name) and $($Msis[0].Name) disagree on the version"
}
$Wxs = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'md2pdf.wxs'))
$UpgradeMatch = [regex]::Match($Wxs, 'UpgradeCode="([0-9A-Fa-f-]{36})"')
if (-not $UpgradeMatch.Success) {
    throw 'No UpgradeCode in md2pdf.wxs'
}
$UpgradeCode = '{' + $UpgradeMatch.Groups[1].Value.ToUpperInvariant() + '}'
if ($PreviousMsi) {
    $PreviousMsi = (Resolve-Path -LiteralPath $PreviousMsi).ProviderPath
}
Write-Host "    md2pdf $Version`n    $Zip`n    $Msi"

if (Test-Path -LiteralPath $Work) {
    Remove-Item -LiteralPath $Work -Recurse -Force
}
New-Item -ItemType Directory -Path $Work | Out-Null

Step 'Starting state'
Check 'no md2pdf product installed beforehand' (@(Get-Md2pdfProducts).Count -eq 0)
Check "$UserInstallDir absent beforehand" (-not (Test-Path -LiteralPath $UserInstallDir))
Check "$MachineInstallDir absent beforehand" (-not (Test-Path -LiteralPath $MachineInstallDir))

# --- 1. Zip ------------------------------------------------------------------

Invoke-Scenario '1. Zip unpacked under a path with spaces and an accent' {
    $root = Join-Path $env:TEMP "md2 pdf $([char] 0xE9)"
    if (Test-Path -LiteralPath $root) {
        Remove-Item -LiteralPath $root -Recurse -Force
    }
    New-Item -ItemType Directory -Path $root | Out-Null
    [System.IO.Compression.ZipFile]::ExtractToDirectory($Zip, $root)
    $dir = Join-Path $root 'md2pdf'
    Check "1: zip unpacked to $dir\md2pdf.cmd" (Test-Path -LiteralPath (Join-Path $dir 'md2pdf.cmd') -PathType Leaf)

    Test-Conversion '1' $dir $dir
    Test-EmojiColour '1' $dir $dir $true

    # Spaces and & in the input name reach md2pdf intact.
    $work = New-WorkDirectory
    Copy-Item -LiteralPath $Example -Destination (Join-Path $work 'a b & c.md')
    $r = Invoke-InCmd '"md2pdf" "a b & c.md"' $dir $work
    Check "1: 'a b & c.md' converted (exit code 0)" ($r.ExitCode -eq 0) "exit code $($r.ExitCode)"
    if ($r.ExitCode -ne 0) {
        Show-Tail $r.Output
    }
    Test-Pdf "1: 'a b & c.pdf'" (Join-Path $work 'a b & c.pdf')

    # The exit code of md2pdf comes back through the launcher, in cmd.exe and
    # in PowerShell ($LASTEXITCODE).
    $work = New-WorkDirectory
    $r = Invoke-InCmd '"md2pdf" missing.md' $dir $work
    Check '1: md2pdf missing.md fails in cmd.exe' ($r.ExitCode -ne 0) "exit code $($r.ExitCode)"
    $savedPath = $env:PATH
    Push-Location -LiteralPath $work
    try {
        $env:PATH = "$WindowsPath;$dir"
        & (Join-Path $dir 'md2pdf.cmd') missing.md *> $null
        $code = $LASTEXITCODE
    } finally {
        $env:PATH = $savedPath
        Pop-Location
    }
    Check '1: md2pdf missing.md sets a non-zero $LASTEXITCODE' ($code -ne 0) "LASTEXITCODE $code"

    Remove-Item -LiteralPath $root -Recurse -Force
}

# --- 2. Per-user MSI ---------------------------------------------------------

Invoke-Scenario '2. MSI, per-user (default)' {
    $code = Invoke-Msiexec "/i `"$Msi`"" 'install-per-user'
    Check '2: msiexec /i /qn succeeds' ($code -in 0, 3010) "exit code $code"
    $products = @(Get-Md2pdfProducts)
    Check '2: one per-user md2pdf product installed' ($products.Count -eq 1 -and -not $products[0].PerMachine) `
        "$($products.Count) product(s)"
    Check "2: files under $UserInstallDir" `
        ((Test-Path -LiteralPath (Join-Path $UserInstallDir 'md2pdf.cmd')) -and
         (Test-Path -LiteralPath (Join-Path $UserInstallDir 'graphviz\bin\dot.exe')))
    Check "2: nothing under $MachineInstallDir" (-not (Test-Path -LiteralPath $MachineInstallDir))
    $entries = @(Get-PathEntriesFor 'User' $UserInstallDir)
    Check '2: install directory once in the user PATH' ($entries.Count -eq 1) "$($entries.Count) entries"
    Check '2: install directory not in the system PATH' (@(Get-PathEntriesFor 'Machine' $UserInstallDir).Count -eq 0)
    if ($entries.Count -ge 1) {
        Test-Conversion '2' $UserInstallDir $entries[0]
        Test-EmojiColour '2' $UserInstallDir $entries[0] $true
        Test-OnlyLauncher 'per-user' $entries[0]
    }
    # The menu is there by default, with no option of its own.
    Test-ExplorerMenu '2' 'User' $UserInstallDir
    Test-MenuSettings '2' 'User' '' $false
    # Nothing given about the cache: no variable written, md2pdf's defaults hold.
    Test-CacheSettings '2' 'None' '' '' $false
    Test-MenuConversion '2' 'User' $UserInstallDir ''

    $codes = Remove-Md2pdfProducts 'uninstall-per-user'
    Check '2: msiexec /x /qn succeeds' ($codes.Count -eq 1 -and $codes[0] -in 0, 3010) "exit codes $($codes -join ', ')"
    Test-Uninstalled '2' $UserInstallDir 'User'
}

# --- 3. Per-machine MSI ------------------------------------------------------

Invoke-Scenario '3. MSI, per-machine (ALLUSERS=1)' {
    # EXPLOREROPTIONS: the options of the Explorer menu, here md2pdf's -v.
    # CACHEMENU/CACHEDIR/CACHEAGE: what the cache dialog would have answered.
    $cacheDir = Join-Path $MachineInstallDir 'cache'
    $code = Invoke-Msiexec "/i `"$Msi`" ALLUSERS=1 EXPLOREROPTIONS=-v CACHEMENU=1 CACHEDIR=`"$cacheDir`" CACHEAGE=45m" 'install-per-machine'
    Check '3: msiexec /i /qn ALLUSERS=1 with the cache settings succeeds' ($code -in 0, 3010) "exit code $code"
    $products = @(Get-Md2pdfProducts)
    Check '3: one per-machine md2pdf product installed' ($products.Count -eq 1 -and $products[0].PerMachine) `
        "$($products.Count) product(s)"
    Check "3: files under $MachineInstallDir" `
        ((Test-Path -LiteralPath (Join-Path $MachineInstallDir 'md2pdf.cmd')) -and
         (Test-Path -LiteralPath (Join-Path $MachineInstallDir 'graphviz\bin\dot.exe')))
    Check "3: nothing under $UserInstallDir" (-not (Test-Path -LiteralPath $UserInstallDir))
    $entries = @(Get-PathEntriesFor 'Machine' $MachineInstallDir)
    Check '3: install directory once in the system PATH' ($entries.Count -eq 1) "$($entries.Count) entries"
    Check '3: install directory not in the user PATH' (@(Get-PathEntriesFor 'User' $MachineInstallDir).Count -eq 0)
    if ($entries.Count -ge 1) {
        Test-Conversion '3' $MachineInstallDir $entries[0]
        Test-OnlyLauncher 'per-machine' $entries[0]
    }
    Test-ExplorerMenu '3' 'Machine' $MachineInstallDir
    Test-MenuSettings '3' 'Machine' '-v' $false
    Test-CacheSettings '3' 'Machine' $cacheDir '45m' $false
    Test-MenuConversion '3' 'Machine' $MachineInstallDir '-v'

    $codes = Remove-Md2pdfProducts 'uninstall-per-machine'
    Check '3: msiexec /x /qn succeeds' ($codes.Count -eq 1 -and $codes[0] -in 0, 3010) "exit codes $($codes -join ', ')"
    Test-Uninstalled '3' $MachineInstallDir 'Machine'
}

# --- 3b. Cache declined ------------------------------------------------------

# The path that regressed in 1.8.2: an installation that says nothing about
# the cache must write nothing (scenario 2 covers that), and one that
# declines it must write MD2PDF_CACHE=0 and the marker an upgrade reads.
Invoke-Scenario '3b. MSI, cache declined' {
    $code = Invoke-Msiexec "/i `"$Msi`" CACHEMENU=0" 'install-cache-declined'
    Check '3b: msiexec /i /qn CACHEMENU=0 succeeds' ($code -in 0, 3010) "exit code $code"
    # CACHEMENU=0 is a value, so it counts as answered: the cache is written
    # off, in the user's environment, with the marker an upgrade reads.
    Test-CacheSettings '3b' 'User' '' '' $true

    $codes = Remove-Md2pdfProducts 'uninstall-cache-declined'
    Check '3b: msiexec /x /qn succeeds' ($codes.Count -eq 1 -and $codes[0] -in 0, 3010) "exit codes $($codes -join ', ')"
    Test-Uninstalled '3b' $UserInstallDir 'User'
}

# --- 3c. Emoji font declined -------------------------------------------------

# The font is the one part of the package a user may decline, and absence is a
# supported state: the conversion still has to succeed, with the emoji drawn
# in black and white by whatever font Windows provides.
Invoke-Scenario '3c. MSI, emoji font declined' {
    $code = Invoke-Msiexec "/i `"$Msi`" EMOJIFONT=0" 'install-emoji-declined'
    Check '3c: msiexec /i /qn EMOJIFONT=0 succeeds' ($code -in 0, 3010) "exit code $code"
    # @() first: Get-PathEntriesFor yields $null for zero matches and a bare
    # string for one, and $null.Count threw -- aborting the scenario before
    # its uninstall, which left the product installed and failed the next
    # install with 1603.
    $entries = @(Get-PathEntriesFor 'User' $UserInstallDir)
    if ($entries.Count -eq 1) {
        Test-EmojiColour '3c' $UserInstallDir $entries[0] $false
    } else {
        Check '3c: one PATH entry for the install directory' $false "$($entries.Count) entries"
    }

    $codes = Remove-Md2pdfProducts 'uninstall-emoji-declined'
    Check '3c: msiexec /x /qn succeeds' ($codes.Count -eq 1 -and $codes[0] -in 0, 3010) "exit codes $($codes -join ', ')"
    Test-Uninstalled '3c' $UserInstallDir 'User'
}

# --- 4. Upgrade --------------------------------------------------------------

Invoke-Scenario '4. Upgrade (per-user)' {
    if ($PreviousMsi) {
        $older = $PreviousMsi
        $newer = $Msi
        $newVersion = $Version
    } else {
        $newVersion = "$($VersionMatch.Groups[1].Value).$($VersionMatch.Groups[2].Value).$([int] $VersionMatch.Groups[3].Value + 1)"
        Write-Host "    no -PreviousMsi: upgrading $Version to a rebuild as $newVersion"
        $older = $Msi
        $newer = New-UpgradeMsi $newVersion
    }

    # The older version is installed with the Explorer menu declined and
    # options for it. An MSI from before the menu ignores both properties.
    $code = Invoke-Msiexec "/i `"$older`" EXPLORERMENU=0 EXPLOREROPTIONS=--no-toc" 'upgrade-older'
    Check "4: older MSI installed ($([System.IO.Path]::GetFileName($older)))" ($code -in 0, 3010) "exit code $code"
    $olderHasMenu = Test-Path -LiteralPath (Join-Path $UserInstallDir 'explorer\convert.cmd')
    if ($olderHasMenu) {
        Test-ExplorerMenu '4 (older)' 'None' $UserInstallDir
        Test-MenuSettings '4 (older)' 'User' '--no-toc' $true
    }
    $code = Invoke-Msiexec "/i `"$newer`"" 'upgrade-newer'
    Check "4: newer MSI installed over it ($([System.IO.Path]::GetFileName($newer)))" ($code -in 0, 3010) "exit code $code"

    $products = @(Get-Md2pdfProducts)
    Check "4: one md2pdf product, at $newVersion" ($products.Count -eq 1 -and $products[0].Version -eq $newVersion) `
        "found: $(($products | ForEach-Object { $_.Version }) -join ', ')"
    $arp = @(Get-ArpEntries)
    Check "4: one md2pdf uninstall registry entry, at $newVersion" ($arp.Count -eq 1 -and $arp[0].Version -eq $newVersion) `
        "found: $(($arp | ForEach-Object { "$($_.Key) $($_.Version)" }) -join '; ')"
    $entries = @(Get-PathEntriesFor 'User' $UserInstallDir)
    Check '4: install directory once in the user PATH' ($entries.Count -eq 1) "$($entries.Count) entries"
    Check "4: files under $UserInstallDir" (Test-Path -LiteralPath (Join-Path $UserInstallDir 'md2pdf.cmd'))
    if ($entries.Count -ge 1) {
        $r = Invoke-InCmd '"md2pdf" --version' $entries[0] (New-WorkDirectory)
        Check '4: upgraded md2pdf runs' ($r.ExitCode -eq 0) "exit code $($r.ExitCode), output: $($r.Output.Trim())"
        Test-OnlyLauncher 'upgrade' $entries[0]
    }
    # The newer MSI was given no property: it keeps what the older one was
    # told, or, over a version from before the menu, installs the default.
    if ($olderHasMenu) {
        Write-Host '    the older version had the Explorer menu: its choices must be kept'
        Test-ExplorerMenu '4' 'None' $UserInstallDir
        Test-MenuSettings '4' 'User' '--no-toc' $true
    } else {
        Write-Host '    the older version had no Explorer menu: the default must be installed'
        Test-ExplorerMenu '4' 'User' $UserInstallDir
        Test-MenuSettings '4' 'User' '' $false
    }
    # The newer MSI was given nothing about the cache either. Over a version
    # that had the cache dialog, nothing was ever answered, so nothing may be
    # written; over one that never asked (the older MSI has no CacheDlg), the
    # same holds. Either way no MD2PDF_CACHE may appear.
    Test-CacheSettings '4' 'None' '' '' $false

    # Downgrades are refused: the older MSI fails and changes nothing.
    $code = Invoke-Msiexec "/i `"$older`"" 'downgrade'
    Check '4: older MSI refused over the newer one' ($code -notin 0, 3010) "exit code $code"
    $products = @(Get-Md2pdfProducts)
    Check "4: still one md2pdf product, at $newVersion" ($products.Count -eq 1 -and $products[0].Version -eq $newVersion) `
        "found: $(($products | ForEach-Object { $_.Version }) -join ', ')"

    $codes = Remove-Md2pdfProducts 'upgrade-uninstall'
    Check '4: msiexec /x /qn succeeds' ($codes.Count -eq 1 -and $codes[0] -in 0, 3010) "exit codes $($codes -join ', ')"
    Test-Uninstalled '4' $UserInstallDir 'User'
}

# --- 5. PATH -----------------------------------------------------------------

# The checks of the installed states were made in scenarios 2 to 4 (lines
# "5 (...)"); after them, no PATH entry of md2pdf may remain.
Step '5. PATH after all scenarios'
foreach ($target in 'User', 'Machine') {
    $left = @(Get-PathEntries $target | Where-Object {
        (Test-SamePath $_ $UserInstallDir) -or (Test-SamePath $_ $MachineInstallDir)
    })
    Check "5: no md2pdf entry left in the $target PATH" ($left.Count -eq 0) ($left -join '; ')
}

# --- Result ------------------------------------------------------------------

if ($script:Failures -gt 0) {
    Write-Host "$($script:Failures) check(s) FAILED; msiexec logs in $LogDir"
    exit 1
}
Write-Host 'All checks passed'
exit 0
