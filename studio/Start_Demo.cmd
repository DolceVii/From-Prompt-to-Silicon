@echo off
cd /d "%~dp0"
set "PYTHONPATH=%~dp0.."
where pyw >nul 2>nul || (
  echo Python Launcher missing. Install Python with Tcl/Tk.
  pause
  exit /b 1
)
start "" pyw nlp_control_studio.py --demo
