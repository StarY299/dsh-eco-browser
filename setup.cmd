@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -B setup.py %*
) else (
  py -3 -B setup.py %*
)
if errorlevel 1 echo Setup failed. Check Python 3.10+ and the extension ID.
pause
