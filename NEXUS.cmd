@echo off
setlocal
cd /d "%~dp0"
if exist "data\nexus.db" goto launch
echo.
echo    NEXUS AI 3.0   /   First launch
echo.
echo    1. Upgrade from V2.6 - copy the old database
echo    2. Start a clean workspace
echo    3. Recover from a trusted backup
echo    4. Exit
echo.
echo    For an upgrade, back up and stop V2.6 first.
choice /c 1234 /n /m "Choose 1, 2, 3 or 4: "
if errorlevel 4 exit /b
if errorlevel 3 goto recover
if errorlevel 2 goto fresh
if errorlevel 1 goto upgrade
exit /b 1
:upgrade
call UPGRADE.cmd
exit /b
:recover
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\setup.ps1"
if errorlevel 1 goto failed
call RESTORE.cmd
exit /b
:fresh
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\setup.ps1"
if errorlevel 1 goto failed
goto launch
:launch
if not exist ".venv\Scripts\python.exe" (
 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\setup.ps1"
 if errorlevel 1 goto failed
)
call START.cmd
exit /b
:failed
echo Setup failed. Read QUICK-START.txt for help.
pause
exit /b 1
