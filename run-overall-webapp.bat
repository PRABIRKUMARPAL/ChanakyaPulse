@echo off
setlocal

set ROOT=%~dp0
set FRONTEND=%ROOT%frontend
set API=%ROOT%springboot-backend
set NODE_EXE=C:\Users\KIIT\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe

echo Starting Chanakya Pulse API on http://127.0.0.1:8080/api/v1 ...
cd /d "%API%"
javac DevApiServer.java
start "Chanakya Pulse API" cmd /k java DevApiServer

echo Starting Chanakya Pulse web app on http://127.0.0.1:3000 ...
cd /d "%FRONTEND%"
if exist "%NODE_EXE%" (
  start "Chanakya Pulse Frontend" cmd /k "%NODE_EXE%" .\node_modules\next\dist\bin\next dev -p 3000
) else (
  start "Chanakya Pulse Frontend" cmd /k node .\node_modules\next\dist\bin\next dev -p 3000
)

echo.
echo Wait until the frontend window says "Ready", then open:
echo http://127.0.0.1:3000
echo.
pause
