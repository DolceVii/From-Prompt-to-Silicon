param(
  [Parameter(Mandatory=$true)][string]$AvrBin,
  [Parameter(Mandatory=$true)][ValidateSet('atmega328p','atmega328pb')][string]$Mcu,
  [Parameter(Mandatory=$true)][string]$KeyDirectory,
  [Parameter(Mandatory=$true)][string]$OutputDirectory,
  [ValidateSet(1,2,4,8,16)][int]$Phy=8
)
$ErrorActionPreference='Stop'
$key=(Resolve-Path -LiteralPath $KeyDirectory).Path
if (!(Test-Path -LiteralPath (Join-Path $key 'key.h') -PathType Leaf)) {throw 'Generate key.h outside this repository; see docs/BUILD_GR.md.'}
$repo=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path.TrimEnd('\') + '\'
$out=[IO.Path]::GetFullPath($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory))
foreach($p in $key,$out){
  if (($p.TrimEnd('\')+'\').StartsWith($repo,[StringComparison]::OrdinalIgnoreCase)) {throw 'Key and bootloader outputs must stay outside the repository.'}
}
$null=New-Item -ItemType Directory -Force -Path $out
$elf=Join-Path $out 'dual_root.elf'
$hex=Join-Path $out 'dual_root.hex'
& (Join-Path $AvrBin 'avr-gcc.exe') "-mmcu=$Mcu" "-DNLP_PHY_DIV=$Phy" -DF_CPU=16000000UL -Os -flto -mcall-prologues -mrelax -fno-ipa-cp -fno-tree-scev-cprop -fno-tree-ter -fno-tree-fre -fno-tree-coalesce-vars -ffunction-sections -fdata-sections -Wall -Wextra "-Wl,--gc-sections,--section-start=.text=0x7000" "-I$key" -o $elf (Join-Path $PSScriptRoot 'dual_root.c')
if ($LASTEXITCODE -ne 0) {throw 'Bootloader compilation failed'}
$size=& (Join-Path $AvrBin 'avr-size.exe') $elf
if ($LASTEXITCODE -ne 0) {throw 'avr-size failed'}
$size | Write-Output
$f=$size[1].Trim() -split '\s+'
if (([int]$f[0]+[int]$f[1]) -gt 4096) {throw 'Bootloader exceeds 4096 bytes; do not program.'}
& (Join-Path $AvrBin 'avr-objcopy.exe') -O ihex -R .eeprom $elf $hex
if ($LASTEXITCODE -ne 0) {throw 'HEX generation failed'}
Write-Output "Private bootloader HEX: $hex"

