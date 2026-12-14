@echo off
setlocal
title OxyCare BD - Starting
cd /d "%~dp0"

echo ============================================
echo  OxyCare BD - one double-click start
echo ============================================
echo.

rem --- 2. Find Python (py -3 first, then python) ---
set "PYEXE="
py -3 --version >nul 2>nul && set "PYEXE=py -3"
if not defined PYEXE (
  python --version >nul 2>nul && set "PYEXE=python"
)
if not defined PYEXE (
  echo ERROR: Python was not found on this PC.
  echo Please install Python 3.12-or-newer from https://www.python.org
  echo IMPORTANT: tick "Add Python to PATH" during install, then run START_HERE.bat again.
  pause
  exit /b 1
)
echo Using Python from: %PYEXE%

rem --- 3. Virtual environment + requirements (only when changed) ---
if not exist ".venv\Scripts\python.exe" (
  echo Creating .venv ^(first run only^)...
  %PYEXE% -m venv .venv
  if errorlevel 1 (
    echo ERROR: could not create the .venv folder.
    pause
    exit /b 1
  )
)
set "VPY=%~dp0.venv\Scripts\python.exe"

set "REQHASH="
for /f "delims=" %%H in ('powershell -NoProfile -ExecutionPolicy Bypass -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath 'backend\requirements.txt').Hash"') do set "REQHASH=%%H"
set "OLDHASH="
if exist ".venv\.req.hash" set /p OLDHASH=<".venv\.req.hash"
if not "%OLDHASH%"=="%REQHASH%" (
  echo Installing requirements ^(first run or requirements changed^)...
  "%VPY%" -m pip install --quiet --upgrade pip
  "%VPY%" -m pip install --quiet -r "backend\requirements.txt"
  if errorlevel 1 (
    echo ERROR: installing requirements failed. Check your internet connection and try again.
    pause
    exit /b 1
  )
  >".venv\.req.hash" echo %REQHASH%
) else (
  echo Requirements already installed.
)

rem --- 4. .env from example, with a generated secret if still default ---
if not exist ".env" (
  echo Creating .env from .env.example ...
  copy /y ".env.example" ".env" >nul
)
findstr /C:"JWT_SECRET=change-me-to-a-long-random-string" ".env" >nul 2>nul
if not errorlevel 1 (
  echo Generating a random JWT secret in .env ^(never printed^)...
  "%VPY%" -c "import secrets,re,pathlib; p=pathlib.Path('.env'); t=p.read_text(encoding='utf-8-sig'); f=lambda m: 'JWT_SECRET='+secrets.token_urlsafe(36)[:48] if m.group(1).strip()=='change-me-to-a-long-random-string' else m.group(0); t2=re.sub(r'^JWT_SECRET=(.*)$', f, t, flags=re.M); p.write_text(t2, encoding='utf-8') if t2!=t else None"
)

rem --- 5. Already running? Then just open the homepage (step 7) ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.status -eq 'ok' -and $r.database -eq 'ok') { exit 0 } } catch {}; exit 1"
if not errorlevel 1 (
  echo OxyCare BD server is already running - opening the homepage, no duplicate started.
  goto :open_home
)

rem --- 9. Port busy with something that is not this app? Report and exit cleanly ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $c = New-Object System.Net.Sockets.TcpClient; $c.Connect('127.0.0.1', 8000); $c.Close(); exit 0 } catch { exit 1 }"
if not errorlevel 1 (
  echo.
  echo ERROR: port 8000 is in use by another program ^(not OxyCare BD^).
  echo Close that program, or run STOP_SERVER.bat if an old OxyCare server is stuck, then try again.
  pause
  exit /b 1
)

rem --- 6. Start uvicorn in its own window (run_server.bat sets the title) ---
echo Starting server in a new window titled "OxyCare BD Server" ...
start "OxyCare BD Server" cmd /c "%~dp0run_server.bat"

rem --- 7. Poll /api/health until healthy (up to 30s, every 500 ms), then open homepage ---
echo Waiting for the server to become healthy ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$false; for ($i=0; $i -lt 60; $i++) { Start-Sleep -Milliseconds 500; try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.status -eq 'ok' -and $r.database -eq 'ok') { $ok=$true; break } } catch {} }; if ($ok) { exit 0 } else { exit 1 }"
if not errorlevel 1 goto :healthy
echo.
echo ERROR: the server did not become healthy within 30 seconds.
echo Open the "OxyCare BD Server" window and read the last error shown there.
pause
exit /b 1

:healthy
echo Server is healthy.

:open_home
rem --- 8. Working URLs (never passwords) ---
echo.
echo  Home page:       http://127.0.0.1:8000/
echo  Control panel:   http://127.0.0.1:8000/app
echo  API docs:        http://127.0.0.1:8000/docs
echo.
echo Opening the homepage in your browser ...
start "" "http://127.0.0.1:8000/"
echo Done. Keep the "OxyCare BD Server" window open while using the site.
echo To stop the server, run STOP_SERVER.bat.
pause
endlocal
exit /b 0
