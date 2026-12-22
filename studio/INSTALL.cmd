@echo off
setlocal
cd /d "%~dp0"
echo NLP Agent Studio setup (Windows)
echo This creates a local .venv in this folder; it does not install an AI model or modify firmware.
if exist ".venv\Scripts\python.exe" goto dependencies
where py.exe >nul 2>nul
if not errorlevel 1 (
  py -3 -m venv --system-site-packages ".venv"
  if not errorlevel 1 goto dependencies
)
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
  "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" -m venv --system-site-packages ".venv"
  if not errorlevel 1 goto dependencies
)
where python.exe >nul 2>nul
if not errorlevel 1 (
  python.exe -m venv --system-site-packages ".venv"
  if not errorlevel 1 goto dependencies
)
echo Python 3 could not be found. Install Python 3 from https://www.python.org/downloads/windows/ and run this again.
pause
exit /b 1
:dependencies
".venv\Scripts\python.exe" -c "import serial, tkinter" >nul 2>nul
if not errorlevel 1 goto ready
echo Python lacks pyserial or Tkinter. Tkinter is provided by the official Python Windows installer.
choice /C YN /M "Install pyserial in this local virtual environment using pip (internet required)"
if errorlevel 2 goto cancel
".venv\Scripts\python.exe" -m pip install pyserial==3.5
if errorlevel 1 goto cancel
".venv\Scripts\python.exe" -c "import serial, tkinter" >nul 2>nul
if errorlevel 1 goto cancel
:ready
echo Ready. Launching the application; no model download or external connection is automatic.
call "%~dp0START.cmd"
exit /b %errorlevel%
:cancel
echo Setup incomplete. No COM port was opened. Install prerequisites and retry.
pause
exit /b 1
