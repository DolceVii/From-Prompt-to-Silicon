# Hardware guide: GPIO and LCD

English | [Ελληνικά](HARDWARE_GR.md)

The new application controls D4 and two types of LCD. The host enables these functions once, and they continue running on the node. The fast session is managed by `adaptive_link.py`. Commands from `nlpctl.py` go through the same controller (they do not open a second serial connection).

## D4 / PD4

Connect an LED with an appropriate current-limiting resistor. D4 HIGH lights the LED in the verified wiring configuration. D0/D1 are USB-UART, D8 is NLP-BUS, and D13 indicates Stage 0. They are not used as general-purpose outputs. The first release supports only D4 through the GPIO API.

```powershell
python tools/nlpctl.py --uid UID on
python tools/nlpctl.py --uid UID status
python tools/nlpctl.py --uid UID off
python tools/nlpctl.py --uid UID blink --interval-ms 500
python tools/nlpctl.py --uid UID stop
```

The `interval-ms` value is half the period (the level changes at each interval), from 20 to 10000 ms. The response includes the state, actual PIN level, interval and transition count. After reset, the function starts in the OFF state.

## LCD 16×2 HD44780

The verified Node3 parallel wiring:

| LCD | Arduino |
|---|---|
| RS | D12 |
| E | D11 |
| R/W | D2, held LOW by the driver |
| D4 | D7 |
| D5 | D6 |
| D6 | D5 |
| D7 | D3 |

Connect VSS to ground, and VDD and VO/contrast according to the LCD board specifications. Use appropriate current limiting for the backlight. The driver does not activate these pins until a config command is issued.

The Node2 LCD has an I²C PCF8574 backpack, with SDA=A4, SCL=A5, common ground and the supply specified for the backpack. The device was detected at address 0x27. The mapping is P0 RS, P1 RW, P2 E, P3 BL, P4 through P7 data. TWI runs at 50 kHz on the verified board. Automatic detection checks known backpack addresses. Do not activate auto-detection on unknown I²C devices with conflicting addresses.

```powershell
python tools/nlpctl.py --uid UID_NODE2 lcd-config --lcd-kind i2c
python tools/nlpctl.py --uid UID_NODE3 lcd-config --lcd-kind parallel
python tools/nlpctl.py --uid UID_NODE2 lcd-status
python tools/nlpctl.py --uid UID_NODE3 lcd-status
```

`ready=1`, `error=0`, `address=39` (0x27) for I²C. The parallel LCD driver cannot read the visible contents of the display. Visual verification is required. The `updates` counter indicates a completed transfer.

```powershell
python tools/nlpctl.py --uid UID_NODE2 lcd-text --line1 "NLP-BUS 2.0" --line2 "Node 2 ONLINE"
python tools/nlpctl.py --uid UID_NODE3 lcd-text --line1 "NLP-BUS 2.0" --line2 "Node 3 ONLINE"
python tools/nlpctl.py --uid UID_NODE2 lcd-clock
python tools/nlpctl.py --uid UID_NODE3 lcd-clock
```

The LCD accepts up to 16 ASCII characters per line. In the current app-v31 profiles, `lcd-clock` enables display of the shared Greek local time and RTC temperature. Dashes appear when shared time or temperature is invalid. Timer0 supplies local monotonic time, not an absolute UTC reference. [RTC](RTC_EN.md).

The new `lcd-rtc-header --line1 "NLP-BUS v31"` command preserves the title and renders the second line locally from RTC. See the [app-v31 guide](COMBINED_V31_EN.md).

## Application protocol

- `0x30` GPIO: payload action, pin, interval/value as little-endian uint16. Reply `0xB0`.
- `0x31` LCD: payload action + data (status=0, config=1, text=2, clock=3, RTC header=4). Reply `0xB1` includes status, kind, ready, address, error, clock, update count and date/time. The current reply also includes TWI status and a retry counter.
- The commands retain the UID/CRC frame format and are managed by the gateway and adaptive controller. Firmware authentication is separate from application commands. The physical bus must remain in a controlled environment.

Functions verified in previous hardware studies: three LEDs ON/OFF and independent blinking, two LCDs with visually verified text, and calendar updates without continuous host commands. Previous 2.1.0 hardware studies also verified local TinyML execution, automatic DS3231 detection and actual time/temperature display buffers on both LCDs.

Author: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.
