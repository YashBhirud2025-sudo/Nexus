param(
    [switch]$Tls
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    throw "Virtual environment not found at $PythonExe"
}

if ($Tls) {
    $env:NEXUS_TLS_ENABLED = "true"
}

Write-Host "[NEXUS] Starting Windows host agent..." -ForegroundColor Green
& $PythonExe -m host.app.main
