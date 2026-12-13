$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
Write-Host "STUMF's Mods for Xbox - Windows build" -ForegroundColor Magenta

if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Install Python 3.11 or newer from python.org first." }
py -3.11 -c "import sys; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11 or newer is required." }
if (-not (Test-Path ".venv")) { py -3.11 -m venv .venv }
$Py = Join-Path $Root ".venv\Scripts\python.exe"

& $Py -m pip install --disable-pip-version-check --upgrade pip pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }

Write-Host "Running tests..."
& $Py -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { throw "Tests failed. Build cancelled." }

Write-Host "Building the app..."
& $Py -m PyInstaller --noconfirm --clean --onefile --windowed --name "STUMFs-Mods-for-Xbox" `
    --icon NONE `
    --add-data "xboxlab\web;xboxlab\web" `
    --add-data "xboxlab\data;xboxlab\data" `
    --add-data "xboxlab\xbox\broker.ps1;xboxlab\xbox" `
    --add-data "xboxlab\xbox\launch.ps1;xboxlab\xbox" `
    --add-data "research;research" `
    run_stumf.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

$Exe = Join-Path $Root "dist\STUMFs-Mods-for-Xbox.exe"
& $Exe --self-test
if ($LASTEXITCODE -ne 0) { throw "Packaged self-test failed." }

$Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash
Write-Host ""
Write-Host "Built: $Exe" -ForegroundColor Green
Write-Host "SHA-256: $Hash"
