@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul || (echo Python is required. Install Python 3.10+ and add it to PATH. & exit /b 1)
python -m pip install -r requirements.txt || exit /b 1
if not defined NLP_AVR_GCC_BIN set "NLP_AVR_GCC_BIN=%LOCALAPPDATA%\Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin"
if not defined NLP_AVRDUDE_HOME set "NLP_AVRDUDE_HOME=%LOCALAPPDATA%\Arduino15\packages\arduino\tools\avrdude\8.0.0-arduino1"
if not exist "%NLP_AVR_GCC_BIN%\avr-gcc.exe" (echo AVR-GCC missing. See docs\TUTORIAL_GR.md. & exit /b 1)
if not exist "%NLP_AVRDUDE_HOME%\bin\avrdude.exe" (echo AVRDUDE missing. See docs\TUTORIAL_GR.md. & exit /b 1)
if not exist "%NLP_AVRDUDE_HOME%\etc\avrdude.conf" (echo AVRDUDE configuration missing. & exit /b 1)
python -m unittest discover -s tests -v || exit /b 1
python -m serial.tools.list_ports -v
echo Ready. See docs\TUTORIAL_GR.md before programming any microcontroller.
