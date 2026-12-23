@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 >nul
cl /nologo /O2 /EHsc /std:c++14 /LD /Fo:work\compact_bridge_fixture.obj /Fe:work\compact_bridge_fixture.dll tests\compact_bridge_fixture.cpp
