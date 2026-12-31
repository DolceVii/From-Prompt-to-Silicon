# NLP-BUS: Bootloader and protocol research

English | [Ελληνικά](BOOTLOADER_RESEARCH_GR.md)
24/12/2026 | Georgios Kourtidis

## 1. Requirements and supported conclusion
New firmware and bootloader, without code from the earlier implementation. We retain the existing ATmega328P/PB devices at 16 MHz, a shared open-drain D8 line at 3.3 V and GND, and CH340 USB-UART. No permanent hardware changes. The goal is that, after initial installation and appropriate protection configuration, only USB or NLP-BUS is required for every routine application and updatable bootloader update.

The SPM capability of both AVR devices allows Flash writes, including the boot region, provided the boot lock bits allow it. The SPM instruction executes from the Boot Loader Section (BLS). USB here connects to the AVR UART through the CH340, not to an embedded USB ROM bootloader.
If BLB11 is 0, writing the BLS through SPM is prohibited. Restoring a lock bit to 1 requires a chip erase using an external programmer, not a simple UART/NLP message. The previous revision's report records BLB11 and lock EF. If that condition remains, therefore, one initial ISP installation of the new recovery root is necessary. No physical nodes were read or written during the research stage. Even if the earlier bootloader permits application updates with a valid key, this does not unlock the BLS. An empty AVR without a factory ROM bootloader or active SPM updater cannot install a new bootloader by itself over UART.

## 2. Architecture choice
We propose two stages rather than self-destructive replacement of the entire bootloader:
- Stage 0: a small permanent recovery kernel within the actual BLS. It always starts after RESET, recognizes UART and D8 using a fixed recovery PHY, checks authenticity and write boundaries, writes the permitted Flash pages and does not start an invalid image. After successful laboratory testing, it will be protected using appropriate boot lock bits.
- Stage 1: an optionally updatable bootloader/high-speed transfer layer in a reserved part of application Flash. It does not execute SPM directly but calls a controlled Stage 0 API. It can be rewritten even if corrupted, through Stage 0.
- Application: discovery, GPIO, other drivers, TinyML. Independently updatable from Stage 1.

Indicative byte address map, not yet a validated linker layout:
| Region | Addresses | Size |
|---|---|---:|
| Application | 0x0000–0x67FF | 26 KiB |
| Stage 1 | 0x6800–0x6FFF | 2 KiB |
| Stage 0 | 0x7000–0x7FFF | 4 KiB |
Stage 1 size may change after an actual build. Each page is 128 bytes. Linker, boot vector, reset startup and ISR/IVSEL must be checked before installation. With a protected BLS, Stage 0 cannot be updated without ISP. This is the deliberately fixed recovery root. Full self-replacement of Stage 0 is technically possible if left unlocked, but a power failure while writing the reset vector may require ISP. We do not select it as the routine procedure.

## 3. Protocols studied
| Protocol | Useful feature | Limitation |
|---|---|---|
| AVR109 | UART, block transfers and SPM | Does not itself provide multi-master operation, addressing and modern authentication |
| AVR061/STK500, Optiboot | Compact serial bootloader, available tools | Does not solve multi-node networking or secure autonomous root updates |
| Microchip AVR947/AVR274 | Single-wire bootloader and software UART on GPIO, CRC | Documents a point-to-point/master-slave approach, not a ready-made multi-master NLP |
| LIN | One line, low-cost PHY | Single commander, useful as a session master concept, not a permanent architecture |
| CAN | Dominant/recessive, bitwise arbitration, CRC/retry | Classical CAN requires a different physical layer/controller. We borrow the arbitration principle, not the wiring |
| MCUboot serial recovery | Version, image validation, recovery and restart after interruption | Designed mainly for 32-bit MCUs. We do not port it directly to 2 KB SRAM |

Choice: our own compact binary NLP framing, independent of UART or D8. The initial experimental 12 kbit/s PHY is not the final rate. Test higher rates with an oscilloscope, different loads and actual simultaneous transmissions. Timer-driven NRZ/open drain, initially CSMA with collision detection/retry. CAN-style bitwise arbitration only if synchronization of all nodes is verified.

