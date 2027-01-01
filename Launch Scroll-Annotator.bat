@echo off
cd /d "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" setup_launch.py %*
) else (
  where py >nul 2>&1
  if errorlevel 1 (
    python setup_launch.py %*
  ) else (
    py setup_launch.py %*
  )
)
if errorlevel 1 (
  echo Check that Python 3.12 or newer is installed. See README.md for manual setup.
  pause
  exit /b 1
)
