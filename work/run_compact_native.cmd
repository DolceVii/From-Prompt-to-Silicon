@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64
if errorlevel 1 exit /b 1
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\compact_test.obj /Fe:work\compact_test.exe tests\test_compact_usb_firmware.cpp
if errorlevel 1 exit /b 1
work\compact_test.exe
