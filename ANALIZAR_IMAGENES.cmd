@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B -m pipeline analyze-periods --prepare %*
) else (
  py -3 -B -m pipeline analyze-periods --prepare %*
)
if errorlevel 1 pause
