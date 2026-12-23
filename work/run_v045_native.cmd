@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 >nul
for %%T in (test_twi test_bcd test_rtc_periodic test_batch_firmware test_metadata_peer test_compact_runtime_peer) do (
 cl /nologo /O2 /EHsc /std:c++14 /DNLP_SIZE_OPT=1 /Fo:work\%%T.obj /Fe:work\%%T.exe tests\%%T.cpp || exit /b 1
 work\%%T.exe || exit /b 1
)
