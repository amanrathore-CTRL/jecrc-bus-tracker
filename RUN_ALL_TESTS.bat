@echo off
title JECRC Bus Tracking System - Automated Tests
echo ============================================================
echo   Running All Automated Tests ^& Accuracy Benchmark
echo ============================================================
cd /d "%~dp0backend"
.\.venv\Scripts\pytest.exe -v
if errorlevel 1 goto :err

echo.
echo === Running ETA ^& Route Deviation Accuracy Benchmark ===
.\.venv\Scripts\python.exe ..\scripts\evaluate_eta_deviation.py
if errorlevel 1 goto :err

echo.
echo === Verifying Frontend Production Build ===
cd /d "%~dp0frontend"
call npm.cmd run build
if errorlevel 1 goto :err

echo.
echo ALL CHECKS PASSED SUCCESSFULLY!
pause
exit /b 0

:err
echo.
echo A CHECK FAILED. Review the output above.
pause
exit /b 1
