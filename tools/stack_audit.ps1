
param([string]$OutputDir="build\stack_audit",[string]$ReferenceHex="firmware\app_trace_atmega328pb.hex")
$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$root=Split-Path -Parent $root
$avr=Join-Path $env:LOCALAPPDATA 'Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin'
if($env:NLP_AVR_GCC_BIN){$avr=$env:NLP_AVR_GCC_BIN}
Set-Location $root
$ref=(Resolve-Path -LiteralPath $ReferenceHex).Path
New-Item -ItemType Directory -Force $OutputDir|Out-Null
$out=(Resolve-Path -LiteralPath $OutputDir).Path
$src=@('src/app/main.c','src/app/rtc_sync.c','src/app/lcd.c','src/app/link_ml.c','src/app/phy_app.c','src/protocol.c')| ForEach-Object {Join-Path $root $_}
Push-Location $out
try{
 & "$avr\avr-gcc.exe" '-mmcu=atmega328pb' '-DF_CPU=16000000UL' '-Os' '-flto' '-mrelax' '-Wall' '-Wextra' '-Werror' '-ffunction-sections' '-fdata-sections' '-DNLP_BAUD=12000UL' '-DNLP_UART_BAUD=250000UL' '-DNLP_TRACE' '-Wl,--gc-sections' "-I$root/src/app" "-I$root/src" '-fstack-usage' '-save-temps' @src -o usage.elf
 if($LASTEXITCODE){throw 'Stack audit build failed'}
 & "$avr\avr-objcopy.exe" -O ihex -R .eeprom usage.elf usage.hex
 if($LASTEXITCODE){throw 'HEX extraction failed'}
 if((Get-FileHash usage.hex).Hash -ne (Get-FileHash $ref).Hash){throw 'Compiler audit output differs from reference HEX'}
 & "$avr\avr-objdump.exe" -d usage.elf | Set-Content -Encoding UTF8 usage.dis
 $su=Get-ChildItem -Filter '*.ltrans.su' | Where-Object Length -gt 0
 if(@($su).Count -ne 1){throw 'Expected one LTO stack usage file'}
 python "$root/tools/stack_bound.py" usage.dis $su.FullName usage.hex
 if($LASTEXITCODE){throw 'Stack audit failed'}
}finally{Pop-Location}
