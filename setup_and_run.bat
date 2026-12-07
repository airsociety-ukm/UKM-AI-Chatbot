@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

title UKM Intellect - AI Assistant Platform (AIRS)

echo ===============================================================================
echo   UNIVERSITY OF KAMALIA (UKM) - AI STUDENT ASSISTANT PLATFORM (AIRS)
echo ===============================================================================
echo.

set "PY_BIN="
set "CHECK_CMD=import uvicorn, fastapi, chromadb, openai, httpx, pypdf, pydantic_settings"

:: 1. Prefer existing working venv if all dependencies import cleanly (skip if --setup requested)
if /i not "%~1"=="--setup" (
    if exist "venv\Scripts\python.exe" (
        "venv\Scripts\python.exe" -c "%CHECK_CMD%" >nul 2>&1
        if !errorlevel! equ 0 set "PY_BIN=venv\Scripts\python.exe"
    )
)

:: 2. Otherwise check if system Python already has all dependencies working
if not defined PY_BIN if /i not "%~1"=="--setup" (
    python -c "%CHECK_CMD%" >nul 2>&1
    if !errorlevel! equ 0 set "PY_BIN=python"
)

:: 3. Fresh server / --setup: create venv and install backend\requirements.txt
if not defined PY_BIN (
    python --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo [ERROR] Python is not installed or not in system PATH.
        echo Please install Python 3.10+ from https://www.python.org/
        pause
        exit /b 1
    )
    if not exist "venv\Scripts\python.exe" (
        echo [SETUP] Creating Python virtual environment ^(venv^)...
        python -m venv venv
        if !errorlevel! neq 0 (
            echo [ERROR] Failed to create virtual environment.
            pause
            exit /b 1
        )
    )
    echo [SETUP] Installing / updating Python dependencies into venv...
    "venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
    if !errorlevel! neq 0 (
        echo [ERROR] Failed to install Python dependencies. Check internet connection and try again.
        pause
        exit /b 1
    )
    "venv\Scripts\python.exe" -c "%CHECK_CMD%" >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_BIN=venv\Scripts\python.exe"
    ) else (
        echo [WARNING] venv failed import check ^(e.g. Windows Application Control^). Trying system Python...
        python -c "%CHECK_CMD%" >nul 2>&1
        if !errorlevel! equ 0 (
            set "PY_BIN=python"
        ) else (
            echo [ERROR] Dependencies could not be imported. Run as Administrator or verify Python environment.
            pause
            exit /b 1
        )
    )
)

echo [INFO] Using Python: !PY_BIN!

:: 4. Seed Knowledge Base only if source files exist in backend\sample_data
if exist "backend\sample_data\*" (
    dir /b /a-d "backend\sample_data\*.txt" "backend\sample_data\*.pdf" "backend\sample_data\*.md" >nul 2>&1
    if !errorlevel! equ 0 (
        echo [SEED] Indexing documents from backend\sample_data...
        "!PY_BIN!" backend\seed_knowledge.py
    )
)

:: 5. Start ASGI Server via single Python entrypoint
"!PY_BIN!" backend\run.py
pause
