# Local end-to-end verification script (Windows PowerShell)
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "=== 1. Backend Ruff Lint ===" -ForegroundColor Cyan
Push-Location "$repoRoot\backend"
.\.venv\Scripts\ruff.exe check app tests alembic

Write-Host "=== 2. Backend Pytest + Coverage ===" -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
Pop-Location

Write-Host "=== 3. Frontend Typecheck, Vitest, Build ===" -ForegroundColor Cyan
Push-Location "$repoRoot\frontend"
npm run typecheck
npm run test
npm run build
Pop-Location

Write-Host "=== 4. Docker Compose Config Validation ===" -ForegroundColor Cyan
Push-Location $repoRoot
docker compose config --quiet
Pop-Location

Write-Host "All local verification checks passed!" -ForegroundColor Green
