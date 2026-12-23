@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64
if errorlevel 1 exit /b 1
cl /nologo /EHsc /std:c++14 /Fo:work\test_batch.obj /Fe:work\test_batch.exe tests\test_batch_firmware.cpp
if errorlevel 1 exit /b 1
work\test_batch.exe
if errorlevel 1 exit /b 1
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\test_crc.obj /Fe:work\test_crc.exe tests\test_crc16_equivalence.cpp
if errorlevel 1 exit /b 1
work\test_crc.exe
if errorlevel 1 exit /b 1
cl /nologo /EHsc /std:c++14 /Fo:work\test_command.obj /Fe:work\test_command.exe tests\test_command_code.cpp
if errorlevel 1 exit /b 1
work\test_command.exe
