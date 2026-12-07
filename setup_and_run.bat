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

:: 2. Check all Python interpreters on PATH (handles multiple Python versions like 3.12 + 3.11)
if not defined PY_BIN if /i not "%~1"=="--setup" (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PY_BIN (
            "%%P" -c "%CHECK_CMD%" >nul 2>&1
            if !errorlevel! equ 0 set "PY_BIN=%%P"
        )
    )
)

:: 3. Check all Python interpreters registered with the Windows py launcher (py -0p)
if not defined PY_BIN if /i not "%~1"=="--setup" (
    for /f "tokens=*" %%L in ('py -0p 2^>nul') do (
        if not defined PY_BIN (
            for /f "tokens=1,2*" %%A in ("%%L") do (
                set "CAND=%%C"
                if not defined CAND set "CAND=%%B"
                if defined CAND (
                    for /f "tokens=* delims= " %%X in ("!CAND!") do set "CAND=%%X"
                    if exist "!CAND!" (
                        "!CAND!" -c "%CHECK_CMD%" >nul 2>&1
                        if !errorlevel! equ 0 set "PY_BIN=!CAND!"
                    )
                )
            )
        )
    )
)

:: 4. Fresh server / --setup: create venv and install backend\requirements.txt
if not defined PY_BIN (
    set "BASE_PY="
    py -3.11 -c "import sys" >nul 2>&1 && set "BASE_PY=py -3.11"
    if not defined BASE_PY py -3.12 -c "import sys" >nul 2>&1 && set "BASE_PY=py -3.12"
    if not defined BASE_PY python --version >nul 2>&1 && set "BASE_PY=python"

    if not defined BASE_PY (
        echo [ERROR] Python is not installed or not in system PATH.
        echo Please install Python 3.11 or 3.12 from https://www.python.org/
        pause
        exit /b 1
    )

    if not exist "venv\Scripts\python.exe" (
        echo [SETUP] Creating Python virtual environment ^(venv^) using !BASE_PY!...
        !BASE_PY! -m venv venv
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

    "venv\Scripts\python.exe" -c "%CHECK_CMD%"
    if !errorlevel! equ 0 (
        set "PY_BIN=venv\Scripts\python.exe"
    ) else (
        echo.
        echo [ERROR] venv failed to import dependencies ^(see traceback above^).
        pause
        exit /b 1
    )
)

echo [INFO] Using Python: !PY_BIN!

:: 5. Seed Knowledge Base only if source files exist in backend\sample_data
if exist "backend\sample_data\*" (
    dir /b /a-d "backend\sample_data\*.txt" "backend\sample_data\*.pdf" "backend\sample_data\*.md" >nul 2>&1
    if !errorlevel! equ 0 (
        echo [SEED] Indexing documents from backend\sample_data...
        "!PY_BIN!" backend\seed_knowledge.py
    )
)

:: 6. Start ASGI Server via single Python entrypoint
"!PY_BIN!" backend\run.py
pause
