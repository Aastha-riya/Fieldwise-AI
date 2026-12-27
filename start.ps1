# FIELDWISE AI — Windows Localhost Startup Script (Python 3.15.3)
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "[!] Virtual environment not found. Creating with Python 3.15.3..." -ForegroundColor Yellow
    python -m venv .venv
    & ".venv\Scripts\python.exe" -m pip install --upgrade pip
    & ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[!] Created .env from .env.example. Add your GROQ_API_KEY before using LLM features." -ForegroundColor Yellow
}

$Port = if ($env:PORT) { $env:PORT } else { "8000" }
Write-Host ""
Write-Host "Starting FIELDWISE AI backend on http://127.0.0.1:$Port" -ForegroundColor Cyan
Write-Host "  API Docs : http://127.0.0.1:$Port/api/docs" -ForegroundColor Green
Write-Host "  Health   : http://127.0.0.1:$Port/api/health" -ForegroundColor Green
if (Test-Path "frontend\dist\index.html") {
    Write-Host "  Web UI   : http://127.0.0.1:$Port/" -ForegroundColor Green
}
Write-Host "Press Ctrl+C to stop." -ForegroundColor DarkGray
Write-Host ""

& ".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port $Port --reload
