@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if errorlevel 1 goto pythonfallback
py -3.13 -m venv .venv
if not errorlevel 1 goto install
:pythonfallback
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install -r "%~1"
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup failed. Install Python 3.13 and check internet access, then retry.
pause
exit /b 1
