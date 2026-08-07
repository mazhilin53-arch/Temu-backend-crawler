@echo off
echo Stopping Temu receiver...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8000" ^| findstr "LISTENING"') do (
    taskkill /PID %%p /F >nul 2>&1
)
echo Done. Receiver stopped (if no process was found, it was not running).
timeout /t 2 >nul
