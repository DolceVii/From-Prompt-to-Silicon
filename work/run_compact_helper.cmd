@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 >nul
cl /nologo /O2 /EHsc /std:c++14 /DNLP_HELPER=1 /Fo:work\compact_helper_test.obj /Fe:work\compact_helper_test.exe tests\test_compact_usb_firmware.cpp && work\compact_helper_test.exe
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\compact_test.obj /Fe:work\compact_test.exe tests\test_compact_usb_firmware.cpp && work\compact_test.exe
