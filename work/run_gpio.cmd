@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64
if errorlevel 1 exit /b 1
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\test_gpio.obj /Fe:work\test_gpio.exe tests\test_gpio_exact.cpp
if errorlevel 1 exit /b 1
work\test_gpio.exe
