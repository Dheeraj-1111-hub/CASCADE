# One-click launch script for CASCADE (FastAPI API + built React dashboard on http://127.0.0.1:8000)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Starting CASCADE Resilience Intelligence Engine at http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Set-Location "$root\backend"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
