@echo off
chcp 65001 >nul 2>nul
title MoBao - Project Startup
setlocal enabledelayedexpansion

REM ============================================================
REM  MoBao - Windows Startup Script
REM  Usage: Double click start.bat or run .\start.bat
REM ============================================================

echo " _____ ______       ________      ________      ________      ________     ";
echo "|\   _ \  _   \    |\   __  \    |\   __  \    |\   __  \    |\   __  \    ";
echo "\ \  \\\__\ \  \   \ \  \|\  \   \ \  \|\ /_   \ \  \|\  \   \ \  \|\  \   ";
echo " \ \  \\|__| \  \   \ \  \\\  \   \ \   __  \   \ \   __  \   \ \  \\\  \  ";
echo "  \ \  \    \ \  \   \ \  \\\  \   \ \  \|\  \   \ \  \ \  \   \ \  \\\  \ ";
echo "   \ \__\    \ \__\   \ \_______\   \ \_______\   \ \__\ \__\   \ \_______\";
echo "    \|__|     \|__|    \|_______|    \|_______|    \|__|\|__|    \|_______|";
echo "                                                                           ";
echo "                                                                           ";
echo "                                                                           ";
echo  =============================================
echo    MoBao Startup Script
echo    Multi-modal AI Interactive Teaching Agent
echo  =============================================
echo.

set "PROJECT_ROOT=%~dp0"

REM ==================================================
REM  Step 1: Check Environment
REM ==================================================
echo [1/5] Checking environment...

where python >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

where node >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Node.js not found. Please install Node.js 18+
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set "PYTHON_VER=%%v"
for /f "tokens=1 delims=." %%v in ('node --version 2^>^&1') do set "NODE_VER=%%v"
echo        Python: %PYTHON_VER%
echo        Node.js: %NODE_VER:v=%
echo        [OK] Environment check passed
echo.

REM ==================================================
REM  Step 2: Check Backend .env Config
REM ==================================================
echo [2/5] Checking backend config...

if not exist "%PROJECT_ROOT%backend\.env" (
    echo [WARN] backend\.env not found!
    echo        Copying from .env.example...
    if exist "%PROJECT_ROOT%backend\.env.example" (
        copy "%PROJECT_ROOT%backend\.env.example" "%PROJECT_ROOT%backend\.env" >nul
        echo        [!] Created backend\.env
        echo        [!] Please edit DATABASE_URL and LLM_API_KEY before use!
        echo.
        echo        Press any key to continue, or Ctrl+C to exit and edit config first...
        pause >nul
    ) else (
        echo [ERROR] .env.example not found. Please create backend\.env manually.
        pause
        exit /b 1
    )
) else (
    echo        [OK] backend\.env exists
)
echo.

REM ==================================================
REM  Step 3: Install Backend Dependencies
REM ==================================================
echo [3/5] Checking backend Python dependencies...

REM Try conda first
where conda >nul 2>nul
if %ERRORLEVEL% equ 0 (
    echo        Conda detected, trying to activate eduAgent...
    call conda activate eduAgent 2>nul
    if %ERRORLEVEL% neq 0 (
        echo        [INFO] eduAgent env not found, using current Python
    ) else (
        echo        [OK] Activated Conda env: eduAgent
    )
) else (
    REM Try venv
    if exist "%PROJECT_ROOT%backend\venv\Scripts\activate.bat" (
        echo        venv detected, activating...
        call "%PROJECT_ROOT%backend\venv\Scripts\activate.bat"
        echo        [OK] Activated venv
    ) else (
        echo        [INFO] No virtual env detected, using system Python
    )
)

@REM pip install -r "%PROJECT_ROOT%backend\requirements.txt" --quiet 2>nul
@REM if %ERRORLEVEL% equ 0 (
@REM     echo        [OK] Backend dependencies ready
@REM ) else (
@REM     echo        [WARN] Some dependencies may have failed to install
@REM )
echo.

REM ==================================================
REM  Step 4: Install Frontend Dependencies
REM ==================================================
echo [4/5] Checking frontend Node.js dependencies...

if not exist "%PROJECT_ROOT%frontend\node_modules" (
    echo        node_modules not found, installing...
    cd /d "%PROJECT_ROOT%frontend"
    call npm install
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Frontend dependency install failed!
        pause
        exit /b 1
    )
) else (
    echo        [OK] Frontend dependencies installed
)
echo.

REM ==================================================
REM  Step 5: Start Services
REM ==================================================
echo [5/5] Starting services...
echo.
echo  =============================================
echo    Backend API : http://localhost:8000
echo    Swagger UI  : http://localhost:8000/docs
echo    Frontend    : http://localhost:5173
echo.
echo    Default admin: admin / toor
echo.
echo    Close the spawned windows to stop services
echo  =============================================
echo.

REM Start backend (new window) - must activate env IN the new window
set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend"
if exist "%PROJECT_ROOT%backend\venv\Scripts\activate.bat" (
    set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend && call venv\Scripts\activate.bat && echo [Backend] Starting FastAPI... && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
) else if exist "%PROJECT_ROOT%backend\venv\Scripts\python.exe" (
    set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend && echo [Backend] Starting FastAPI... && venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
) else (
    where conda >nul 2>nul
    if not errorlevel 1 (
        for /f "delims=" %%i in ('conda info --base 2^>nul') do set "CONDA_BASE=%%i"
        if defined CONDA_BASE (
            set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend && call "!CONDA_BASE!\Scripts\activate.bat" eduAgent && echo [Backend] Starting FastAPI... && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
        ) else (
            set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend && call conda activate eduAgent && echo [Backend] Starting FastAPI... && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
        )
    ) else (
        set "BACKEND_CMD=cd /d %PROJECT_ROOT%backend && echo [Backend] Starting FastAPI... && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
    )
)
start "MoBao-Backend" cmd /k "!BACKEND_CMD!"

REM Wait for backend
echo Waiting for backend to start (3s)...
timeout /t 3 /nobreak >nul

REM Start frontend (new window)
start "MoBao-Frontend" cmd /k "cd /d %PROJECT_ROOT%frontend && echo [Frontend] Starting Vite dev server... && npm run dev"

echo.
echo [OK] All services started in new windows!
echo     Close those windows to stop the services.
echo.
pause
