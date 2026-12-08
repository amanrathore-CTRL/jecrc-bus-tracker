@echo off
title JECRC Bus Tracking System - Launcher
echo ============================================================
echo   JECRC University Bus Tracking ^& Route Management System
echo ============================================================
echo.
echo [1/3] Starting Flask-SocketIO Backend (Port 5000)...
start "JECRC Backend (5000)" cmd /k "cd /d "%~dp0backend" && set FLASK_ENV=development && .\.venv\Scripts\python.exe run.py"

echo [2/3] Starting Vite React Frontend (Port 5173)...
start "JECRC Frontend (5173)" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev -- --host 127.0.0.1 --port 5173"

echo [3/3] Waiting 4 seconds and opening browser...
timeout /t 4 /nobreak >nul
start "" "http://127.0.0.1:5173/login"
echo.
echo App is running! Close the two opened terminal windows to stop servers.
pause
