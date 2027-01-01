# Build and check memory regions without programming a device.
param([ValidateSet("atmega328p","atmega328pb","all")][string]$Mcu="all",
      [int]$BusBaud=12000,[int]$UartBaud=250000,[string]$PrivateKeyHeader="",
      [string]$OutputDir="build\candidate",[switch]$Trace,[switch]$Combined)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$avr=Join-Path $env:LOCALAPPDATA 'Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin'
if($env:NLP_AVR_GCC_BIN){$avr=$env:NLP_AVR_GCC_BIN}
if($Combined -and $Mcu -eq 'atmega328p'){throw 'Combined experimental firmware is limited to ATmega328PB'}
if($BusBaud -lt 1000 -or $BusBaud -gt 250000){throw "Invalid D8 rate"}
if($UartBaud -lt 9600 -or $UartBaud -gt 2000000){throw "Invalid UART rate"}
$production=![string]::IsNullOrWhiteSpace($PrivateKeyHeader)
if($production){
 if($Mcu -eq 'all'){throw "Per-chip production root only"}
 $PrivateKeyHeader=(Resolve-Path -LiteralPath $PrivateKeyHeader).Path
 if($OutputDir -notmatch 'private'){throw "Production root output must stay under private/"}
}
New-Item -ItemType Directory -Force -Path $OutputDir|Out-Null
$targets=if($Mcu -eq "all"){@("atmega328p","atmega328pb")}else{@($Mcu)}
function Check-Size($elf,[int]$max,[bool]$NoData){
 $line=(& "$avr\avr-size.exe" $elf|Select-Object -Last 1).Trim() -split '\s+'
 $text=[int]$line[0];$data=[int]$line[1];$bss=[int]$line[2]
 if(($text+$data -gt $max) -or ($NoData -and $data -ne 0)){throw "Invalid Flash layout: $elf text=$text data=$data max=$max"}
 Write-Output "$elf Flash=$($text+$data)/$max Static RAM=$($data+$bss)"
}
foreach($m in $targets){
 $base=@("-mmcu=$m","-DF_CPU=16000000UL","-Os","-flto","-mrelax","-Wall","-Wextra","-Werror","-ffunction-sections","-fdata-sections")
 $rootFlags=@("-mcall-prologues","-fipa-pta","-fno-partial-inlining","-fno-ipa-sra","-fno-tree-scev-cprop","-fno-tree-dse","-fno-tree-coalesce-vars","-nostartfiles","-Wl,--gc-sections,--relax,--section-start=.text=0x7000,-u,__vectors,-e,__vectors","-DNLP_RECOVERY_BAUD=${BusBaud}UL","-DNLP_UART_BAUD=${UartBaud}UL")
 if($production){$rootFlags+=@("-include",$PrivateKeyHeader)}else{$rootFlags+=@("-DNLP_TEST_BUILD")}
 $out=Join-Path $OutputDir "root_$m.elf"
 & "$avr\avr-gcc.exe" @base @rootFlags src/boot/root_start.S src/boot/root.c src/boot/update.c src/boot/platform_avr.c src/common/chaskey.c -o $out
 if($LASTEXITCODE){throw "Root compilation failed"}
 Check-Size $out 4096 $true
 if($production){
  & "$avr\avr-objcopy.exe" -O ihex -R .eeprom $out (Join-Path $OutputDir "root_$m.hex")
  if($LASTEXITCODE){throw "Root HEX failed"}
 }
 $out=Join-Path $OutputDir "stage1_$m.elf"
 & "$avr\avr-gcc.exe" @base '-Wl,--gc-sections,--section-start=.text=0x6800' src/boot/stage1.c -o $out
 if($LASTEXITCODE){throw "Stage1 compilation failed"}
 Check-Size $out 1920 $false
 & "$avr\avr-objcopy.exe" -O ihex -R .eeprom $out (Join-Path $OutputDir "stage1_$m.hex")
 $out=Join-Path $OutputDir "app_${m}_v31.elf"
 & "$avr\avr-gcc.exe" @base "-DNLP_BAUD=${BusBaud}UL" "-DNLP_UART_BAUD=${UartBaud}UL" '-Wl,--gc-sections' '-Isrc/app' '-Isrc' src/app/main.c src/app/rtc_sync.c src/app/lcd.c src/app/link_ml.c src/app/phy_app.c src/protocol.c -o $out
 if($LASTEXITCODE){throw "App compilation failed"}
 Check-Size $out 26496 $false
 & "$avr\avr-objcopy.exe" -O ihex -R .eeprom $out (Join-Path $OutputDir "app_${m}_v31.hex")
 if($LASTEXITCODE){throw "App HEX failed"}
 if($Trace){
  $out=Join-Path $OutputDir "app_trace_${m}_v31.elf"
  & "$avr\avr-gcc.exe" @base "-DNLP_BAUD=${BusBaud}UL" "-DNLP_UART_BAUD=${UartBaud}UL" '-DNLP_TRACE' '-Wl,--gc-sections' '-Isrc/app' '-Isrc' src/app/main.c src/app/rtc_sync.c src/app/lcd.c src/app/link_ml.c src/app/phy_app.c src/protocol.c -o $out
  if($LASTEXITCODE){throw "Trace app compilation failed"}
  Check-Size $out 26496 $false
  & "$avr\avr-objcopy.exe" -O ihex -R .eeprom $out (Join-Path $OutputDir "app_trace_${m}_v31.hex")
  if($LASTEXITCODE){throw "Trace app HEX failed"}
 }
 if($Combined -and $m -eq 'atmega328pb'){
  $out=Join-Path $OutputDir "app_combined_atmega328pb_v31.elf"
  & "$avr\avr-gcc.exe" @base "-DNLP_BAUD=${BusBaud}UL" "-DNLP_UART_BAUD=${UartBaud}UL" '-DNLP_TRACE' '-DNLP_COMBINED' '-Wl,--gc-sections' '-Isrc/app' '-Isrc' src/app/main.c src/app/rtc_sync.c src/app/lcd.c src/app/link_ml.c src/app/phy_app.c src/protocol.c -o $out
  if($LASTEXITCODE){throw "Combined experimental app compilation failed"}
  Check-Size $out 26496 $false
  & "$avr\avr-objcopy.exe" -O ihex -R .eeprom $out (Join-Path $OutputDir "app_combined_atmega328pb_v31.hex")
  if($LASTEXITCODE){throw "Combined experimental app HEX failed"}
 }
}
