param(
  [switch]$Clean
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

if ($Clean) {
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue build, dist
}

python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python -m PyInstaller --noconfirm --clean tomato-clicker.spec

$ExePath = Join-Path $Root "dist\TomatoClicker.exe"
if (-not (Test-Path $ExePath)) {
  throw "Build failed: $ExePath was not created."
}

Write-Host "Built $ExePath"
