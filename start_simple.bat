@echo off
echo ========================================
echo Pipeline Route Management System
echo ========================================
echo.

echo Checking database configuration...
echo Please ensure PostgreSQL is running on port 5432
echo Database: genesis_llm_1_0
echo.

echo ========================================
echo Starting API Server...
echo ========================================
echo API Server: http://localhost:5000
echo.
echo Available Pages:
echo - Data Entry: pipeline_frontend.html
echo - Dashboard: dashboard_fresh.html  
echo - Overview: pipeline_overview.html
echo.
echo Press Ctrl+C to stop the server
echo.

python pipeline_project_api.py

pause
