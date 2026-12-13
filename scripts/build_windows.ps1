$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "STUMF's MODS FOR XBOX - Windows build" -ForegroundColor Cyan
Write-Host "Checking Python 3.11+..."

$Python = Get-Command py -ErrorAction SilentlyContinue
if (-not $Python) {
    throw "Python launcher 'py' was not found. Install Python 3.11 or newer from python.org."
}

py -3.11 -c "import sys; assert sys.version_info >= (3,11), sys.version"
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.11 or newer is required."
}

if (-not (Test-Path ".venv")) {
    py -3.11 -m venv .venv
}
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"

Write-Host "Installing isolated build dependency..."
& $VenvPython -m pip install --disable-pip-version-check --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }

Write-Host "Compiling source and tests..."
& $VenvPython -m compileall -q xboxlab tests run_stumf.py
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }

Write-Host "Running test suite..."
& $VenvPython -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed. Build cancelled." }

Write-Host "Building portable executable..."
& $VenvPython -m PyInstaller --noconfirm --clean --onefile --windowed --name "STUMFs-MODS-FOR-XBOX" run_stumf.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

$Artifact = Join-Path $Root "dist\STUMFs-MODS-FOR-XBOX.exe"
if (-not (Test-Path $Artifact)) { throw "Build reported success but executable is missing." }

Write-Host "Running packaged application self-test..."
& $Artifact --self-test
if ($LASTEXITCODE -ne 0) { throw "Packaged executable self-test failed." }

$Info = Get-Item $Artifact
$Hash = (Get-FileHash $Artifact -Algorithm SHA256).Hash
Write-Host ""
Write-Host "BUILD COMPLETE" -ForegroundColor Green
Write-Host "File: $($Info.FullName)"
Write-Host "Size: $([math]::Round($Info.Length / 1MB, 2)) MB"
Write-Host "SHA-256: $Hash"
Write-Host "This is a local build; test it on the target 4 GB laptop before relying on it."
