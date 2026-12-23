@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 >nul
cl /nologo /O2 /EHsc /std:c++14 /Fo:work\v027_test.obj /Fe:work\v027_test.exe tests\test_v027_exact.cpp && work\v027_test.exe
