@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64
if errorlevel 1 exit /b 1
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\peer_test.obj /Fe:work\peer_test.exe tests\test_peer_firmware.cpp
if errorlevel 1 exit /b 1
work\peer_test.exe
