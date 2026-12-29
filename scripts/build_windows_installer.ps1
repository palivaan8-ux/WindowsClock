#Requires -Version 5.1
<#
.SYNOPSIS
Build the portable Clock.exe and the Inno Setup installer.

.DESCRIPTION
Requires the build dependencies from requirements-build.txt and Inno Setup 6.
The script regenerates the Windows icon, bundles Clock.exe with PyInstaller,
then compiles installer\Clock.iss with ISCC.exe. Outputs land in dist\.
#>
[CmdletBinding()]
param(
    [string]$Python = "",
    [string]$Iscc = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repoRoot

if (-not $Python) {
    $Python = Join-Path $repoRoot ".venv\Scripts\python.exe"
}
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python interpreter not found at '$Python'. Create .venv and install requirements-build.txt first, or pass -Python."
}

if (-not $Iscc) {
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    $Iscc = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}
if (-not $Iscc -or -not (Test-Path -LiteralPath $Iscc)) {
    throw "Inno Setup 6 compiler (ISCC.exe) was not found. Install Inno Setup 6 or pass -Iscc."
}

& $Python "scripts\generate_app_icon.py"
if ($LASTEXITCODE -ne 0) {
    throw "Icon generation failed with exit code $LASTEXITCODE."
}

$iconPath = Join-Path $repoRoot "assets\icons\app_clock.ico"
$assetsPath = Join-Path $repoRoot "assets"
$versionInfoPath = Join-Path $repoRoot "packaging\Clock.version_info.txt"
$entryPoint = Join-Path $repoRoot "main.py"

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "Clock" `
    --icon $iconPath `
    --add-data "$assetsPath;assets" `
    --version-file $versionInfoPath `
    --distpath "dist" `
    --workpath "build\pyinstaller" `
    --specpath "build\pyinstaller" `
    $entryPoint
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

& $Iscc "installer\Clock.iss"
if ($LASTEXITCODE -ne 0) {
    throw "Inno Setup compilation failed with exit code $LASTEXITCODE."
}

$portable = Join-Path $repoRoot "dist\Clock.exe"
$installer = Join-Path $repoRoot "dist\Clock-Setup-1.0.1.exe"
if (-not (Test-Path -LiteralPath $portable) -or -not (Test-Path -LiteralPath $installer)) {
    throw "Build completed without producing both expected artifacts."
}
Write-Host "Built: $portable"
Write-Host "Built: $installer"
