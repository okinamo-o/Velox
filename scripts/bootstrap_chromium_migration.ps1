<#
.SYNOPSIS
    Prepares a separate parallel Chromium checkout for upgrading Velox without
    disturbing the working d:\Velox\src baseline.
#>

param(
    [string]$TargetTag = "159.0.8154.59",
    [string]$TargetDir = "D:\Velox\chromium-159",
    [switch]$SkipGclientSync
)

$ErrorActionPreference = "Stop"

$DriveLetter = (Split-Path -Qualifier $TargetDir).TrimEnd(":")
$Drive = Get-PSDrive -Name $DriveLetter
$FreeGB = [math]::Round($Drive.Free / 1GB, 1)
Write-Host "Free space on ${DriveLetter}: = $FreeGB GB"
if ($FreeGB -lt 100) {
    throw "At least 100 GB free space on ${DriveLetter}: is required (found $FreeGB GB)."
}

if (!(Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
}

$GclientPath = Join-Path $TargetDir ".gclient"
$GclientContent = @"
solutions = [
  {
    "name": "src",
    "url": "https://chromium.googlesource.com/chromium/src.git",
    "managed": False,
    "custom_deps": {},
    "custom_vars": {},
  },
]
target_os = ['win']
"@
[System.IO.File]::WriteAllText($GclientPath, $GclientContent, [System.Text.UTF8Encoding]::new($false))

$SrcDir = Join-Path $TargetDir "src"
if (!(Test-Path (Join-Path $SrcDir ".git"))) {
    Write-Host "Cloning Chromium $TargetTag (shallow) into $SrcDir ..." -ForegroundColor Cyan
    & git clone --depth 1 --branch $TargetTag https://chromium.googlesource.com/chromium/src.git $SrcDir
    if ($LASTEXITCODE -ne 0) {
        throw "git clone failed with exit code $LASTEXITCODE"
    }
} else {
    Write-Host "Existing git checkout detected at $SrcDir" -ForegroundColor Yellow
}

$Major = ($TargetTag -split "\.")[0]
$BranchName = "velox-$Major-migration"
$ExistingBranch = ((& git -C $SrcDir branch --list $BranchName) -join "").Trim()
if (!$ExistingBranch) {
    & git -C $SrcDir checkout -b $BranchName
    if ($LASTEXITCODE -ne 0) {
        throw "git checkout -b $BranchName failed."
    }
}

$HeadCommit = (& git -C $SrcDir rev-parse HEAD).Trim()
Write-Host "Chromium $TargetTag checked out at $SrcDir (commit=$HeadCommit, branch=$BranchName)" -ForegroundColor Green

if (!$SkipGclientSync) {
    Push-Location $TargetDir
    try {
        & gclient sync --with_branch_heads --with_tags --nohooks -j 8
        if ($LASTEXITCODE -ne 0) { throw "gclient sync failed." }
        & gclient runhooks
        if ($LASTEXITCODE -ne 0) { throw "gclient runhooks failed." }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "Skipped gclient sync (-SkipGclientSync)." -ForegroundColor Yellow
}
