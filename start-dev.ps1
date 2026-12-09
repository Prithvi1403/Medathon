# TumorTwin 4D — Windows Development Startup Script
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"

Write-Host "Starting TumorTwin 4D Backend (FastAPI on http://127.0.0.1:8000)..." -ForegroundColor Cyan
$BackendProc = Start-Process -FilePath (Join-Path $BackendDir ".venv\Scripts\python.exe") `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "Starting TumorTwin 4D Frontend (Vite on http://127.0.0.1:5173)..." -ForegroundColor Cyan
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host "Both services started. Press Ctrl+C to stop." -ForegroundColor Green
try {
    Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
} finally {
    if (!$BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if (!$FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue }
}
