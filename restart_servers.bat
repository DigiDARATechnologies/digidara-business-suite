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

echo [3] Stopping ALL Node.js processes...
taskkill /F /IM node.exe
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
echo Login Credentials:
echo   Admin: admin@company.com / admin123
echo   Employee: employee@company.com / emp123
echo.
echo Wait 10 seconds then refresh your browser!
echo ====================================
pause
