@echo off
setlocal
cd /d "%~dp0"
set /p PORT=USB COM (e.g. COM8): 
set /p GATEWAY=Gateway UID (22 hex characters): 
set /p REMOTE=Remote UID list (space separated): 
python tools\adaptive_link.py --port "%PORT%" --gateway "%GATEWAY%" --remote %REMOTE%
