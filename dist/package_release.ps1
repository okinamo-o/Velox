<#
.SYNOPSIS
    Packages Velox Browser for distribution (Installer, Portable Zip, Signed v2 Manifest).
#>

param(
    [string]$VeloxVersion = "",
    [string]$ChromiumVersion = "",
    [string]$SrcDir = "D:\Velox\src",
    [string]$DistDir = "D:\Velox\dist",
    [string]$BuildOutDir = "out\Default",
    [switch]$Rebuild,
    [switch]$AllowSelfSignedDevCert,
    [string]$ExpectedCertSha256 = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($env:VELOX_MANIFEST_SIGNING_CERT_THUMBPRINT)) {
    throw "Set VELOX_MANIFEST_SIGNING_CERT_THUMBPRINT before packaging a release. See docs/manifest-signing.md."
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VeloxVersionFile = Join-Path $RepoRoot "VELOX_VERSION"
$ChromeVersionFile = Join-Path $SrcDir "chrome\VERSION"
$LastChangeFile = Join-Path $SrcDir "build\util\LASTCHANGE"

function Read-KvFile([string]$Path) {
    $map = @{}
    foreach ($line in Get-Content -LiteralPath $Path -Encoding UTF8) {
        $trimmed = $line.Trim()
        if ($trimmed -and !$trimmed.StartsWith("#") -and $trimmed.Contains("=")) {
            $k, $v = $trimmed -split "=", 2
            $map[$k.Trim()] = $v.Trim()
        }
    }
    return $map
}

$vv = Read-KvFile $VeloxVersionFile
$cv = Read-KvFile $ChromeVersionFile
$lc = Read-KvFile $LastChangeFile

if ([string]::IsNullOrWhiteSpace($VeloxVersion)) {
    $VeloxVersion = "{0}.{1}.{2}" -f $vv["VELOX_MAJOR"], $vv["VELOX_MINOR"], $vv["VELOX_PATCH"]
}
if ([string]::IsNullOrWhiteSpace($ChromiumVersion)) {
    $ChromiumVersion = "{0}.{1}.{2}.{3}" -f $cv["MAJOR"], $cv["MINOR"], $cv["BUILD"], $cv["PATCH"]
}
$ChromiumRevision = if ($lc["LASTCHANGE"]) { ($lc["LASTCHANGE"] -split "-", 2)[0] } else { $vv["CHROMIUM_UPSTREAM_COMMIT"] }
$VeloxChannel = if ($vv["VELOX_CHANNEL"]) { $vv["VELOX_CHANNEL"] } else { "experimental" }
$VeloxCommit = (& git -C $RepoRoot rev-parse --short=12 HEAD).Trim()

Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "       VELOX BROWSER RELEASE PACKAGER        " -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "Velox Version    : $VeloxVersion ($VeloxChannel @ $VeloxCommit)" -ForegroundColor Yellow
Write-Host "Chromium Engine  : $ChromiumVersion ($ChromiumRevision)" -ForegroundColor Yellow
Write-Host "Dist Dir         : $DistDir" -ForegroundColor Yellow

if (!(Test-Path $DistDir)) {
    New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
}

# 1. Build mini_installer if requested or missing
$InstallerSrc = Join-Path $SrcDir "$BuildOutDir\mini_installer.exe"
if ($Rebuild -or !(Test-Path $InstallerSrc)) {
    Write-Host "`n[*] Building mini_installer.exe with autoninja..." -ForegroundColor Green
    Push-Location $SrcDir
    try {
        & autoninja -j 16 -C $BuildOutDir mini_installer
        if ($LASTEXITCODE -ne 0) {
            throw "Build failed with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
}

# 2. Verify Authenticode signature strictly (fail closed by default; allow dev cert ONLY if requested)
$SignatureVerifier = Join-Path $RepoRoot "scripts\sign_binaries.py"
$VerifyArgs = @($SignatureVerifier, "--verify-only", "--expected-publisher", "VELOX", "--require-all-targets")
if ($AllowSelfSignedDevCert) {
    $VerifyArgs += "--allow-self-signed"
}
if (![string]::IsNullOrWhiteSpace($ExpectedCertSha256)) {
    $VerifyArgs += @("--expected-cert-sha256", $ExpectedCertSha256)
}
& python @VerifyArgs
if ($LASTEXITCODE -ne 0) {
    throw "Release packaging stopped because one or more binaries failed Authenticode verification."
}

# 3. Stage VeloxSetup.exe
$SetupTarget = Join-Path $DistDir "VeloxSetup.exe"
Copy-Item $InstallerSrc $SetupTarget -Force
$SetupHash = (Get-FileHash -Algorithm SHA256 $SetupTarget).Hash
$SetupSize = (Get-Item $SetupTarget).Length

# 4. Create Portable Zip
$AppDir = Join-Path $env:LOCALAPPDATA "Velox\Application"
$PortableZip = Join-Path $DistDir "Velox-v$VeloxVersion-Portable-x64.zip"
$ZipHash = ""

if (Test-Path $AppDir) {
    if (Test-Path $PortableZip) {
        Remove-Item $PortableZip -Force
    }
    $TempPortable = Join-Path $env:TEMP ("Velox-Portable-Staging-" + [Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $TempPortable | Out-Null
    try {
        Copy-Item "$AppDir\*" -Destination $TempPortable -Recurse -Exclude "*.log","*.dmp","*.old","old_*","*.old_*","mini_installer.exe","velox_installer.exe" -Force
        Get-ChildItem -Path $TempPortable -Directory | Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' -and $_.Name -ne $ChromiumVersion } | Remove-Item -Recurse -Force
        $PortableInstallerCache = Join-Path $TempPortable "$ChromiumVersion\Installer"
        if (Test-Path $PortableInstallerCache) { Remove-Item $PortableInstallerCache -Recurse -Force }
        Get-ChildItem -Path $TempPortable -Recurse -File -ErrorAction SilentlyContinue | Where-Object {
            $_.Name -like "old_*" -or $_.Name -like "*.old*" -or $_.Name -eq "mini_installer.exe" -or $_.Name -eq "velox_installer.exe"
        } | Remove-Item -Force -ErrorAction SilentlyContinue
        $RootManifest = Join-Path $TempPortable "$ChromiumVersion.manifest"
        if (Test-Path $RootManifest) { Remove-Item $RootManifest -Force }
        Compress-Archive -Path "$TempPortable\*" -DestinationPath $PortableZip -CompressionLevel Optimal
        $ZipHash = (Get-FileHash -Algorithm SHA256 $PortableZip).Hash
    } finally {
        Remove-Item $TempPortable -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# 5. Generate & Sign Schema v2 Auto-Update Manifest
$VersionManifest = Join-Path $DistDir "version.json"
$TagName = "v$VeloxVersion"
$ManifestData = [ordered]@{
    schema_version    = 2
    product           = "Velox Browser"
    velox_version     = $VeloxVersion
    chromium_version  = $ChromiumVersion
    chromium_revision = $ChromiumRevision
    velox_commit      = $VeloxCommit
    channel           = $VeloxChannel
    release_date      = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    installer         = [ordered]@{
        filename     = "VeloxSetup.exe"
        sha256       = $SetupHash
        size_bytes   = $SetupSize
        download_url = "https://github.com/okinamo-o/Velox/releases/download/$TagName/VeloxSetup.exe"
        signature    = ""
    }
    portable          = [ordered]@{
        filename     = "Velox-v$VeloxVersion-Portable-x64.zip"
        sha256       = $ZipHash
        download_url = "https://github.com/okinamo-o/Velox/releases/download/$TagName/Velox-v$VeloxVersion-Portable-x64.zip"
        signature    = ""
    }
    notes             = @(
        "Truthful version separation: Velox $VeloxVersion on Chromium $ChromiumVersion",
        "RSA-2048 signed schema v2 manifest covering both installer and portable artifacts",
        "Strict Authenticode + SHA-256 certificate pinning verification"
    )
}

$ManifestJson = (ConvertTo-Json -InputObject $ManifestData -Depth 10) -replace "`r`n", "`n"
[System.IO.File]::WriteAllText($VersionManifest, $ManifestJson, [System.Text.UTF8Encoding]::new($false))
& (Join-Path $RepoRoot "scripts\sign_release_manifest.ps1") -ManifestPath $VersionManifest

$WebsiteManifest = Join-Path $DistDir "website\version.json"
if (Test-Path (Split-Path $WebsiteManifest -Parent)) {
    Copy-Item -LiteralPath $VersionManifest -Destination $WebsiteManifest -Force
}

Write-Host "[OK] Signed v2 manifest written to: $VersionManifest" -ForegroundColor Green
