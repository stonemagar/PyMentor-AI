@echo off
setlocal
cd /d "%~dp0"
call "%~dp0SETUP_WINDOWS.bat" requirements.txt
if errorlevel 1 exit /b 1
echo Open http://127.0.0.1:8000 in your browser once the server starts.
echo Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8000
if errorlevel 1 pause
