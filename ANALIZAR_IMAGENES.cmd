@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m pipeline analyze %*
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3 -m pipeline analyze %*
  ) else (
    python -m pipeline analyze %*
  )
)
if errorlevel 1 pause
