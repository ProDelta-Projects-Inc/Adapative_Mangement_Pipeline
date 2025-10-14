@echo off
setlocal enabledelayedexpansion

echo ========================================
echo   Pipeline API Server Startup (Port 5001)
echo ========================================
echo.

REM Set color for better visibility
color 0A

echo 🔧 Checking system requirements...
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

REM Check if pip is available
pip --version >nul 2>&1
if errorlevel 1 (
    echo ❌ pip is not available
    echo Please ensure pip is installed with Python
    pause
    exit /b 1
)

echo ✅ pip found: 
pip --version
echo.

echo 🗄️  Checking PostgreSQL...
echo.

REM First, let's find all PostgreSQL services
echo Scanning for PostgreSQL services...
set PG_SERVICE=
set PG_FOUND=0

REM Check common PostgreSQL service names
for %%s in (postgresql-x64-16 postgresql-x64-15 postgresql-x64-14 postgresql-x64-13 postgresql-x64-12 postgresql PostgreSQL) do (
    sc query "%%s" >nul 2>&1
    if not errorlevel 1 (
        set PG_SERVICE=%%s
        set PG_FOUND=1
        echo ✅ Found PostgreSQL service: %%s
        goto :pg_service_found
    )
)

:pg_service_found
if !PG_FOUND! equ 0 (
    echo ⚠️  No PostgreSQL Windows service found
    echo.
    echo This could mean:
    echo   1. PostgreSQL is installed but not as a Windows service
    echo   2. PostgreSQL is not installed
    echo   3. PostgreSQL is installed with a custom service name
    echo.
    echo 🔍 Let's check for PostgreSQL installation...
    
    REM Check if PostgreSQL is installed by looking for common paths
    set PG_INSTALLED=0
    if exist "C:\Program Files\PostgreSQL" (
        echo ✅ Found PostgreSQL installation in C:\Program Files\PostgreSQL
        set PG_INSTALLED=1
    )
    if exist "C:\PostgreSQL" (
        echo ✅ Found PostgreSQL installation in C:\PostgreSQL
        set PG_INSTALLED=1
    )
    
    REM Check if psql command is available
    psql --version >nul 2>&1
    if not errorlevel 1 (
        echo ✅ PostgreSQL client (psql) is available in PATH
        set PG_INSTALLED=1
    )
    
    if !PG_INSTALLED! equ 0 (
        echo ❌ PostgreSQL does not appear to be installed
        echo.
        echo Please install PostgreSQL from: https://www.postgresql.org/download/windows/
        echo.
        choice /C YN /M "Do you want to continue without PostgreSQL checks? (Y/N)"
        if errorlevel 2 (
            echo Startup cancelled by user
            pause
            exit /b 1
        )
        echo ⚠️  Continuing without PostgreSQL - API may fail to connect to database
        goto :skip_pg_service
    ) else (
        echo.
        echo 📋 PostgreSQL Options:
        echo   1. Start PostgreSQL manually (if installed as standalone)
        echo   2. Continue and let the API handle connection errors
        echo   3. Cancel and configure PostgreSQL service
        echo.
        choice /C 123 /M "Choose option (1/2/3)"
        if errorlevel 3 (
            echo.
            echo To configure PostgreSQL as a Windows service:
            echo   1. Open Command Prompt as Administrator
            echo   2. Navigate to PostgreSQL bin directory
            echo   3. Run: pg_ctl register -N "postgresql" -D "C:\path\to\data"
            echo.
            pause
            exit /b 1
        )
        if errorlevel 2 (
            echo ⚠️  Continuing without PostgreSQL service management
            goto :skip_pg_service
        )
        if errorlevel 1 (
            echo.
            echo 🚀 Please start PostgreSQL manually in another window
            echo Common commands:
            echo   - pg_ctl start -D "C:\Program Files\PostgreSQL\[version]\data"
            echo   - Or use pgAdmin to start the server
            echo.
            pause
            goto :skip_pg_service
        )
    )
) else (
    REM PostgreSQL service found, check its status
    for /f "tokens=3 delims=: " %%H in ('sc query "!PG_SERVICE!" ^| findstr "STATE"') do (
        set "PG_STATUS=%%H"
    )
    
    echo Current PostgreSQL status: !PG_STATUS!
    
    if "!PG_STATUS!" neq "RUNNING" (
        echo 🚀 Starting PostgreSQL service...
        net start "!PG_SERVICE!"
        if errorlevel 1 (
            echo ❌ Failed to start PostgreSQL service
            echo This might require Administrator privileges
            echo.
            choice /C YN /M "Do you want to continue anyway? (Y/N)"
            if errorlevel 2 (
                echo Startup cancelled by user
                pause
                exit /b 1
            )
            echo ⚠️  Continuing - please start PostgreSQL manually if needed
        ) else (
            echo ✅ PostgreSQL service started successfully
        )
    ) else (
        echo ✅ PostgreSQL is already running
    )
)

:skip_pg_service

echo.
echo 📦 Checking Python dependencies...
echo.

REM Check if requirements.txt exists
if not exist "requirements.txt" (
    echo ⚠️  requirements.txt not found
    echo Creating basic requirements file...
    echo flask==3.0.0> requirements.txt
    echo flask-cors==4.0.0>> requirements.txt
    echo psycopg2-binary==2.9.9>> requirements.txt
    echo python-dotenv==1.0.0>> requirements.txt
)

REM Install/update dependencies
echo Installing/updating Python dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ❌ Failed to install dependencies
    echo Please check your internet connection and try again
    pause
    exit /b 1
)

echo ✅ Dependencies installed successfully
echo.

echo 🔌 Testing database connection...
echo.

REM Test database connection
python -c "import psycopg2; conn = psycopg2.connect(host='localhost', database='genesis_llm_1_0', user='postgres', password=''); print('✅ Database connection successful'); conn.close()" 2>nul
if errorlevel 1 (
    echo ⚠️  Database connection test failed
    echo Please ensure:
    echo   - PostgreSQL is running on localhost:5432
    echo   - Database 'genesis_llm_1_0' exists
    echo   - User 'postgres' has access (check password if needed)
    echo.
    echo Continuing anyway - the API will show connection errors if needed...
) else (
    echo ✅ Database connection test passed
)

echo.
echo 🚀 Starting Pipeline API Server on port 5001...
echo.

REM Check if port 5001 is already in use
netstat -an | findstr ":5001 " >nul
if not errorlevel 1 (
    echo ⚠️  Port 5001 appears to be in use
    echo.
    choice /C YN /M "Do you want to continue anyway? (Y/N)"
    if errorlevel 2 (
        echo Startup cancelled by user
        pause
        exit /b 0
    )
)

echo ========================================
echo   API Server Configuration
echo ========================================
echo Server URL:      http://localhost:5001
echo Database:        genesis_llm_1_0 (PostgreSQL)
echo Debug Mode:      Enabled
echo CORS:            Enabled (all origins)
echo.
echo Available Endpoints:
echo   - Main Analysis:     http://localhost:5001/
echo   - Frontend:          http://localhost:5001/pipeline_frontend.html
echo   - API Health:        http://localhost:5001/api/health
echo   - Projects API:      http://localhost:5001/api/projects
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

REM Check if it was an error or normal shutdown
if errorlevel 1 (
    echo ❌ Server stopped with an error
    echo Check the error messages above for details
) else (
    echo ✅ Server stopped normally
)

echo.
echo Press any key to exit...
pause >nul
