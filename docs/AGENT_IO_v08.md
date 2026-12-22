# NLP-BUS v0.8 Agent IO (experimental preview)

A general-purpose node accepts operations, not device-specific applications. It reports its capabilities and current physical resources; the host agent selects a verified electrical interface, uses a datasheet to construct transactions, and verifies responses. The 17-byte NLP-BUS wire format, CRC, bootloader, UID handling, authenticated OTA transport and local key mechanism are unchanged from v0.6.

The new application profiles `agent_8k` (ATmega328P) and `pb_agent_8k` (ATmega328PB) were built and installed on a three-node bench running at 8 kbit/s. These profiles expose only the generic `IO_RAW` interface: no named peripheral capabilities or demo LEDs are predeclared. Legacy capability records are not erased automatically; clear existing legacy claims before upgrading if previously configured. Runtime allocation is volatile. D0/D1 USB UART and D8 NLP data are protected; D13 (IDENTIFY) is available when claimed by hardware SPI. A0–A5 are digital IDs 14–19. The older compatibility profiles remain buildable; use v0.8 Agent profiles for the operations in this document.

## Agent-oriented operations

- `GET <node> IO`: free-pin bitmap; `IO_MAP`: free/claimed/named masks, per-pin mode, API version 0x0800, available pins and features. Machine-readable pin table: `python nlp_io.py --port COMx --node N resources`.
- GPIO modes (input/high impedance, input pull-up, output, open drain), masked port read/write, ADC and PWM with pin checks; configured I2C, hardware SPI, 1-Wire and software UART resource claims.
- `IO_SCAN`: local bounded I2C address scan (14-byte bitmap, no payload writes) or one 1-Wire ROM search branch (8-byte ID + last discrepancy). Unknown addresses are not proof of device type. 1-Wire candidate pins must be known safe; multiple devices are searched by the host using ROM branch state and CRC validation.
- `IO_SEQ`: up to 8 operations from the 32-byte staged buffer; writes/reads and masked port operations against already configured pins; delays <=2 ms per step. Validate all operations before changing a single output. Output returns only actual GPIO reads. No arbitrary code execution, loops or unbounded timing. Sequence is a deterministic primitive, not a Linux runtime.
- `nlp_agent_io.py`: JSON tool schemas and a typed dispatcher with an explicit physical-write guard. `nlp_io.py`: device examples including externally powered DS18B20 via ROM match and scratchpad CRC, generic LCD, matrix keypad open-drain row scan with pull-up columns and bounded sequencer. Matrix keypads have no device ID; wiring must be known and ghosting can occur with multiple keys.

```text
python nlp_agent_io.py
python nlp_io.py --port COMx --node N resources
python nlp_io.py --port COMx --node N --allow-write i2c-scan
python nlp_io.py --port COMx --node N --allow-write --pin 4 onewire-scan
```

Replace COMx and N with the serial port and verified node ID. Only run hardware examples for verified, voltage-compatible wiring. Software UART is bounded and not a general asynchronous high-speed data logger. The pin map says what firmware owns, not what is electrically connected. No blind pin discovery or writes to unknown peripherals.

## Bench evidence: automatically locate an I2C display

The host requested I2C scans on the A4/A5 interface of three nodes. One node responded at address `0x27` (Node 2 in the demonstration); the other two had unavailable I2C buses, not confirmed empty buses. This automatically located the responding peripheral on the shared NLP-BUS, without a new LCD-specific firmware upload. An I2C ACK identifies only the address. Based on the supplied 16x2 LCD type and the conventional PCF8574 backpack layout, the host initialized the LCD and read back its address counter at 0x01, 0x40 and 0x48; all matched. This confirms the expected control/data mapping on that module, not a unique I2C device identifier.

```text
python examples/i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
```

The example probes standard I2C pins only, claims them temporarily, uses 100 kHz, sends address probes rather than device payloads, and releases the interface. Supply external pull-ups and common ground; do not connect 5 V pull-ups to a 3.3 V-only input. A timeout is reported separately from an empty scan.

## Two 16x2 displays driven live from one host

