# NLP-BUS: Status of the first controlled bench build

English | [Ελληνικά](BOOT_BUILD_TEST_GR.md)
24/12/2026

- Stage 0 P: 4084/4096 B, PB: 4054/4096 B, static SRAM 238 B. Actual private per-node builds fit, without public Stage 0 HEX files containing keys.
- Stage 1 P: 156 B, PB: 232 B, reserved 1920 B image + 128 B metadata. First updatable manager: handoff to Stage 0 after Stage 0 verifies both images.
- App P: 2420 B, PB: 2482 B, static SRAM 760 B. Initial application with UID discovery, USB/D8 gateway and boot entry. LED/LCD drivers, full application multi-master operation, TinyML and dynamic high-speed PHY are not yet in production.
- Chaskey-12 selected after comparing sizes. Full 128-bit tag, 128-bit key, ISO/IEC 29192-6, domain separation for manifest, page and full image. AES-CMAC passed 3 NIST tests in the AVR simulator, but the root exceeded 4 KB.
- Chaskey-12: 7 ISO numerical vectors (64-bit prefix, full tag issued) passed on host and AVR simulator (test_result=165).
- 20/20 OTA mechanism assertions in AVR simulator with mock Flash/EEPROM (corruption, wrong UID, boundaries, interruption, resume, readback, duplicate, rollback, corrupt image).
- Host: 6 unit tests (Chaskey, parser, framing, manifest, watcher). Generated app/stage1 HEX files were accepted by a strict parser.
- The SPM test in MPLAB SIM did not produce a confirmed result and was stopped without physical programming. Actual SPM, D8 rise time, speed and the 9 OTA paths remain pending. A controlled installation on one node is required first. No physical programming has yet taken place.
- Bring-up proposal: Node1 first (PB/COM8) with separate ISP. Double read/backup of Flash+EEPROM+fuses, signature verification, root only with private key and EEPROM floors. After verifying lock, UID via UART, Stage1 and App via new host. Only after Node1 has been tested do we proceed to Node2 and Node3 through ISP for initial Stage0, with all other images through USB/NLP.
- Related sources: https://www.iso.org/standard/71116.html (Chaskey-12), https://cosicdatabase.esat.kuleuven.be/backend/publications/files/journal/2598 (author's proposal), Microchip AVR datasheets and AVR947 in BOOTLOADER_RESEARCH_GR.md.

### Node1: Initial ISP installation (24/12/2026)

The ATmega328PB was programmed via COM7: 4054 bytes Stage 0, full Flash readback, unchanged fuses FF/D8/FD, lock CF verified. An EEPROM addressing failure was identified in the standard STK500 page access mode of Arduino ISP. The initial EEPROM backups are not considered reliable for full recovery. The Flash backup was verified. The new EEPROM was independently verified twice across all physical addresses 0-1023 using STK500 UNIVERSAL SPI and provision.py was corrected. A physical USB test of Stage 1 and the application remains pending.

### Node1: Actual USB test

COM8 at 250000 baud, factory UID UID_NODE1, INFO from Stage 0. Stage 1 v1: 15/15 pages, 0.37 s. Application v1: 207/207 pages, 4.73 s. INFO confirmed application execution. On the same open serial connection, without ISP or disconnection, the active application entered the Stage 1 v2 update (3.41 s), returned to active application, performed application v2 update (6.69 s), then returned application INFO. The images were verified by Stage 0, including the MAC. The first actual local update was completed. Verification of other nodes, D8 communication and higher rates remains pending.

### Node2: ISP and remote update

ATmega328P, ISP COM7: double read of Flash and 1024 bytes EEPROM using UNIVERSAL SPI, Stage 0 4084 bytes, unchanged fuses, lock CF. USB on Node1 COM8 at 250000 baud, D8 at 12000 bit/s. UID UID_NODE2 was recognized in boot. Stage 1 v1 5.82 s and application v1 39.65 s, all 15 and 207 pages verified. Application execution confirmed. The second update from active application revealed that the initial 5 s BEGIN retry misses the entry window. Changed to 350 ms retry: Stage 1 v2 5.44 s and application v2 41.06 s, successful recognition of both nodes in application mode. 6/6 host tests passed.

