@echo off
title OxyCare BD - Open in VS Code
cd /d %~dp0
where code >nul 2>nul
if errorlevel 1 (
  echo VS Code is not found on this PC.
  echo Install it free from https://code.visualstudio.com
  echo then double-click this file again.
  pause
  exit /b 1
)
echo Opening this project folder in VS Code...
code .
echo Done. In VS Code press F5 to run, or double-click START_HERE.bat to just run it.
pause
