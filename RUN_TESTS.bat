@echo off
setlocal
cd /d "%~dp0"
call "%~dp0SETUP_WINDOWS.bat" requirements-dev.txt
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pytest -q
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
