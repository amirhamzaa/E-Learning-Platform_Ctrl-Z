@echo off
title Shikhbe Shobai LMS - Full Stack Launcher
echo =========================================================================
echo Launching Shikhbe Shobai LMS Backend and Frontend Servers...
echo =========================================================================
start "FastAPI Backend (8000)" cmd /k "cd /d "%~dp0backend" && .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
start "Next.js Frontend (8080)" cmd /k "cd /d "%~dp0" && node --run start -- -p 8080"
echo.
echo Both servers launched in dedicated windows!
echo Backend API Docs: http://localhost:8000/docs
echo Frontend Portal:  http://localhost:8080
echo Network (LAN):    http://192.168.142.1:8080
echo.
pause
