@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 reconcile.py
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Install Python 3.10 or later, then try again.
    pause
    exit /b 1
  )
  python reconcile.py
)
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "%~dp0output\dashboard.html"
