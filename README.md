# From Prompt to Silicon: Single-Wire AI Control for ATmega

**AI talks to hardware.** NLP-BUS v0.8 Agent IO is an early-stage, single-wire communication protocol connecting an AI assistant on a PC to simple ATmega328P and ATmega328PB microcontrollers.

> **New in v0.8:** discover physical interfaces, inspect free pins, configure peripherals on the fly, and perform real hardware transactions without reflashing the node for each new task.

[Agent IO reference](docs/AGENT_IO_v08.md) · [Technical protocol PDF (GR)](docs/NLP_BUS_v08_Protocol_Reference_GR.pdf) · [User manual PDF (GR)](docs/NLP_BUS_v08_Manual_GR.pdf) · [v0.6 archive](https://github.com/DolceVii/From-Prompt-to-Silicon/releases/tag/v0.6.0)

![Two real 16×2 LCDs showing the same time and date, controlled through a single-wire network of three ATmega nodes](docs/media/v08-dual-lcd-live.jpg)

*My actual three-node workbench: the upper display uses parallel GPIO on Node 3; the lower display uses I²C via a PCF8574-compatible backpack on Node 2. Both show the same PC time and date. The new I²C device was found by scanning the nodes, not by manually supplying its node or address.*

## From a prompt to a working peripheral

I chose a small 8-bit ATmega deliberately. The project is about the communication between AI and hardware, not about a particular LED, display or sensor.

The first version demonstrated live blinking of three LEDs and autonomous firmware updates. The next step was more interesting: **I connected a second 16×2 LCD using I²C and asked the assistant to find it.** It scanned the I²C interfaces of the three nodes, found a responding address **0x27 on Node 2**, and then used the standard PCF8574 backpack pin mapping and read back LCD address-counter values `0x01`, `0x40` and `0x48` to verify communication.

I asked the assistant to display a continuously updated time and date on **both** displays. One used raw parallel GPIO, the other I²C. I did not write the application code for this test or reflash either microcontroller to add an LCD driver. The host generated the hardware operations through the same general-purpose firmware.

### A second demonstration: live PC telemetry

![Two LCDs showing actual Windows statistics from different ATmega nodes](docs/media/v08-pc-stats-live.jpg)

I then asked the assistant to show statistics from my PC. The I²C display showed **CPU and physical RAM usage**; the parallel display showed **system disk capacity used and uptime**. A new task, two interfaces, one common bus. Again, I did not reflash either node. CPU temperature was not exposed by the available Windows sensor providers, so no fictitious value was displayed.

**Automatic discovery is not magic device identification:** the address ACK reveals the node and address of a responding I²C device; the model and pin mapping still need a device description, known wiring or verification. The LCD-specific command logic runs on the PC. The ATmegas do not run an AI model.

```text
AI assistant / host-side device logic
                |
         USB / 115200 baud
                |
         ATmega USB gateway
                |
   ===== NLP-BUS D8, 8 kbit/s =====  + shared GND
      |                         |
  Node 2                    Node 3
  I2C A4/A5                 raw GPIO
  PCF8574 @ 0x27            4-bit LCD
  16x2 LCD                  16x2 LCD
```

## What's new in v0.8 Agent IO

| Feature | What it enables |
| --- | --- |
| Dynamic pin/resource map | See free, claimed and reserved pins, supported modes and feature flags; API version `0x0800`. Configure resources at runtime instead of fixed LED capabilities. |
| GPIO / masked port operations | Input, pull-up, output, open-drain, reads and writes. |
| ADC and PWM | Voltage-compatible analog inputs and hardware PWM on eligible pins. |
| I²C | Configure the hardware bus, discover ACK addresses locally and transact with devices. **Bench-tested with a 16×2 LCD backpack.** |
| SPI | Configurable hardware SPI with chip-select ownership and bounded transactions. |
| 1-Wire | Configure a known safe pin; ROM-search discovery and CRC-checked DS18B20 example. |
| UART | Configurable bounded software UART transactions; USB UART remains reserved. |
| Local I/O sequencer | Up to eight validated steps with GPIO reads/writes, masked port operations and delays ≤2 ms per step. No arbitrary code execution. |
| Agent-facing host API | `nlp_io.py` and `nlp_agent_io.py` expose typed operations and an explicit write guard. |

The frame format, 8 kbit/s nominal physical layer, multi-node addressing, CRC and locally authenticated OTA transport are unchanged. The application is still separate from the bootloader. The new firmware profiles are generic-only: they do not hard-code LED capabilities or preload device-specific application drivers.

The GPIO and LCD communication, I²C discovery, address-counter readback and dual-display test were exercised on real boards. Other interfaces are implemented and covered by offline checks where applicable, but SPI, 1-Wire sensors, firmware UART and matrix-keypad peripherals have not yet been individually validated on this bench.

## Live vs autonomous firmware

| | Live v0.8 control | Autonomous application |
| --- | --- | --- |
| Logic | Host processes the task and issues I/O transactions | Compiled firmware runs locally |
| Reflash for every new task? | **No**, after installing Agent IO once | Yes, for a changed application |
| PC needed? | Yes, for continuous updates | No, while the chip is powered |
| Example | Read a device or update two LCD clocks live | Autonomous LED timing |

The earlier v0.6 demonstration used a prompt to blink green every 1 s, red every 0.5 s, and yellow every 2 s. I tested both live commands and local firmware. The LEDs were only a simple illustration of the same communication architecture.

## Results from the real bench

| Measurement | Result |
| --- | --- |
| MCU profiles | ATmega328P and ATmega328PB, all three nodes running v0.8 at 8 kbit/s |
| Application Flash / static SRAM | 24,850 B / 1,363 B (328P); 25,148 B / 1,363 B (328PB) |
| v0.8 I²C discovery | Node 2, 0x27 (ACK); address-counter reads verified |
| v0.8 parallel LCD | GPIO mapping, DDRAM and custom CGRAM glyph readback verified |
| v0.8 PC telemetry | CPU/RAM on I²C, disk capacity and uptime on parallel LCD, live visual verification |
| Host offline tests | 25/25 passed (including the public examples) |
| Single parallel LCD clock | Approx. 0.94–0.98 s median write time after optimization |
| Dual LCD clock | Approx. 1.70 s median update time for both; skipped seconds possible on the shared bus |
| Earlier v0.6 link trial | 200/200 successful remote GPIO reads at 8 kbit/s |
| Earlier v0.6 Fast OTA | 157 pages: 3′14″ transfer / 4′45″ total |
| Earlier v0.6 Differential OTA | One changed page: 59 s transfer / 2′30″ total |
| Earlier 16 kbit/s trial | Not stable on the three-node setup |

These are measured results for this prototype, not universal timing guarantees. In v0.8 the AVR I²C transaction timeout is 2.5 ms; the LCD at 100 kHz needed short transfers (12 expander bytes per transaction worked). The host clock uses the current PC timestamp rather than counting delayed updates. The timing figures are transaction times, not oscilloscope measurements of LCD pixels.

## Quick start (v0.8)

1. Use an ATmega328P or ATmega328PB and the matching application image. The gateway and all nodes must have compatible firmware/bootloader PHY settings (8 kbit/s). See the [Greek v0.8 manual](docs/NLP_BUS_v08_Manual_GR.pdf).
2. On compatible development boards connect D8 to the shared signal line with a suitable external pull-up, common GND, and one USB gateway. Verify logic levels and wiring for your specific boards. D0/D1 USB serial and D8 NLP-BUS are reserved. Do not blindly drive unknown pins.
3. Install Python dependencies and discover nodes:

```powershell
py -m pip install -r requirements.txt
py nlp_agent.py --port COMx discover
py nlp_io.py --port COMx --node 2 resources
py examples/i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
```

Replace `COMx` and node IDs with your own discovered values. The I²C scan is an address-only probe on the known I²C pins A4/A5, not a scan of arbitrary GPIO. It changes runtime bus configuration, so the script requires explicit permission; incompatible or already-owned pins must be left alone.

For a matching PCF8574 LCD on Node 2 plus a correctly wired parallel LCD on Node 3:

```powershell
py examples/dual_lcd_clock.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

On Windows, the same wiring also supports live PC statistics:

```powershell
py examples/pc_stats_lcd.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

Review the [Agent IO wiring and limits](docs/AGENT_IO_v08.md) first. The demo uses a single host connection; stop it before using another serial client.

## Firmware and local keys

| MCU | v0.8 application-only HEX |
| --- | --- |
| ATmega328P | [firmware/agent_8k/application.hex](firmware/agent_8k/application.hex) · [manifest](firmware/agent_8k/manifest.json) |
| ATmega328PB | [firmware/pb_agent_8k/application.hex](firmware/pb_agent_8k/application.hex) · [manifest](firmware/pb_agent_8k/manifest.json) |

For a new installation, generate your own local key outside the repository. For an existing installation, use the original key, never regenerate it as part of an OTA update. Use the actual MCU signature, the intended target UID and a valid next OTA counter. The bootloader source remains compatible with the v0.6 8 kbit/s authenticated application update mechanism. OTA updates the application, not the bootloader; a different node is required as the USB gateway.

The [v0.8 ISP/OTA build guide](docs/BUILD_GR.md) documents the application profiles, local key flow and ISP/OTA procedure. The v0.8 PDF user manual also walks through installation and runtime device control. No real private key, EEPROM, flash backup, combined HEX, or key-bearing bootloader HEX is distributed. No A/B rollback; keep local ISP recovery available.

## Repository layout

| Path | Purpose |
| --- | --- |
| `NLP_BUS_v041/` | Application source; historical folder name, current Agent IO code |
| `bootloader/` | Bootloader source and local-key build script |
| `firmware/agent_8k/`, `firmware/pb_agent_8k/` | v0.8 application HEX + manifests |
| `nlp_io.py`, `nlp_agent_io.py` | Typed Agent IO client, resource map and tool schema |
| `nlp_agent.py`, `nlp_build.py`, `nlp_upload.py` | Discovery, build and authenticated application update |
| `examples/`, `docs/` | Public examples, protocol/API and user documentation |

The current branch includes only the v0.8 distribution, [quick start](docs/QUICKSTART_EN.md), [bench results](docs/BENCH_GR.md), and [described examples](examples/README.md). The original v0.6 LED distribution, Control Studio, earlier documents and firmware remain available in the [v0.6 archive](https://github.com/DolceVii/From-Prompt-to-Silicon/releases/tag/v0.6.0).

## Γιατί αυτό έχει σημασία

Η v0.8 μετατρέπει τον ATmega σε γενικό κόμβο εισόδων/εξόδων για AI agents. Το AI δεν χρειάζεται να ξέρει εκ των προτέρων σε ποιον κόμβο βρίσκεται ένα περιφερειακό I²C. Στη συγκεκριμένη δοκιμή, αφού σύνδεσα LCD 16×2 μέσω I²C, ζήτησα από το Dot να την εντοπίσει. Ανακαλύφθηκε στον Node 2 στη διεύθυνση 0x27, επιβεβαιώθηκε το interface και ενημερώθηκαν και οι δύο LCD με την ίδια ώρα και ημερομηνία. Ο Node 3 χρησιμοποίησε απλές GPIO, ο Node 2 I²C. Δεν χρειάστηκε νέα εγκατάσταση firmware για την κάθε οθόνη.

Το πρότυπο αυτό θα μπορούσε να εφαρμοστεί σε περισσότερα περιφερειακά ή σε μελλοντικές πλατφόρμες όπως ESP32, Raspberry Pi και Jetson. Η v0.8 παραμένει πειραματική προεπισκόπηση για ATmega και οι άλλες πλατφόρμες **δεν έχουν επιβεβαιωθεί**.

[Εγχειρίδιο χρήσης v0.8 PDF](docs/NLP_BUS_v08_Manual_GR.pdf) · [Τεχνική προδιαγραφή v0.8 PDF](docs/NLP_BUS_v08_Protocol_Reference_GR.pdf)

## Try it on your bench

Reproduced the demo or added a peripheral? [Share your results](https://github.com/DolceVii/From-Prompt-to-Silicon/issues/new). Include MCU, firmware profile, node count, link speed, wiring, and what worked. Keep installation keys and memory backups private.

**Early experimental preview, not production-ready or intended for critical control.**

[MIT License](LICENSE) © 2026 Georgios Kourtidis
