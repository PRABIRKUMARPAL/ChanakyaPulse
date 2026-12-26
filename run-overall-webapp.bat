@echo off
setlocal

set ROOT=%~dp0
set FRONTEND=%ROOT%frontend

echo Starting Chanakya Pulse API on http://127.0.0.1:8000/api/v1 ...
cd /d "%ROOT%"
start "Chanakya Pulse API" cmd /k python -m uvicorn backend.main:app --port 8000

echo Starting Chanakya Pulse web app on http://127.0.0.1:3000 ...
cd /d "%FRONTEND%"
start "Chanakya Pulse Frontend" cmd /k node .\node_modules\next\dist\bin\next dev -p 3000

echo.
echo Wait until the frontend window says "Ready", then open:
echo http://127.0.0.1:3000
echo.
pause
