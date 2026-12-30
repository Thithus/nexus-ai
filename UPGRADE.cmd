@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\setup.ps1"
if errorlevel 1 goto failed
".venv\Scripts\python.exe" scripts\migrate.py
if errorlevel 1 goto failed
call START.cmd
exit /b
:failed
echo Upgrade stopped. Check the message above.
pause
exit /b 1
