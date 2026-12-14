@echo off
setlocal
title OxyCare BD - Stop server
cd /d "%~dp0"

echo Stopping the OxyCare BD server on port 8000 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty OwningProcess; if ($p) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue; Write-Host ('Stopped process ' + $p) } else { Write-Host 'No server is listening on port 8000.' }"
echo Done.
pause
endlocal
exit /b 0