### Node3: ISP and remote update

ATmega328PB, ISP COM7: double read of Flash and EEPROM using corrected method, 4054 bytes Stage 0 and lock CF, unchanged fuses. Via Node1 (COM8), factory UID UID_NODE3 recognized and update successful through D8: Stage1 v1 2.77 s, application v1 36.55 s. Subsequently, all three nodes replied to INFO with application state.

### Node3 USB gateway (FTDI, COM6)

D8 12000 bit/s and USB 250000 baud. With USB connected exclusively to Node3, the three paths were checked: to Node1 Stage1 v3 5.33 s, app v3 37.74 s, to Node2 Stage1 v3 5.80 s, app v3 37.78 s, and locally to Node3 Stage1 v2 5.90 s, app v2 8.87 s. In all three cases, INFO confirmed an active application after the update.

### Measurements of speed limits (physical hardware)

USB on Node1 COM8 (CH340), three active nodes. speed_probe application: Node1/Node2 app v4, Node3 app v3. Temporary rate change lasts 12 s and returns automatically to D8 12000 bit/s and USB 250000 baud upon expiry. Stage 0 remains unchanged. USB 250 kbaud 30/30, 500 kbaud 30/30 and in the second test 500/500 packets of 64 bytes, 2.902 s. 1 and 2 Mbaud 0/30 with existing code. D8 at 12/24/36/48 kbit/s 24/24 packets of 48 bytes per rate, at 48 kbit/s an additional 200/200, at 50 kbit/s 40/40, 52 kbit/s 39/40, 54 kbit/s 33/40, 56 kbit/s 14/40, 60 kbit/s 1/40, and at 64/80/100 kbit/s 0/24. Recommended operating rate is 48 kbit/s D8 and 500 kbaud USB, with fallback 12 kbit/s/250 kbaud. The procedure ended with application INFO for all three nodes. 6/9 Stage1/application update paths through Node1 and Node3 were verified.

### Combined test and adaptive link

Three cycles with simultaneous USB 500000 baud and D8 48048 bit/s: 300/300 local 64-byte packets and 600/600 remote 48-byte packets, 900/900 total. New adaptive firmware (Node1/2 app v5, Node3 app v4), 3500 B Flash on 328P / 3562 on 328PB, 777 B static RAM. Stage 0 did not change. The controller initially tested USB 1 Mbaud / D8 56 kbit/s: USB 0/20, reduced to 500 kbaud (20/20) but D8 5/12 and 5/12, reduced to 48 kbit/s and USB 20/20 and D8 12/12 passed per connection. A continuous session was then enabled with lease renewal and loss checking. Two losses in a rolling window of 50 checks cause a downgrade. If the host stops, firmware returns to 250 kbaud/12 kbit/s. The updater requests a graceful stop of the controller before opening the port.

### GPIO D4 and autonomous operation

On the three nodes, with active 500 kbaud USB and 48 kbit/s D8 session, new application with GPIO D4: successful ON/OFF commands and readback of actual PIN level. Autonomous transitions were scheduled every 500 ms (Node1), 250 ms (Node2), 1000 ms (Node3). Transition counters increased without repeated commands and the user confirmed visually that all three LEDs blinked. Commands are executed via nlpctl.py and the adaptive controller.

### LCD 16×2 and autonomous date/time display

Node2 ATmega328P: I²C LCD backpack 0x27, 50 kHz TWI, driver restart on transient failure. Node3 ATmega328PB: parallel LCD, RS D12, E D11, RW D2 (LOW), LCD D4/D5/D6/D7 to D7/D6/D5/D3. Initially there were I²C errors and incorrect RW configuration. After correction, both LCDs reported ready=1, error=0, completed write, and the user visually confirmed the text. The host supplied date/time once, the nodes independently advanced the clock and refresh counter (from 5 to 11, six seconds), without continuous transmission of time. Operation stops or requires resynchronization after reset because RTC has not yet been added. Node2 uses app v8, Node3 app v7, gateway Node1 app v7.

### TinyML: Actual local inference (25/12/2026)

