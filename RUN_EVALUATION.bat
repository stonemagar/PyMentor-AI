@echo off
setlocal
cd /d "%~dp0"
call "%~dp0SETUP_WINDOWS.bat" requirements.txt
if errorlevel 1 exit /b 1
set "PYTHONPATH=%CD%"
".venv\Scripts\python.exe" evaluation\evaluate.py evaluation\reproduced
set "RESULT=%ERRORLEVEL%"
echo New results are in evaluation\reproduced if successful.
pause
exit /b %RESULT%
