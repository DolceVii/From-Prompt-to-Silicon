# LEGACY: fixed 8-byte PHY demonstration only. Current NLP-BUS 2.1.0 uses build_boot.ps1 -Trace.
param([int]$Baud=12000,[int]$UartBaud=57600,[string]$OutputDir="build")
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$avr=Join-Path $env:LOCALAPPDATA 'Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin'
if($Baud -lt 1000 -or $Baud -gt 250000){throw "Experimental PHY range: 1000-250000"}
if($UartBaud -lt 9600 -or $UartBaud -gt 2000000){throw "UART range: 9600-2000000"}
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$targets=@(@{id=1;mcu='atmega328pb'},@{id=2;mcu='atmega328p'},@{id=3;mcu='atmega328pb'})
foreach($t in $targets){
    $out=Join-Path $OutputDir "node$($t.id)_$Baud"
    if($UartBaud -ne 57600){$out+="_uart$UartBaud"}
    & "$avr\avr-gcc.exe" "-mmcu=$($t.mcu)" '-DF_CPU=16000000UL' "-DNODE_ID=$($t.id)" "-DNLP_BAUD=${Baud}UL" "-DNLP_UART_BAUD=${UartBaud}UL" -std=gnu11 -Os -Wall -Wextra -Werror -ffunction-sections -fdata-sections '-Wl,--gc-sections' src/main.c src/phy.c src/protocol.c -o "$out.elf"
    if($LASTEXITCODE){throw 'Compilation failed'}
    & "$avr\avr-objcopy.exe" -O ihex -R .eeprom "$out.elf" "$out.hex"
    if($LASTEXITCODE){throw 'HEX conversion failed'}
    & "$avr\avr-size.exe" "$out.elf"
    if($LASTEXITCODE){throw 'Size failed'}
}
