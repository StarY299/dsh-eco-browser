@echo off
setlocal
cd /d "%~dp0"
if exist "runtime\python.exe" goto bundled
where python >nul 2>nul
if errorlevel 1 goto missing
python -B setup.py %*
exit /b %errorlevel%
:bundled
"runtime\python.exe" -B setup.py %*
exit /b %errorlevel%
:missing
echo Download the complete Windows ZIP from GitHub Releases including runtime.
exit /b 1
