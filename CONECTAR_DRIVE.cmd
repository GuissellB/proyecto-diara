@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B -m pipeline auth --no-browser
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -B -m pipeline auth --no-browser
  ) else (
    python -B -m pipeline auth --no-browser
  )
)
if errorlevel 1 pause
