# Velox M159 Path A — Session-Scoped Build Environment Setup & Preflight Check
#
# Sets required toolchain variables ONLY for the current PowerShell process
# ($env:...) without modifying User/Machine registry variables or installing
# any SDK/Visual Studio components.

param(
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"

$vs2022Path = "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools"
$msvcRoot   = Join-Path $vs2022Path "VC\Tools\MSVC\14.44.35207"
$kitsRoot   = "${env:ProgramFiles(x86)}\Windows Kits\10"
$depotTools = "D:\depot_tools"
$m159Src    = "D:\Velox\chromium-159\src"

# Process/session-scoped variables only (never User or Machine scope).
$env:DEPOT_TOOLS_WIN_TOOLCHAIN = "0"
$env:vs2022_install = $vs2022Path

$pathParts = $env:PATH -split ";" | Where-Object { $_ -ne "" }
if ($pathParts[0] -ne $depotTools) {
    $filtered = $pathParts | Where-Object { $_ -ne $depotTools }
    $env:PATH = (@($depotTools) + $filtered) -join ";"
}

Write-Output "=== VELOX M159 PATH A SESSION ENVIRONMENT ==="
Write-Output ("Scope: Process/session only")
Write-Output ("DEPOT_TOOLS_WIN_TOOLCHAIN = {0}" -f $env:DEPOT_TOOLS_WIN_TOOLCHAIN)
Write-Output ("vs2022_install            = {0}" -f $env:vs2022_install)
Write-Output ("depot_tools at PATH head  = {0}" -f (($env:PATH -split ";")[0] -eq $depotTools))

Write-Output "`n=== VS 2022 BUILD TOOLS (VC143) PREFLIGHT ==="
$vsChecks = @(
    @{ Name = "vcvarsall.bat"; Path = (Join-Path $vs2022Path "VC\Auxiliary\Build\vcvarsall.bat") },
    @{ Name = "atlbase.h";     Path = (Join-Path $msvcRoot "atlmfc\include\atlbase.h") },
    @{ Name = "atls.lib x64";  Path = (Join-Path $msvcRoot "atlmfc\lib\x64\atls.lib") },
    @{ Name = "atls.lib x86";  Path = (Join-Path $msvcRoot "atlmfc\lib\x86\atls.lib") },
    @{ Name = "msdia140.dll";  Path = (Join-Path $vs2022Path "DIA SDK\bin\amd64\msdia140.dll") }
)
foreach ($c in $vsChecks) {
    Write-Output ("  [{0}] {1}: {2}" -f ($(if (Test-Path $c.Path) { "OK" } else { "MISSING" }), $c.Name, $c.Path))
}

Write-Output "`n=== CHROMIUM vs_toolchain.py DRY-RUN ==="
$vsToolchainPy = Join-Path $m159Src "build\vs_toolchain.py"
$tcOutput = & python $vsToolchainPy get_toolchain_dir 2>&1
$tcExit = $LASTEXITCODE
foreach ($line in $tcOutput) {
    Write-Output ("  {0}" -f $line)
}
Write-Output ("  exit_code = {0}" -f $tcExit)

Write-Output "`n=== WINDOWS 11 SDK 10.0.28000.0 & DEBUGGERS PREFLIGHT ==="
$sdkPaths = @(
    "Include\10.0.28000.0\ucrt",
    "Include\10.0.28000.0\um",
    "Include\10.0.28000.0\shared",
    "Include\10.0.28000.0\winrt",
    "Include\10.0.28000.0\cppwinrt",
    "Lib\10.0.28000.0\ucrt\x64",
    "Lib\10.0.28000.0\um\x64",
    "Lib\10.0.28000.0\um\x64\comdlg32.lib",
    "Lib\10.0.28000.0\um\x64\gdi32.lib",
    "Lib\10.0.28000.0\um\x64\shell32.lib",
    "Lib\10.0.28000.0\um\x64\dbghelp.lib",
    "Lib\10.0.28000.0\ucrt\x86",
    "Lib\10.0.28000.0\um\x86",
    "Debuggers\x64\dbghelp.dll",
    "Debuggers\x64\cdb.exe",
    "Debuggers\x64\dbgeng.dll",
    "Debuggers\x64\dbgmodel.dll"
)
$sdkReady = $true
foreach ($rel in $sdkPaths) {
    $full = Join-Path $kitsRoot $rel
    $exists = Test-Path $full
    if (-not $exists) { $sdkReady = $false }
    Write-Output ("  [{0}] {1}" -f ($(if ($exists) { "OK" } else { "MISSING" }), $rel))
}

$dbgHelp = Join-Path $kitsRoot "Debuggers\x64\dbghelp.dll"
if (Test-Path $dbgHelp) {
    $dbgVer = (Get-Item $dbgHelp).VersionInfo.FileVersion
    Write-Output ("  dbghelp.dll version = {0} (required >= 10.0.26100.3323)" -f $dbgVer)
}

Write-Output "`n=== DISK FREE SPACE ==="
Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:' OR DeviceID='D:'" |
    ForEach-Object {
        Write-Output ("  {0} Free = {1:N2} GB / Size = {2:N2} GB" -f $_.DeviceID, ($_.FreeSpace / 1GB), ($_.Size / 1GB))
    }

Write-Output "`n=== SUMMARY ==="
Write-Output ("  SDK 10.0.28000.0 + Debuggers ready: {0}" -f $sdkReady)
if ($CheckOnly -and -not $sdkReady) {
    Write-Output "  Preflight complete (read-only): awaiting SDK 10.0.28000.0 installation authorization."
}
