$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Update SECRET_KEY before production use."
}

$PythonExe = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at .venv. Create it with: python -m venv .venv"
}

Write-Host "LAN URLs for Android / other devices:"
& $PythonExe "scripts\get_lan_ip.py"
Write-Host "Starting OncoCircle AI on http://0.0.0.0:8000 ..."
& $PythonExe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
