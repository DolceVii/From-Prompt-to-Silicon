@echo off
setlocal
cd /d "%~dp0"
if exist "NLP Agent Studio.exe" (
  start "" "%~dp0NLP Agent Studio.exe"
  exit /b 0
)
if exist ".venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0studio_gui.py"
  exit /b 0
)
echo Run INSTALL.cmd first, or launch studio_gui.py with an installed Python and Tkinter.
pause
exit /b 1
