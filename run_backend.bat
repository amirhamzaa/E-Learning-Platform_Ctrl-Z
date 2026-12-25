@echo off
title Shikhbe Shobai LMS - FastAPI Backend (Port 8000)
cd /d "%~dp0backend"
echo =========================================================================
echo Starting Shikhbe Shobai LMS Backend on 0.0.0.0:8000...
echo API Docs: http://localhost:8000/docs
echo =========================================================================
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
pause
