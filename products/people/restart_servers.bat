@echo off
echo ====================================
echo   DIGIDARA SERVER STATUS CHECK
echo ====================================
echo.

echo [1] Checking Port 5000...
netstat -ano | findstr :5000
echo.

echo [2] Checking Port 5173...
netstat -ano | findstr :5173
echo.

echo [3] Stopping servers bound to ports 5000 and 5173...
set "DD_PIDFILE=%TEMP%\digidara_ports.txt"
if exist "%DD_PIDFILE%" del "%DD_PIDFILE%" >nul 2>&1
for %%P in (5000 5173) do (
    for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R /C:":%%P .*LISTENING"') do echo %%A>>"%DD_PIDFILE%"
)
if exist "%DD_PIDFILE%" (
    for /f "usebackq" %%A in ("%DD_PIDFILE%") do (
        echo   Stopping PID %%A
        taskkill /F /PID %%A >nul 2>&1
    )
    del "%DD_PIDFILE%" >nul 2>&1
) else (
    echo   No listeners found on 5000 or 5173
)
timeout /t 2 /nobreak >nul
echo.

echo [4] Verifying Port 5000 is free...
netstat -ano | findstr :5000
if %errorlevel% neq 0 (
    echo ✓ Port 5000 is now FREE
) else (
    echo ✗ Port 5000 still in use - manual intervention needed
)
echo.

echo [5] Starting Flask Backend...
start "Flask Backend - Port 5000" cmd /k "cd /d %~dp0 && python backend\app.py"
timeout /t 3 /nobreak >nul
echo.

echo [6] Starting React Frontend...
start "React Frontend - Port 5173" cmd /k "cd /d %~dp0 && npm run dev"
echo.

echo ====================================
echo   SERVERS STARTING...
echo ====================================
echo.
echo ✅ Backend:  http://localhost:5000
echo ✅ Frontend: http://localhost:5173
echo.
echo Login Credentials (seeded from products\people\.env):
echo   Admin: admin@example.com / admin@1234
echo   Employees: numeric logins such as 1@company.com (provision them in
echo              Employees, Credentials screen)
echo.
echo Note: the Docker deployment serves the same app at http://localhost:8080
echo.
echo Wait 10 seconds then refresh your browser!
echo ====================================
pause
