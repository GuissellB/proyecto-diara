@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m backend.demo %*
) else (
  python -m backend.demo %*
)
if errorlevel 1 pause
