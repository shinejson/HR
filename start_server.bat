@echo off
:: ============================================================
::  AWH HR - Auto-Start Server Script
::  Runs: serve.py (Waitress WSGI on port 5000)
::  Called by Windows Task Scheduler at system startup
:: ============================================================

set PYTHON=C:\Users\Administrator\AppData\Local\Python\pythoncore-3.15-64\python.exe
set APP_DIR=C:\xampp\htdocs\HR
set LOG_DIR=%APP_DIR%\logs
set LOG_FILE=%LOG_DIR%\server.log

:: Create logs directory if it doesn't exist
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

:: Navigate to app directory
cd /d "%APP_DIR%"

:: Optional: set environment variables
:: set PORT=5000
:: set WAITRESS_THREADS=8

echo [%date% %time%] Starting AWH HR Server... >> "%LOG_FILE%"

:: Launch the server and log output (append)
"%PYTHON%" serve.py >> "%LOG_FILE%" 2>&1

echo [%date% %time%] Server stopped. >> "%LOG_FILE%"
