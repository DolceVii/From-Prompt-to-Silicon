@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 >nul
cl /nologo /EHsc /std:c++14 tests\test_helper_firmware.cpp /Fowork\helper_test.obj /Fework\helper_test.exe && work\helper_test.exe
