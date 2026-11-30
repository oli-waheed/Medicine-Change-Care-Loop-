<#
Starts the app: the backend and the frontend in their own windows, then the browser.

    .\start.bat          double-click, or run it, and choose
    .\start.bat demo     review cases from the newest real change (tools\make_real_demo.py)
    .\start.bat real     the real-data database (Source History, release checks, catalogue)
    .\start.bat test     the synthetic test database

Close the two windows (or press Ctrl+C in them) to stop the app.
#>
param([ValidateSet("demo", "real", "test")][string]$Mode)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$shell = (Get-Process -Id $PID).Path

foreach ($tool in "python", "npm") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Write-Host "$tool was not found. Install it first (see README, 'Getting Started')." -ForegroundColor Red
        Read-Host "Press Enter to close"
        exit 1
    }
}

if (-not $Mode) {
    Write-Host ""
    Write-Host "Medicine Change Care Loop - which data?"
    Write-Host "  1  Demo: review cases from the newest real Fimea change"
    Write-Host "  2  Real data: Source History, release checks and the full catalogue"
    Write-Host "  3  Test data: the synthetic fixtures"
    $choice = Read-Host "Choose 1, 2 or 3 (Enter = 1)"
    $Mode = @{ "" = "demo"; "1" = "demo"; "2" = "real"; "3" = "test" }[$choice]
    if (-not $Mode) { Write-Host "Unknown choice: $choice" -ForegroundColor Red; exit 1 }
}

$backend = switch ($Mode) {
    "demo" {
        "Set-Location '$root\backend'; python tools\make_real_demo.py --offline"
    }
    "real" {
        if (-not (Test-Path "$root\backend\data\real\real.sqlite3")) {
            Write-Host "No real-data database yet; the backend creates it, then use 'Check for new Fimea release' on About the Data." -ForegroundColor Yellow
        }
        "Set-Location '$root'; " +
        "`$env:DATABASE_URL = 'sqlite:///backend/data/real/real.sqlite3'; " +
        "`$env:SOURCE_RELEASE_STORAGE_DIR = 'backend/data/real/source-releases'; " +
        "python -m uvicorn backend.src.main:app"
    }
    "test" {
        "Set-Location '$root'; python -m uvicorn backend.src.main:app"
    }
}
$frontend = "Set-Location '$root\frontend'; " +
    "if (-not (Test-Path node_modules)) { npm install }; npm run dev"

Write-Host "Starting the backend ($Mode) and the frontend in two new windows ..."
Start-Process $shell -ArgumentList "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'Backend ($Mode)'; $backend"
Start-Process $shell -ArgumentList "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'Frontend'; $frontend"

Write-Host "Waiting for the app (the first demo build can take a few minutes) ..."
$ready = $false
for ($i = 0; $i -lt 300 -and -not $ready; $i++) {
    Start-Sleep -Seconds 2
    try {
        Invoke-WebRequest "http://127.0.0.1:8000/health" -UseBasicParsing -TimeoutSec 3 | Out-Null
        Invoke-WebRequest "http://localhost:5173" -UseBasicParsing -TimeoutSec 3 | Out-Null
        $ready = $true
    } catch { }
}
if ($ready) {
    Start-Process "http://localhost:5173"
    Write-Host "The app is open at http://localhost:5173" -ForegroundColor Green
} else {
    Write-Host "The app did not answer yet. Check the two windows for messages, then open http://localhost:5173" -ForegroundColor Yellow
}