The parallel display was on Node 3 and the I2C display on Node 2. Both used the same date/time snapshot from the PC, rendered as HH:MM:SS and DD/MM/YYYY, without changing the installed v0.8 application or bootloader. The bus delivers the updates sequentially, so exact simultaneous change is not guaranteed. The photographed bench showed matching date/time on both. The measured median complete dual update was approximately **1.70 s**, with occasional skipped seconds to catch up with the PC clock; the parallel-only optimized host path was approximately 0.98 s per ordinary update. These are host transaction measurements, not guaranteed display refresh periods or oscilloscope measurements. The LCD-specific driver stays on the PC. A running host and serial connection are needed for live clock updates.

### Required wiring for the example

| LCD signal | Parallel node | I2C backpack |
| --- | --- | --- |
| RS | Arduino D12 | PCF8574 P0 |
| RW | Arduino D2 (not GND) | P1 |
| E | Arduino D11 | P2 |
| D4 | Arduino D7 | P4 |
| D5 | Arduino D6 | P5 |
| D6 | Arduino D5 | P6 |
| D7 | Arduino D3 | P7 |
| Backlight | per module specification | P3, active high |
| SDA/SCL | not used | Arduino A4/A5 |

Verify each connection, module supply voltage, contrast circuit and common GND before enabling physical writes. Do not ground D2 while used as RW. The I2C layout is the common YwRobot-style wiring; other backpacks can differ. The PCF8574 uses standard-mode I2C. Large 30-byte writes exceeded the observed 2.5 ms firmware Wire timeout at 100 kHz, whereas chunks of 12 bytes worked; the example keeps each write to at most 12 bytes and ends batches at LCD-byte boundaries.

```text
python examples/dual_lcd_clock.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

Default run is 60 seconds; use `--duration 0` for continuous operation until Ctrl+C. The two verified nodes must be distinct. The parallel pin claims remain configured after stopping so the last display persists; only reuse them with `--reuse-parallel` when the documented wiring is unchanged and the pins are still output-mode GPIO. Otherwise reset or explicitly release the claims before reusing them. The I2C claim is released on exit. This host example must have exclusive access to the serial port; do not run it alongside uploads, GUI or other serial clients.

## Additional live example: Windows PC metrics

The same two connected 16x2 LCDs were used to display real host measurements: CPU utilization and physical RAM load on the I2C LCD, disk capacity used and system uptime on the parallel LCD. The Windows host uses native GetSystemTimes, GlobalMemoryStatusEx and GetTickCount64, plus the standard Python disk_usage function. This requires no new image on either node. CPU temperature was unavailable from the host's hardware sensor providers and was not invented. Disk percentage is allocated volume capacity, not disk I/O activity.

```text
python examples/pc_stats_lcd.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

The example requires Windows and the same verified wiring, exclusive serial access, and PCF8574 mapping as the clock example. It samples every 3 seconds after the preceding update completes by default, sends only changed spans, and runs for 60 seconds unless changed with `--duration`. Select a different volume with `--disk` and use `--reuse-parallel` only if prior parallel LCD claims match the verified wiring. The generalized public script was tested offline and its Windows metric providers were smoke-tested locally; the actual bench demonstration used the equivalent original script.
## Build evidence and validation scope

| MCU | Application Flash | Free within 28672 B | Static SRAM | Remaining SRAM |
| --- | ---: | ---: | ---: | ---: |
| ATmega328P | 24850 | 3822 | 1363 | 685 |
| ATmega328PB | 25148 | 3524 | 1363 | 685 |

The application HEX files and manifests are supplied in `firmware/agent_8k` and `firmware/pb_agent_8k`. They are application-only (address range below 0x7000) and do not contain the installation key. The 4 KiB bootloader is unchanged; first-time installation needs a locally generated key and a locally built bootloader, and existing installations use their own key and fresh OTA counters. Never distribute key files, bootloader images containing a key, combined HEX, EEPROM or flash backups.

All 25 host-side offline tests passed, including eight added tests for the reusable public examples. The generalized CLI examples were tested offline; the hardware measurements above were made with the original bench scripts. The three v0.8 nodes reported API 0x0800, the 8 kbit/s profiles and a bounded local GPIO sequence guard. On-target tests demonstrated the parallel LCD, physical LCD data/AC readback, custom glyph writes, I2C discovery, PCF8574 LCD address-counter readback and the dual-clock demo. SPI, 1-Wire, software UART, matrix keypad and broader sensor configurations are implemented but not bench validated on v0.8. The SRAM reserve is a static linker estimate, not stack high-water; further electrical and multi-master qualification remains required. This is an experimental preview, not production-qualified hardware or software.