## 4. OTA without changing USB or wiring
The same packet envelope travels through either the local node's UART or the D8 bus. The host chooses the UID/target, not which node is connected by USB. Any functioning node can forward packets to the remote target. Design goal: recovery mode should also be able to forward controlled packets, or at least receive directly through UART and D8 so that the host can first restore the connected node.
An update acquires a temporary session/lease on the multi-master bus for a specific target, not a permanent master. A limited number of sequential chunks per Flash page (128 B) is transferred, with ACK after actual readback, retries, timeout and idempotent retransmission. An authenticated manifest (MCU type, UID/target, region, length, version, boundaries) is verified before writing, and page authenticity is checked before accepting the page. CRC for transmission errors is not authentication. Study AES-CMAC 128-bit (NIST SP 800-38B), test known vectors and actual Flash/SRAM usage before choosing the algorithm. No keys in a public repo or shared files.
Update state and a reserved monotonic version are stored in resilient, verified EEPROM records. After full image verification, the validity marker is written last. A failed update stays in recovery and is repeated. With 32 KiB Flash, full A/B rollback of a 26 KiB application cannot be promised without additional memory. The previous image may be retained on the host and resent if the version policy permits.
At 12 kbit/s with 8N1, the theoretical ceiling is 1,200 bytes/s before framing, pauses, security, ACK and Flash writes. A 26 KiB image requires at least approximately 22 s on the bus, but this is not the actual OTA time. Measurement target: 1–2 minutes, if confirmed by the chips.

## 5. Work sequence and acceptance criteria
1. Freeze the shared PHY specification, packet format and recovery API between boot stages and application.
2. New Stage 0, Stage 1 and host updater, linker scripts/boundary checks and image format.
3. Build P/PB: acceptable sizes, no overlaps, unit tests for CRC/MAC, malformed packets, wrong UID/MCU, out-of-range writes, frame loss, duplicate pages and restarts. Fault tests for Flash/update state in simulation where supported.
4. Only after these pass: prepare one node through ISP initially if the existing lock requires it, with backup and identity verification. No permanent wiring changes. Test recovery through USB-UART, then add a remote node and test through D8.
5. Test power interruption before/during/after writing a Stage 1 and application page, and confirm that Stage 0 can still recover the node. Then test three nodes, each as a USB gateway, and OTA in all six pairs.
6. LED/LCD, GPIO/PWM/ADC drivers and TinyML follow stable PHY/boot/OTA. No premature installation of a test application that could disrupt the existing update capability.

