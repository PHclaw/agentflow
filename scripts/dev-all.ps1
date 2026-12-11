# AgentFlow One-click Dev Script (Windows PowerShell)
# Usage: .\scripts\dev-all.ps1
# If blocked by execution policy, run: powershell -ExecutionPolicy Bypass -File .\scripts\dev-all.ps1

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPy = Join-Path $VenvDir "Scripts\python.exe"

# 1. Check dependencies
if (-not (Test-Path $VenvPy)) {
    Write-Host "[ERROR] Backend virtual environment not found." -ForegroundColor Red
    Write-Host "Please run: cd backend; python -m venv .venv; .\.venv\Scripts\activate; pip install -r requirements-lite.txt" -ForegroundColor Yellow
    exit 1
}
if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "[ERROR] Frontend dependencies not installed." -ForegroundColor Red
    Write-Host "Please run: cd frontend; npm install" -ForegroundColor Yellow
    exit 1
}

# 2. Check ports
$ports = @(8001, 5173)
foreach ($port in $ports) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $pidVal = $conn[0].OwningProcess
        $proc = Get-Process -Id $pidVal -ErrorAction SilentlyContinue
        Write-Host "[ERROR] Port $port is already in use! Process: $($proc.ProcessName), PID: $pidVal" -ForegroundColor Red
        exit 1
    }
}

Write-Host "Environment checks passed. Starting services..." -ForegroundColor Green

# 3. Start processes (使用绝对路径)
$backendJob = Start-Job -ScriptBlock {
    param($dir, $pyExe)
    Set-Location $dir
    & $pyExe -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload 2>&1
} -ArgumentList $BackendDir, $VenvPy

$frontendJob = Start-Job -ScriptBlock {
    param($dir)
    Set-Location $dir
    npm run dev 2>&1
} -ArgumentList $FrontendDir

Write-Host "Press Ctrl+C to stop all services`n" -ForegroundColor Yellow

# 4. Stream logs
try {
    while ($true) {
        $bOut = Receive-Job -Job $backendJob -Keep 2>&1
        if ($bOut) {
            foreach ($line in $bOut) { Write-Host "[backend] $line" -ForegroundColor Cyan }
            Receive-Job -Job $backendJob | Out-Null
        }

        $fOut = Receive-Job -Job $frontendJob -Keep 2>&1
        if ($fOut) {
            foreach ($line in $fOut) { Write-Host "[frontend] $line" -ForegroundColor Green }
            Receive-Job -Job $frontendJob | Out-Null
        }
        Start-Sleep -Milliseconds 500
    }
}
finally {
    # 5. Cleanup: Kill processes listening on the ports
    Write-Host "`nStopping all services..." -ForegroundColor Yellow
    foreach ($port in $ports) {
        $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if ($conn) {
            foreach ($c in $conn) {
                taskkill /T /F /PID $c.OwningProcess 2>&1 | Out-Null
            }
        }
    }
    Stop-Job -Job $backendJob, $frontendJob -ErrorAction SilentlyContinue
    Remove-Job -Job $backendJob, $frontendJob -Force -ErrorAction SilentlyContinue
    Write-Host "All services stopped." -ForegroundColor Green
}