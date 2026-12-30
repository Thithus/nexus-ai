@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Set up with NEXUS.cmd first. & pause & exit /b 1)
".venv\Scripts\python.exe" scripts\check.py
if errorlevel 1 (pause & exit /b 1)
pause
