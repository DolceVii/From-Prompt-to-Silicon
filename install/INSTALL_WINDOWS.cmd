@echo off
setlocal
cd /d "%~dp0"
call "%~dp0studio\INSTALL.cmd"
exit /b %errorlevel%
