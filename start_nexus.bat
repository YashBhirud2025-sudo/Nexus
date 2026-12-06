@echo off
setlocal
title NEXUS Host Agent
cd /d "%~dp0"

if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
    )
)

set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo [NEXUS] Virtual environment not found. Creating .venv and installing dependencies...
    python -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo [NEXUS] ERROR: Python 3.10+ is required and must be on PATH.
        pause
        exit /b 1
    )
    "%PYTHON_EXE%" -m pip install --upgrade pip
    "%PYTHON_EXE%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo [NEXUS] ERROR: Failed to install dependencies from requirements.txt.
        pause
        exit /b 1
    )
)

if /I "%~1"=="--tls" set "NEXUS_TLS_ENABLED=true"
if /I "%~1"=="-Tls" set "NEXUS_TLS_ENABLED=true"

echo [NEXUS] Starting Windows host agent...
echo [NEXUS] System tray icon active. Press Ctrl+C to stop.
echo.
"%PYTHON_EXE%" -m host.app.main

if errorlevel 1 (
    echo.
    echo [NEXUS] Server stopped with an error.
    pause
)
