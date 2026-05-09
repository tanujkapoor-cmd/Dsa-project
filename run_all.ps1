$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$frontendPath = Join-Path $projectRoot "frontend"

Write-Host ""
Write-Host "Starting QueryX..." -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path (Join-Path $frontendPath "node_modules"))) {
    Write-Host "Frontend dependencies not found. Installing npm packages..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList @(
        "-NoExit",
        "-Command",
        "Set-Location '$frontendPath'; npm install"
    )
    Write-Host "Wait for npm install to finish, then run run_all.ps1 again." -ForegroundColor Yellow
    exit 0
}

Write-Host "Starting Flask backend on http://127.0.0.1:5000" -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$projectRoot'; python -m backend.app"
)

Write-Host "Starting React frontend on http://localhost:5173" -ForegroundColor Green
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$frontendPath'; npm run dev"
)

Write-Host ""
Write-Host "QueryX is launching in separate terminals." -ForegroundColor Cyan
Write-Host "Open http://localhost:5173 after the frontend finishes starting." -ForegroundColor Cyan
Write-Host ""
