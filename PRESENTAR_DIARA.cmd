@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B -m backend.server --presentation --port 0 --open-browser %*
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -B -m backend.server --presentation --port 0 --open-browser %*
  ) else (
    python -B -m backend.server --presentation --port 0 --open-browser %*
  )
)
if errorlevel 1 pause
