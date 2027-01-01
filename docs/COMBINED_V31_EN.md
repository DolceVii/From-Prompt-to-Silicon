# NLP-BUS app-v31 profiles

English | [Ελληνικά](COMBINED_V31_GR.md)

The current application architecture retains the memory and trace services introduced together on Node3 in [app-v30](COMBINED_V30_EN.md). Version 31 adds an autonomous RTC display with a customizable first line. Stage 0 and Stage 1 remain unchanged. The earlier physical measurements retain their original deployment versions.

| Node | Current application image | Flash | Static SRAM |
|---|---|---:|---:|
| Node1, ATmega328PB | [Normal PB](../firmware/app_atmega328pb_v31.hex) | 24,074 B | 1,546 B |
| Node2, ATmega328P | [Normal P](../firmware/app_atmega328p_v31.hex) | 24,020 B | 1,546 B |
| Node3, ATmega328PB | [Combined PB](../firmware/app_combined_atmega328pb_v31.hex) | 25,536 B | 1,778 B |

These are compiler resource figures, not measured runtime stack margins. All three profiles retain protocol 2.6. Each node offers two 32 B shared SRAM blocks, for 192 B of logical distributed capacity. Node3 has a separate 208 B trace area for raw edge intervals or a decoded frame. A new copy job and active or armed raw capture exclude one another. The decoded-frame recorder uses the ordinary receive path.

## Autonomous RTC header

The host revision 2.1.0-h3 sends LCD action 4 with a padded, 16-character printable ASCII first line. The MCU renders the second line from the shared RTC time, independently of repeated host commands. The format is `HH:MM:SS dd/mm`, with a trailing quality marker (blank for valid synchronized time, H for holdover, R for reacquisition). Invalid time appears as `--:--:-- --/-- !`. The LCD resource's action mask is 0x1F; the status reply retains its existing Boolean clock field. Static text and the ordinary clock retain actions 2 and 3.

```powershell
python tools/nlpctl.py --uid UID_NODE3 lcd-rtc-header --line1 "NLP-BUS v31"
```

The title is supplied by the host, not discovered from the displayed string. The application stores it in the existing display buffer. Routine clock changes refresh the second row only, while allowing an in-progress first-row refresh to finish. Host applications may change the first line less frequently to show statistics. This does not depend on host polling once per second. A short functional check of the application confirmed successive RTC buffer values after a single title command on both LCD nodes. The readback is not an optical observation of the panels. The actual visual cadence depends on scheduling and LCD hardware.

## Build and verification

Use AVR-GCC 7.3.0-atmel3.6.1-arduino7 in a full Git checkout:

```powershell
.\build_boot.ps1 -Combined -OutputDir build\combined_v31
```

The build produces the normal P/PB and combined PB app-v31 images and the unchanged Stage 1 images. Optional trace-only builds are not the current release profiles. The [release manifest](NLP_BUS_Release_Manifest.json) gives exact hashes and separate historical provenance. The [current portable runtime](../install/NLP_BUS_v31_Runtime.zip?raw=true) is for already provisioned nodes. Firmware updates require authenticated maintenance with the correct target image and an authorized increasing application version.

```sh
python tools/verify_combined_guard.py
python -m unittest discover -s tests -p test_lcd_rtc_header_host.py
mkdir -p build
gcc -std=c11 -Itests/lcd_mock tests/test_lcd_rtc_header.c -o build/lcd_header_test
./build/lcd_header_test
```

The software tests exercise mocked transport and hardware registers. They do not establish physical display cadence or endurance. No previous v29 or v30 measurement is relabeled as v31.