Binomial logistic regression model with 568 actual training packets and 600 additional validation packets at 48 kbit/s, fixed-point Q8, PROGMEM LUT. App 6414 B on 328P / 6476 B on 328PB, 841 B static SRAM. Node1 app v8, Node2 v9, Node3 v8. 21/21 predictions at 48, 50, 52, 54, 56, 60 and 64 kbit/s agreed exactly with the Python reference on all three nodes. Typical recorded inference time 149 cycles = 9.3125 μs at 16 MHz (44 cycles in clipping). All three returned a 48 kbit/s recommendation and the host performed actual qualification at 500 kbaud USB/48 kbit/s D8. GPIO and LCD functions were restored and both clocks displayed 25/12/2026 with refresh/zero errors. The model is specific to the training hardware, does not change Stage 0 and is not a general reliability guarantee.

### Peer-to-peer and collision recovery (25/12/2026)

First peer offload application: Node2 requested inference at 56 kbit/s from Node3 (385‰), Node3 requested 54 kbit/s from Node2 (817‰). 19/19 initial jobs succeeded. Then the USB controller was stopped for 30 s with all nodes powered. From the counter increases, subtracting a conservative upper bound for jobs in the interval before/after interruption, at least 29 completions during the host-free interval were demonstrated. Total 181/187 through reconnection, with losses during collision/transition periods.

Improvements: up to 2 retries per same ticket, last-result cache on the worker, 256-byte UART buffer. The host distinguishes initial losses recovered from real failures and downgrades only after two final failures or persistent initial loss ≥10%. Final firmware: 8026 B Flash on 328P / 8088 on 328PB, 1162 B static RAM. Node1 app v10, Node2 v11, Node3 v10. Three simultaneous jobs: from Node1 to Node2 (52 kbit/s, period 2300 ms), from Node2 to Node3 (56 kbit/s, 1100 ms), from Node3 to Node1 (54 kbit/s, 1700 ms). In a new 45 s test, 91/91 successful application jobs (21/43/27), 3 retries, 0 final failures. The USB controller recorded 189 successful logical checks, 3 recovered initial D8 failures and zero final failures. USB remained at 500 kbaud and D8 at 48 kbit/s.

### Self-description and AI tool adapter (25/12/2026)

New firmware: 8588 B Flash on 328P / 8650 on 328PB, 1162 B static RAM. Node1 app v11, Node2 v12, Node3 v11. The adaptive controller started with COM8 only, without UID or a node list, and identified the physical USB gateway and both remote nodes. All three returned capability summary, 4 resources, correct MCU, 2048 B SRAM, 1162 B static RAM and 737 B instantaneous stack gap. The I²C LCD reported ready with kind 2/address 0x27, parallel LCD ready kind 1, Node1 without configured LCD. Using live self-description, the agent selected the I²C LCD without UID and wrote AI AGENT / AUTO DISCOVERY, then restored the clock. Ambiguous LCD selection and a target with an unconfigured LCD were rejected before any command. Semantic TinyML on Node3, rate 56 kbit/s, 385‰ successful. 13/13 host tests. Previous continuous peer test: 934/936 total completed, 33 retries.

[Experimental stability results](STABILITY_EN.md).

## Verified application 2.1.0

| MCU | Flash bytes | Static SRAM | SHA-256 HEX |
|---|---:|---:|---|
| ATmega328P | 18648 | 1376 | `8706A87B01B3C02F4F5DAAA5A21C5485A745915E8BE91A564CD2CDBEAF452AF2` |
| ATmega328PB | 18706 | 1376 | `3BAFC165E0D32F5F21139F96D3CBCFDD674D84D6A876491FC0DAEE02A9FFE5C8` |
| ATmega328PB trace | 19560 | 1597 | `0D8F176447816B96F5FD41B40947ABA1B30E896B8A3EE401D899C36B4D2F1631` |

Stage 0/1 unchanged. Three authenticated OTA updates with automatic maintenance and 621/621 verified pages. Final continuous test of 150 min with 17,033 jobs between nodes, 23,308 requests, 0 final losses. The optional P trace image is only compiled if included, not physically tested.
