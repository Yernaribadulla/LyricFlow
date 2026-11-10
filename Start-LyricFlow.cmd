@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" -m desktop.launcher
  exit /b
)
if exist "dist\v0.3.1\LyricFlow\LyricFlow.exe" (
  start "" "dist\v0.3.1\LyricFlow\LyricFlow.exe"
  exit /b
)
echo Run scripts\setup.ps1 first. See README.md.
pause
exit /b 1
