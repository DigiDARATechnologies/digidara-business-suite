# Digidara Backend Restart Script
# Kills any process holding port 8000 and starts main.py with auto-reload including .env

$port = 8000

Write-Host "[restart] Checking for processes listening on port $port..." -ForegroundColor Cyan

$connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($connections) {
    foreach ($conn in $connections) {
        $pidToKill = $conn.OwningProcess
        if ($pidToKill -gt 0) {
            $p = Get-Process -Id $pidToKill -ErrorAction SilentlyContinue
            $pName = if ($p) { $p.ProcessName } else { "Unknown" }
            Write-Host "[restart] Terminating existing process $pName (PID $pidToKill) on port $port..." -ForegroundColor Yellow
            Stop-Process -Id $pidToKill -Force -ErrorAction SilentlyContinue
        }
    }
    Start-Sleep -Milliseconds 800
} else {
    Write-Host "[restart] Port $port is free." -ForegroundColor Green
}

# Also ensure any lingering python main.py background forks are cleared
$stalePy = Get-CimInstance Win32_Process -Filter "Name like '%python%' and CommandLine like '%main.py%'" -ErrorAction SilentlyContinue
foreach ($sp in $stalePy) {
    if ($sp.ProcessId -ne $PID) {
        Write-Host "[restart] Cleaning up lingering backend process PID $($sp.ProcessId)..." -ForegroundColor Yellow
        Stop-Process -Id $sp.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "[restart] Starting backend with virtual environment..." -ForegroundColor Cyan
& .\venv\Scripts\python.exe main.py