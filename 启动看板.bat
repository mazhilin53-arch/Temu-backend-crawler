@echo off
cd /d "%~dp0examples"
start "Temu Receiver" "D:\APP\Code software\python\python.exe" -u receiver_server.py
timeout /t 2 >nul
start http://192.168.2.22:8000/
