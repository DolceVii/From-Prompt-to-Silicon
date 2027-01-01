param([string]$OutputDir="build\offline_validation",[switch]$SkipReleaseVerification)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
function Check-Exit($name){if($LASTEXITCODE -ne 0){throw "$name failed ($LASTEXITCODE)"}}
python -m unittest discover -s tests -v
Check-Exit 'Python tests'
$vswhere=Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Microsoft Visual Studio\Installer\vswhere.exe'
if(!(Test-Path -LiteralPath $vswhere)){throw 'Native C tests require Visual Studio Build Tools; no tests silently skipped'}
$vs=& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if(!$vs){throw 'MSVC C compiler unavailable'}
$vc=Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'
New-Item -ItemType Directory -Force $OutputDir|Out-Null
$out=(Resolve-Path -LiteralPath $OutputDir).Path
$tests=@('test_maintenance_lease','test_shared_mem','test_packet_trace','test_twi_bus_clear','test_rtc_recovery_integration','test_rtc_probe_retry','test_tx_queue_deadline','test_phy_rate_recovery')
foreach($t in $tests){
    $command='"'+$vc+'" >nul && cl /nologo /std:c11 /W4 /WX /wd4244 /wd4267 /wd4146 /wd4310 /wd4459 /TC /Itests\fake_avr tests\'+$t+'.c /Fo:"'+$out+'\'+$t+'.obj" /Fe:"'+$out+'\'+$t+'.exe" && "'+$out+'\'+$t+'.exe"'
    cmd.exe /c $command
    Check-Exit $t
}
$t="test_lcd_rtc_header"
$command='"'+$vc+'" >nul && cl /nologo /std:c11 /W4 /WX /wd4244 /wd4267 /wd4146 /wd4310 /wd4459 /TC /Itests\lcd_mock tests\'+$t+'.c /Fo:"'+$out+'\'+$t+'.obj" /Fe:"'+$out+'\'+$t+'.exe" && "'+$out+'\'+$t+'.exe"'
cmd.exe /c $command
Check-Exit $t
python tools\verify_combined_guard.py
Check-Exit "Combined guard"
python tools\build_v31_runtime.py --check
Check-Exit "Current runtime package"
& .\build_boot.ps1 -Combined -OutputDir $OutputDir
Check-Exit 'AVR build'
$expectedHex=@('app_atmega328p_v31.hex','app_atmega328pb_v31.hex','app_combined_atmega328pb_v31.hex','stage1_atmega328p.hex','stage1_atmega328pb.hex')
$producedHex=@(Get-ChildItem -LiteralPath $out -Filter '*.hex' | Select-Object -ExpandProperty Name)
if(Compare-Object ($expectedHex | Sort-Object) ($producedHex | Sort-Object)){throw 'AVR output must contain exactly the five current HEX profiles'}
foreach($hex in Get-ChildItem -LiteralPath $out -Filter '*.hex'){
    $current=Join-Path 'firmware' $hex.Name
    if(!(Test-Path $current) -or (Get-FileHash $current).Hash -ne (Get-FileHash $hex.FullName).Hash){throw "HEX mismatch $($hex.Name)"}
}
python tools\verify_research_data.py
Check-Exit 'Research data'
python tools\verify_v26_data.py
Check-Exit 'v26 evidence'
python tools\verify_v27_data.py
Check-Exit 'v27 evidence'
python tools\verify_v28_data.py
Check-Exit 'v28 evidence'
python tools\verify_e14_data.py
Check-Exit 'E14 evidence'
python tools\verify_final_v28_data.py
Check-Exit 'Final v28 evidence'
python tools\verify_e21_data.py
Check-Exit 'E21 and E21b evidence'
python tools\verify_long_duration_v29.py
Check-Exit 'Long-duration v29 test evidence'
if(!$SkipReleaseVerification){python tools\verify_release.py; Check-Exit 'Pinned release ZIP'}
Write-Output 'Offline validation complete: Python, native C, AVR builds, evidence. Physical hardware and AVR simulator tests are separate, not claimed by this runner.'
