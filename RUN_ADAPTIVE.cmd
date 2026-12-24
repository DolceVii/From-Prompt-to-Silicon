@echo off
setlocal
cd /d "%~dp0"
python -m serial.tools.list_ports -v
set /p PORT=USB COM (e.g. COM8): 
python tools\adaptive_link.py --port "%PORT%"
