@echo off
title OxyCare BD - Starting (keep this window open)
cd /d %~dp0

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo ERROR: Python is not installed on this PC.
  echo Please install Python 3.12 from https://www.python.org
  echo IMPORTANT: tick "Add Python to PATH" during install, then run this file again.
  echo.
  pause
  exit /b 1
)

echo [1/4] Creating project folder tools (.venv) if needed...
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat

echo [2/4] Installing needed files (first time takes 1-2 minutes)...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r backend\requirements.txt

if not exist .env copy .env.example .env >nul

echo [3/4] Opening website in your browser in 4 seconds...
start "" cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/"

echo [4/4] Starting server now. DO NOT close this window while using the website.
echo.
echo Home page:  http://127.0.0.1:8000/
echo Control panel: http://127.0.0.1:8000/app
echo Admin login:  admin@oxycarebd.local
echo Password:  admin12345
echo.
cd /d %~dp0\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
