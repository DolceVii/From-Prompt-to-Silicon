# NLP-BUS app-v30 installation guide (Windows)

English | [Ελληνικά](TUTORIAL_GR.md)

This guide covers the current app-v30 firmware and host revision 2.1.0-h2. For already provisioned nodes, the [portable runtime](../install/NLP_BUS_v30_Runtime.zip?raw=true) includes the host tools and current application images. Initial provisioning and compilation require a full checkout; run the following commands there. When this Stage 0 series is already installed, ISP is not required again. The procedure continues at Step 4.

## 1. Materials and wiring

The verified experiment used Node1/Node3 ATmega328PB and Node2 ATmega328P, operating at 16 MHz on 5 V Arduino-compatible boards, with a shared D8/PB0/ICP1 line pulled up to 3.3 V and a common ground. D8 remains an input when HIGH and is driven only LOW. Do not connect it to a source that actively drives HIGH. Check the common ground, compatible voltage levels, clock and actual rise time. The USB-UART adapter must have levels compatible with the board. CH340 and FTDI were used in the initial test. The D13/PB5 LED indicates bootloader operation, while D4 is supported as an LED output with autonomous timing.

```
                           3,3 V
                             |
                          pull-up
                             |
       D8 Node1  -----------+-----------  D8 Node2
                             |
                          D8 Node3
       GND Node1 -------- GND Node2 ----- GND Node3
```

Wiring changes require power to be disconnected. Each board uses one defined power supply to avoid unintended parallel supply through ISP/USB.

## 2. Host tools

