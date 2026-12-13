$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "STUMF's MODS FOR XBOX - complete Windows build" -ForegroundColor Cyan
Write-Host "Checking Python 3.11+..."

$Python = Get-Command py -ErrorAction SilentlyContinue
if (-not $Python) {
    throw "Python launcher 'py' was not found. Install Python 3.11 or newer from python.org."
}

py -3.11 -c "import sys; assert sys.version_info >= (3,11), sys.version"
if ($LASTEXITCODE -ne 0) { throw "Python 3.11 or newer is required." }

if (-not (Test-Path ".venv")) { py -3.11 -m venv .venv }
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$env:PATH = "$(Split-Path $VenvPython);$env:PATH"

if (-not (Test-Path "vendor\save-garage\engine\main.py")) {
    throw "Save Garage source submodule is missing. Run: git submodule update --init --recursive"
}

Write-Host "Installing isolated build dependencies..."
& $VenvPython -m pip install --disable-pip-version-check --upgrade pip pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }
& $VenvPython -m pip install --disable-pip-version-check -r "vendor\save-garage\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw "Could not install Save Garage build requirements." }

Write-Host "Building complete Save Garage editor from pinned upstream source..."
Push-Location "vendor\save-garage"
try {
    cmd /c scripts\build_windows.bat
    if ($LASTEXITCODE -ne 0) { throw "Save Garage build failed." }
} finally {
    Pop-Location
}
$SaveGarageExe = Join-Path $Root "vendor\save-garage\build_out\dist\SaveGarage\SaveGarage.exe"
if (-not (Test-Path $SaveGarageExe)) { throw "Save Garage executable is missing after build." }

Write-Host "Compiling STUMF application and tests..."
& $VenvPython -m compileall -q xboxlab tests run_stumf.py
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }

Write-Host "Running test suite..."
& $VenvPython -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed. Build cancelled." }

Write-Host "Building STUMF desktop executable..."
& $VenvPython -m PyInstaller --noconfirm --clean --onefile --windowed --name "STUMFs-MODS-FOR-XBOX" run_stumf.py
if ($LASTEXITCODE -ne 0) { throw "STUMF PyInstaller build failed." }

$Artifact = Join-Path $Root "dist\STUMFs-MODS-FOR-XBOX.exe"
if (-not (Test-Path $Artifact)) { throw "STUMF executable is missing." }

$Bundle = Join-Path $Root "dist\SaveGarage"
New-Item -ItemType Directory -Force -Path $Bundle | Out-Null
Copy-Item -Path (Join-Path (Split-Path $SaveGarageExe) "*") -Destination $Bundle -Recurse -Force
Copy-Item "vendor\save-garage\NOTICE" (Join-Path $Bundle "NOTICE") -Force
Copy-Item "vendor\save-garage\LICENSE" (Join-Path $Bundle "LICENSE") -Force
Copy-Item "vendor\save-garage\CREDITS.md" (Join-Path $Bundle "CREDITS.md") -Force

@'
STUMF's MODS FOR XBOX — Windows x64
1. Extract this complete folder.
2. Run STUMFs-MODS-FOR-XBOX.exe.
3. Open GTA VI Studio → OPEN FULL SAVE EDITOR.
4. Keep the SaveGarage folder beside the STUMF executable; do not move or delete it.
Save Garage is bundled as a separate, unmodified upstream component. Its full feature set and Xbox cloud workflow are provided by that component. Xbox cloud save editing is experimental and Windows-only. Back up saves first.
The STUMF companion and Save Garage may use significant memory together. On a 4 GB PC, close other applications before opening the editor.
Attribution: Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)
This independently built component is not an official Save Garage release and is not made, checked or supported by NotHGM.
See SaveGarage/NOTICE, SaveGarage/LICENSE and SaveGarage/CREDITS.md.
'@ | Set-Content -Encoding UTF8 (Join-Path $Root "dist\README_FIRST.txt")

Write-Host "Running packaged STUMF self-test..."
& $Artifact --self-test
if ($LASTEXITCODE -ne 0) { throw "Packaged executable self-test failed." }
if (-not (Test-Path (Join-Path $Bundle "SaveGarage.exe"))) { throw "Bundled Save Garage executable is missing." }

$Zip = Join-Path $Root "dist\STUMFs-MODS-FOR-XBOX-Windows-x64.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Root "dist\STUMFs-MODS-FOR-XBOX.exe"), $Bundle, (Join-Path $Root "dist\README_FIRST.txt") -DestinationPath $Zip -CompressionLevel Optimal

$Info = Get-Item $Artifact
$Hash = (Get-FileHash $Artifact -Algorithm SHA256).Hash
Write-Host ""
Write-Host "COMPLETE WORKSTATION BUILD COMPLETE" -ForegroundColor Green
Write-Host "Executable: $($Info.FullName)"
Write-Host "Bundle: $Bundle"
Write-Host "Portable ZIP: $Zip"
Write-Host "STUMF SHA-256: $Hash"
Write-Host "CI and packaging tests do not replace a live Xbox account / console test or a physical 4 GB laptop performance test."
