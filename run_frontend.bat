@echo off
title Shikhbe Shobai LMS - Next.js Frontend (Port 8080)
cd /d "%~dp0"
echo =========================================================================
echo Starting Shikhbe Shobai LMS Frontend on Port 8080...
echo Local:   http://localhost:8080
echo Network: http://192.168.142.1:8080
echo =========================================================================
node --run start -- -p 8080
pause
