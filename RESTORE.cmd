@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run SETUP.cmd in a fresh folder first. & pause & exit /b 1)
".venv\Scripts\python.exe" scripts\restore.py
if errorlevel 1 (pause & exit /b 1)
pause
