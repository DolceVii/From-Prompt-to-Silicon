@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 >nul
for %%M in (1 2) do (
 cl /nologo /O2 /EHsc /std:c++14 /DNLP_MCU=%%M /Fo:work\v17_desc_%%M.obj /Fe:work\v17_desc_%%M.exe tests\test_v17_v27_descriptor.cpp || exit /b 1
 work\v17_desc_%%M.exe || exit /b 1
)
