@echo off
echo ========================================
echo   Pipeline Dashboard Startup Script
echo ========================================
echo.

echo Your existing API Server should be running on port 5001...
echo.
echo Starting Dashboard Server on port 5002...
start "Dashboard Server" cmd /k "python dashboard_server.py"

echo.
echo ========================================
echo   Dashboard Server Started!
echo ========================================
echo.
echo API Server:       http://localhost:5001 (existing)
echo Dashboard:        http://localhost:5002
echo.
echo Press any key to open dashboard in browser...
pause > nul

echo Opening dashboard in default browser...
start http://localhost:5002

echo.
echo Both servers are running in separate windows.
echo Close those windows to stop the servers.
echo.
pause
