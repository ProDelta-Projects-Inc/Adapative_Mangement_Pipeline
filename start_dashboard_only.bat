@echo off
echo ========================================
echo   Pipeline Dashboard (OpenLayers)
echo ========================================
echo.

echo Starting Dashboard Server on port 5002...
echo (Make sure your API server is running on port 5001)
echo.

python dashboard_server.py

pause
