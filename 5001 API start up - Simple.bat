@echo off
setlocal enabledelayedexpansion

echo ========================================
echo   Pipeline API Server - Simple Startup
echo ========================================
echo.

REM Set color for better visibility
color 0A

echo 🔧 Quick system check...
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python is not installed or not in PATH
    echo Please install Python 3.8+ and add it to your PATH
    pause
    exit /b 1
)

echo ✅ Python found: 
python --version
echo.

echo 📦 Installing/updating dependencies...
echo.

REM Install dependencies (create requirements.txt if missing)
if not exist "requirements.txt" (
    echo Creating requirements.txt...
    echo flask==3.0.0> requirements.txt
    echo flask-cors==4.0.0>> requirements.txt
    echo psycopg2-binary==2.9.9>> requirements.txt
    echo python-dotenv==1.0.0>> requirements.txt
)

pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ⚠️  Some dependencies may have failed to install
    echo Continuing anyway...
)

echo ✅ Dependencies ready
echo.

echo ⚠️  IMPORTANT: Please ensure PostgreSQL is running manually
echo   - Start PostgreSQL using pgAdmin, or
echo   - Use command: pg_ctl start -D "your_data_directory"
echo   - Or start the PostgreSQL Windows service manually
echo.

echo 🚀 Starting Pipeline API Server on port 5001...
echo.

REM Check if port 5001 is already in use
netstat -an | findstr ":5001 " >nul
if not errorlevel 1 (
    echo ⚠️  Port 5001 appears to be in use
    echo.
)

echo ========================================
echo   API Server Information
echo ========================================
echo Server URL:      http://localhost:5001
echo Database:        genesis_llm_1_0 (PostgreSQL)
echo.
echo Available Pages:
echo   - Main Analysis:     http://localhost:5001/
echo   - Frontend:          http://localhost:5001/pipeline_frontend.html
echo   - API Health:        http://localhost:5001/api/health
echo.
echo Press Ctrl+C to stop the server
echo ========================================
echo.

REM Start the API server
python pipeline_project_api.py

REM If we get here, the server has stopped
echo.
echo 🛑 API Server has stopped
echo.
echo Press any key to exit...
pause >nul
