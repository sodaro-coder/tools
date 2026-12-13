# Starts broker.ps1 inside the Xbox app's package as the current user (never elevated).
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^STUMF-Xbox-[0-9a-f]{32}$')][string]$PipeName,
    [Parameter(Mandatory = $true)][ValidatePattern('^[^"\r\n]+$')][string]$StateFile
)
$ErrorActionPreference = 'Stop'
$broker = Join-Path $PSScriptRoot 'broker.ps1'
$arguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $broker + '" -PipeName "' + $PipeName + '" -StateFile "' + $StateFile + '"'
$powershell = Join-Path $env:SystemRoot 'Sysnative\WindowsPowerShell\v1.0\powershell.exe'
if (-not (Test-Path -LiteralPath $powershell)) { $powershell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe' }
try {
    Invoke-CommandInDesktopPackage -PackageFamilyName 'Microsoft.GamingApp_8wekyb3d8bbwe' -AppId 'Microsoft.Xbox.App' -Command $powershell -Args $arguments -PreventBreakaway -ErrorAction Stop
} catch {
    $report = @{ done = $true; ready = $false; stage = 'launch'; error = [string]$_.Exception.Message }
    [IO.File]::WriteAllText($StateFile, ($report | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding $false))
    exit 1
}