## Sources (primary)
- [Microchip ATmega328P Datasheet, Boot Loader Support](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf#page=229)
- [Microchip ATmega328PB, Overview](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-F264F219-E7B7-4649-935F-CEC066CD9A6B.html)
- [Microchip ATmega328PB, Boot Lock Bits](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-EADFCE66-B1C7-489C-9D0F-53FEB6120B50.html)
- [Microchip AVR109 Self Programming](https://ww1.microchip.com/downloads/en/Appnotes/doc1644.pdf)
- [Microchip AVR947 Single-Wire Bootloader](https://www.microchip.com/en-us/application-notes/an42034)
- [Microchip AVR274 Single-Wire Software UART](https://www.microchip.com/en-us/application-notes/an274)
- [Microchip AVR061 STK500](https://www.microchip.com/en-us/application-notes/an2525)
- [Optiboot: How it works](https://github.com/Optiboot/optiboot/wiki/HowOptibootWorks)
- [Microchip CAN fundamentals](https://developerhelp.microchip.com/xwiki/bin/view/applications/can/overview/fundamentals/)
- [Microchip LIN responder overview](https://onlinedocs.microchip.com/oxy/GUID-B7666D4F-36FA-49F5-A6B9-6E459341A91F-en-US-2/index.html?contextId=LIN-RESPONDER-GETTING-STARTED)
- [MCUboot design](https://docs.mcuboot.com/design) and [serial recovery](https://docs.mcuboot.com/serial_recovery.html)
- [NIST SP 800-38B, CMAC](https://csrc.nist.gov/pubs/sp/800/38/b/upd1/final)
- [Earlier PACK8 revision, solely as evidence of the existing protection](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/1edaada42b32c640e1eb1545026bf6ee4170b434/bootloader/PACK8_ROOT_GR.md)

## 6. Additional requirements confirmed
- The host via USB-UART must update both the connected node itself and any remote node via D8/NLP-BUS, without moving USB. All nodes are equivalent gateways.
- Local updates must remain possible even when the other two nodes do not respond. The host recognizes the same UID after reset and continues the session or recovery.
- Integrated LED D13 (PB5) blinks during bootloader, firmware update and recovery mode, and stops indicating when a valid application is loaded. The indicator is non-blocking (timer/tick) so it does not introduce PHY delays.
- Acceptance criterion: with USB connected successively to nodes 1, 2, 3, test all three local and six remote update paths without moving USB during each test. Observe D13 during entry, transfer, recovery and application startup.

## 7. Bootloader size priority
Actual total Flash cost (Stage 0 + Stage 1 + any reserved gap) is minimized without compromising recovery, communication or authentication. Initial target: Stage 0 ≤ 2 KiB and the smallest functional Stage 1. The initial indicative memory map in §2 is not binding. The available hardware boot regions are 512 B, 1 KiB, 2 KiB or 4 KiB. After a successful build and checks, choose the smallest that fits Stage 0 to avoid unnecessarily reserving Flash. BOOTSZ configuration remains fixed after initial installation. For each MCU record `.text`, `.data`, `.bss`, total reserved Flash, maximum stack measurement and available application Flash.

## 8. UID identity
Stage 0 is responsible for reading and exposing the stable identity to Stage 1 and the application. On ATmega328PB, the factory serial number is 10 bytes in the Signature Row, 0x000E–0x0017 (SIGRD/SPMEN and LPM according to AT15007). On ATmega328P no equivalent guaranteed factory UID is documented. The 3-byte device signature characterizes the model, not the individual chip. We assign a unique UID from the host during initial preparation, storing it in a reserved and verified EEPROM record. The EEPROM identity does not change with firmware or Stage 1 updates and is retained/restored in the event of a future full chip erase. Factory and assigned identity have a distinct namespace and consistent format. A shorter Node ID is used for everyday communication, with duplicate detection and renegotiation if needed. The UID is neither a secret key nor proof of authenticity.
Source: https://onlinedocs.microchip.com/oxy/GUID-CBDC1838-0100-4F26-A45A-134958193C3B-en-US-4/GUID-6D4BB10B-985D-4E72-B3CE-B759DD89B4FA.html

## 9. Maximum speed
On USB/UART at 16 MHz, the actual UART has a theoretical ceiling of 2 Mbit/s at U2X=1, UBRR=0. WCH also specifies up to 2 Mbit/s for the CH340. Test at 250 kbit/s, 500 kbit/s, 1 Mbit/s and 2 Mbit/s, with flow control per chunk/page to avoid overflowing the AVR RX. Following negotiation failure, return to a known safe recovery baud without ISP. 2 Mbit/s is a datasheet limit, not measured useful throughput.
On D8 (software open-drain PHY), at 16 MHz we have 320 CPU cycles per bit at 50 kbit/s, 160 at 100 kbit/s, 128 at 125 kbit/s and 64 at 250 kbit/s. The current experimental PHY has two interrupts per TX bit and needs further optimization for high speeds. We changed Timer1 from prescaler /8 to /1 and removed per-bit shift loops and unnecessary function calls. Test 12, 24, 32, 38.4, 50, 64 kbit/s, then 100, 125, 250 kbit/s with an optimized or polling/burst PHY if necessary. We do not guarantee a rate until actual tests on three nodes, with collisions and LCD/LED. Higher recovery rates only after measurements and fallback capability. Without hardware changes, the D8 rising edge depends on pull-up and total cable capacitance. Measure rise time and actual HIGH margin. Speed criteria: payload goodput, retries, CRC errors, 6 directions and OTA readback, not merely raw bitrate.
Sources: https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-11CBA7D1-1FAC-48E4-8FEF-F258AE533908.html and https://www.wch.cn/products/CH340.html
