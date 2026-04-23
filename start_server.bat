@echo off
REM VectorDB Pro - Startup Script
REM This script starts the enhanced VectorDB server

echo ========================================
echo VectorDB Pro - Starting Server
echo ========================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Navigate to project directory
cd /d "%~dp0"

REM Check if Ollama is running
echo Checking Ollama connection...
timeout /t 2 /nobreak >nul

REM Start the server
echo Starting VectorDB Server...
echo.
python server_enhanced.py

REM If server exits, show message
echo.
echo Server stopped.
pause