- Windows, Python 3.10+ and `pyserial`.
- AVR-GCC toolchain with ATmega328P and 328PB support (tested: 7.3.0-atmel3.6.1-arduino7).
- AVRDUDE 8.0.0 with `m328p`, `m328pb` and `stk500v1` definitions (tested: 8.0.0-arduino1).
- Arduino IDE for the initial ArduinoISP sketch on the separate programmer. [Arduino software](https://www.arduino.cc/en/software), [Arduino ISP documentation](https://docs.arduino.cc/built-in-examples/arduino-isp/ArduinoISP/), [AVRDUDE](https://github.com/avrdudes/avrdude).

Run `SETUP_WINDOWS.cmd`. It installs `pyserial` and checks the default Arduino15 paths. If the tools are installed elsewhere, set the paths in PowerShell (AVRDUDE_HOME must contain `bin/avrdude.exe` and `etc/avrdude.conf`):

```powershell
$env:NLP_AVR_GCC_BIN = "C:/path/to/avr-gcc/bin"
$env:NLP_AVRDUDE_HOME = "C:/path/to/avrdude"
python -m pip install -r requirements.txt
python -m serial.tools.list_ports -v
```

Optional compilation without programming a microcontroller:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File build_boot.ps1 -Trace -Combined
python -m unittest discover -s tests -v
python tools/verify_combined_guard.py
```

The generic application code and Stage 1 are already in `firmware/`. Stage 0 is not distributed as a shared HEX file. It is generated with a separate key for each device.

## 3. Initial Stage 0 programming (once)

Use a separate Arduino running the ArduinoISP sketch (STK500v1, 19200 baud). For a classic Uno/Nano ATmega328P programmer, connect D10 to target RESET, MOSI to MOSI, MISO to MISO, SCK to SCK, common GND and an appropriate power supply. Use the ICSP headers and follow the instructions for the specific board. Do not confuse the ISP COM port with the target's USB port.

Initial installation **erases the old application and EEPROM**. The tool requires two independent Flash/EEPROM readbacks, verification of the signature and fuses, and a third readback before programming. Keep the `private/` directory in a secure local backup. Do not disclose the key or private root HEX file.

Example for Node1 (328PB) with the ISP on COM7:

```powershell
python tools/provision.py --node 1 prepare
python tools/provision.py --node 1 --port COM7 backup
python tools/provision.py --node 1 --port COM7 --confirm-node 1 install
```

For Node2 (328P) and Node3 (328PB), change `--node` accordingly and confirm the physical target. Wait until each installation finishes before disconnecting ISP. Normally, `Initial root and EEPROM verified` appears and D13 then blinks.

**Fuses:** the hardware test used low=FF, high=D8, extended=FD. The programmer does not alter fuses that are already configured this way. A compatible 16 MHz board with high fuse DA or another value in the D8 to DF range requires a 4 KiB boot section and BOOTRST. Use `--configure-boot-fuses` in both `backup` and `install` only after confirming compatibility. This option modifies only the three boot bits in the high fuse. This fuse-change path has been logically verified, not tested on a second physical board. The tool stops when it encounters an unrecognised configuration. No clock fuse changes or use of `-F`.

If backup fails, its files are retained. The ISP cable, power supply and chip type are checked before another installation attempt.

## 4. Discovery and update over USB

Disconnect the node from ISP, connect it to the NLP-BUS and use its own USB-UART adapter. For initial discovery, Stage 0 runs at 250000 baud (USB), 12000 bit/s (D8). Example on COM8:

```powershell
python tools/updater.py --port COM8 --baud 250000 discover
```

Copy the actual 22-hex-character UID from the result. For Node1/328PB, for example, replace `UID` with the actual UID:

```powershell
python tools/updater.py --port COM8 --baud 250000 upload --legacy-quiet --uid UID --key-file private/node1/key.bin --component stage1 --version 1 --hex firmware/stage1_atmega328pb.hex
python tools/updater.py --port COM8 --baud 250000 upload --legacy-quiet --uid UID --key-file private/node1/key.bin --component app --version 30 --hex firmware/app_atmega328pb.hex --run
python tools/updater.py --port COM8 --baud 250000 discover
```

The `--legacy-quiet` argument is required for initial installation from Stage 0 without an application, or for recovery of older firmware that does not support leases. Before using it on a shared bus, ensure communication is temporarily quiet. For subsequent updates of a compatible application supporting maintenance leases, do not use it. Automatic maintenance is enabled by default.

Use the correct image for each node: Node1 normal PB (`app_atmega328pb.hex`), Node2 normal P (`app_atmega328p.hex`), Node3 combined PB (`app_combined_atmega328pb_v30.hex`). Node3 uses PB Stage 1; Node2 uses P Stage 1. In a fresh installation, the example version 30 applies to the application, not Stage 1. All 15 Stage 1 page commands and 207 application page commands must be accepted, and `VERIFIED` must appear. The final discovery should report `application`. For subsequent updates, use an authorized version greater than the installed version, independently for each component. Do not reuse a version for a different image.

## 5. Updating another node through NLP-BUS

With at least one node in `application`, **there is no need to move the USB connection** to update another node. Add the other node with Stage 0 already installed. Run discovery over the gateway's USB connection. Use the UID, private key and correct HEX of the **target**, not the gateway. The same upload commands work over D8. For existing updated nodes, use normal upload without `--legacy-quiet`. The updater identifies the gateway, checks the known nodes, acquires a maintenance lease and restores target settings when `--run` is used. See the [maintenance guide](MAINTENANCE_EN.md). Perform one update at a time. RUN restores the application. The tests used two different USB gateways and six paths to the three nodes.

## 6. Fast adaptive operation

Once every node reports `application`, use the `RUN_ADAPTIVE.cmd` script or:

```powershell
python tools/adaptive_link.py --port COM8
```

The controller automatically detects the USB gateway and the other UIDs. The optional --gateway and --remote arguments allow explicit selection. The controller starts at 500 kbaud USB and 48 kbit/s D8, tests packets, renews the temporary session and monitors communication. It can repeat a failed probe up to two times. Initial losses, recoveries and final failures are counted separately. For USB, two final failures in a rolling window of 50 checks or at least 10% initial losses (at least 20 samples and three initial failures) can trigger a rate reduction. On D8, only two final failures in the window trigger reduction. Recovered initial failures are recorded but are not enough on their own to trigger this decision. If lower rates remain available, the controller reduces the rate and requalifies: USB from 500 to 250 kbaud, and D8 from 48 to 36, 24 and 12 kbit/s. The controller was tested with real failures at 1 Mbaud/56 kbit/s. Stage 0 always remains at the safe rates.

To stop gracefully, use another console:

```powershell
New-Item -ItemType File -Force build/adaptive_stop
Get-Content build/adaptive_state.json
```

When status becomes `stopped`, the low rate has been restored. If the controller is forcibly closed or the USB connection is interrupted, temporary rates expire in about 12 s. The updater asks the local controller to stop before opening the serial port. Do not use a second serial monitor concurrently.

## 7. GPIO, LED and LCD

See the [hardware guide and commands](HARDWARE_EN.md) and [RTC shared-time guide](RTC_EN.md).

## 8. TinyML

See the [training and inference guide](TINYML_EN.md). The controller receives the nodes' recommendations but verifies the rate through real communication.

## 9. Autonomous node collaboration

See the [peer-to-peer guide](PEER_EN.md) for assigning work from one microcontroller to another without continuous PC involvement.

## 10. Self-description and AI agent interface

See the [agent guide](AGENT_EN.md) and [tool schema](AI_TOOLS.json). Inventory and semantic commands use live descriptions from the chips.

## 11. What was verified and what was not

In previous hardware studies, Stage 0 was installed once on the three nodes. Writing Stage 1 and the application through USB and D8 was verified, and the combined rate tests passed 900/900 packets at 500 kbaud/48 kbit/s. Verification covered 6/9 routes through Node1 and Node3, GPIO D4, two LCDs and local TinyML execution on all three nodes. See the [detailed results](BOOT_BUILD_TEST_EN.md) and [architecture](BOOT_PROTOCOL_DRAFT_EN.md). [Experimental stability results](STABILITY_EN.md). The measurements cited here retain their original deployment versions and are not an app-v30 endurance result. Using different hardware requires new measurements rather than assuming these rates apply universally.

## 12. Protection and licence

The `private/` directory is retained locally or in a controlled encrypted backup. The `LICENSE` is MIT. Application images are public, but each installation generates its own key. Do not disclose the production Stage 0 or Flash/EEPROM dumps.

## Distributed shared SRAM and digital capture

All three current app-v30 nodes provide the `mem.shared` service, with two 32 B regions per node, for 192 B of logical capacity. The commands sm-info/open/read/cas/copy/job-status are described in the [PEER guide](PEER_EN.md). Node3 uses the combined PB profile, retaining a distinct 208 B trace area for decoded frames or raw edges. Raw capture and an active local copy job are mutually exclusive. See the [combined-profile guide](COMBINED_V30_EN.md) and [trace guide](TRACE_EN.md). Do not use a second serial communication program during testing or programming.

## Unified offline release verification

The complete current firmware profiles are compiled with `build_boot.ps1 -Trace -Combined` (not with the historical PHY demo `build.ps1`). From a clean copy on the Windows PC:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File VERIFY_OFFLINE.ps1
```

The runner checks Python, native C, the historical AVR build and exact published HEX files, data and archive. Run `python tools/verify_combined_guard.py` for current combined-profile guards and `python tools/build_v30_runtime.py --check` for the portable runtime. It does not open COM, install tools or require keys. It requires the already documented AVR-GCC and MSVC Build Tools. AVR simulation and physical experiments are separate checks.
