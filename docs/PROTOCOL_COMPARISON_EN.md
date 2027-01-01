# NLP-BUS 2.1.0: Limits of comparative evaluation

English | [Ελληνικά](PROTOCOL_COMPARISON_GR.md)

Creator: Georgios Kourtidis | From Prompt to Silicon

The NLP-BUS experiments used the same electrical setup. The values for the other systems below come from their own sources or from earlier compile-only builds, not from operation on the current setup.

| System | Actual scope of comparison | Comparison limitation |
|---|---|---|
| NLP-BUS v28 | Three 16 MHz ATmega328P/PB devices, D8, 3.3 V pull-up, open drain, RTC, peer, SRAM, TinyML, OTA | Actual controlled results by firmware, rate and workload. They do not constitute analog certification or universal superiority. |
| PJON/PJDL SoftwareBitBang | Multi-node half-duplex communication and software PHY. Published speeds of around 1.97-3.34 kB/s for different modes, not the same application goodput | The README for pinned revision 2db76ac recommends a pull-down and specifies D10 for ATmega328PB. The same reference source sets output mode and actively drives HIGH. The existing D8 setup with a 3.3 V pull-up and 5 V AVR devices has not been validated for that reference PHY. PJON was not installed, and physical speed was not measured on the same hardware. |
| Firmata | Typed host-to-microcontroller control, digital/analog I/O and capability queries | The comparable use case is host GPIO/serial, not multi-master autonomous peer/OTA on the same PHY. Firmata was not run on this particular installation. |
| Jacdac | Self-discovery and service management on a single-wire PHY | Different architecture, electrical implementation and hardware. Another system's speed was not used as our own measurement or as a claim of novelty in discovery. |

The earlier compile-only measurements are included in NLP-BUS_Research_Results_20261226.json: StandardFirmata 13,156 B Flash/1,097 B static SRAM, PJON BlinkWithResponse receiver/transmitter 6,362/6,316 B Flash and 600 B static SRAM, and NetworkAnalysis receiver/transmitter 3,486/7,242 B Flash and 415/922 B SRAM. These are individual examples, not firmware implementations with equivalent features. They are not compared directly with 23,562/23,616 B Flash and 1,540 B SRAM for the v28 memory owners, or 21,092 B/1,631 B for the trace Node3, as if they ran the same workload.

The digital recorder has a nominal tick of 62.5 ns at 16 MHz and observes digital threshold crossings. It does not measure voltage, analog rise time/overshoot, noise or EMC margins. No analog instrument was connected to the installation under study. The wiring was not changed in a way that would turn the comparison into a non-equivalent test.

## Primary sources

1. [PJON SoftwareBitBang, wiring, compatibility, performance](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/README.md)
2. [PJON SoftwareBitBang reference implementation](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h), functions send_frame, pulse and receive_response.
3. [Firmata core protocol](https://github.com/firmata/protocol/blob/master/protocol.md).
4. [Jacdac: Service-Based Prototyping of Embedded Systems, PLDI 2024](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/).

## Research originality evidence (26 December 2026)

The search defines the scope of the architectural contribution hypothesis, not a legal patentability search. Targeted results were mapped using web indexes (with filters for IEEE Xplore, ACM DL, OpenAlex, GitHub and Google Patents), cross-checked against official publications/repositories, and the technical content of patents returned by the searches was examined. This was not an exhaustive systematic review of all databases or international patent families. No documented aggregate hit or exclusion counts are available. An absence of results does not prove nonexistence.

### Search queries (exact terms)

1. `"ATmega328" "distributed" "shared memory" microcontroller bus protocol distributed computing`
2. `"microcontroller" "shared memory" "TinyML" distributed bus system firmware update`
3. `site:patents.google.com patent shared memory distributed microcontroller one wire self diagnostics firmware update bus`
4. `site:patents.google.com microcontroller network distributed shared memory compare and swap bus embedded fault recovery`
5. `"single wire" "distributed" microcontroller "shared memory" firmware network Arduino`
6. `"ATmega328P" "distributed computing" network parallel Arduino research shared memory`
7. `"microcontrollers" "distributed" "shared memory" "fault" sensor network TinyML embedded`
8. `site:patents.google.com patent microcontroller distributed machine learning shared memory sensor nodes communication bus diagnostics`
9. `site:dl.acm.org distributed tinyml microcontrollers network shared memory low resource embedded cooperative inference`
10. `site:ieeexplore.ieee.org distributed machine learning 8-bit microcontroller ATmega cooperative inference TinyML`
11. `site:github.com ATmega328P "shared memory" distributed Arduino cluster multi master one wire`
12. `site:mdpi.com "Distributed TinyML" microcontrollers distributed inference 4595 Sensors 2025`
13. `site:patents.google.com "single-wire" "firmware" "node" discovery bus microcontroller network`
14. `site:patents.google.com "distributed shared memory" "microcontroller" sensor network compare swap`
15. `site:github.com "ATmega328P" "distributed computing" Arduino cluster bus`
16. `site:openalex.org "distributed" "microcontroller" "shared memory" TinyML`

### Matching criteria

A: ≤2 KiB SRAM per node on 8-bit AVR and a single shared data line. B: self-discovery and autonomous CPU jobs. C: distributed byte-addressed SRAM blocks with epoch, version and CAS. D: local TinyML estimation of bus behavior. E: common time and physical digital observation/recovery. F: authenticated updates over the same bus. Related systems that do not meet A were also evaluated to avoid selectively excluding strong prior implementations. Lack of documentation does not mean that a system is incapable of implementing the function under study.

| Source | What it documents | Why it does not fully match A-F in the examined document |
|---|---|---|
| [PJON](https://github.com/gioblu/PJON) | Multi-master / software PHY AVR | The entire service set is not documented |
| [Jacdac PLDI 2024](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/), [PADAUK](https://github.com/microsoft/jacdac-padauk) | Discovery, service abstraction, OTA, PADAUK variant with 64 B memory | Complete SRAM/CAS, ML and diagnostics are not documented in the same system. The 64 B RAM applies to the small implementation of core services, not an equivalent feature set |
| [TeenyLIME](https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/) | Shared tuple space | Different memory semantics and other services |
| [S. Bosse, PLX, 2026](https://doi.org/10.3390/a19060445), §3.6 and Table 6 | Distributed VM and TinyML, read/write support, VM+Net+ML 64 kB ROM/20 kB RAM, 3 STM32 ports | Different resource limits/topology. UNIX shared memory for emulation/monitoring, not shared SRAM of AVR nodes |
| [Bolat et al., DDSNN, 2025](https://doi.org/10.3390/s25154595), §4.1 | LeNet partitioning across ESP32-S3 devices with 512 kB SRAM | Different ML and hardware |
| [PuneCon 2024](https://doi.org/10.1109/PuneCon63413.2024.10895526) | MNIST inference on ATmega328P, 1.3 kB RAM (IEEE abstract) | Not an integrated A-F network |
| [TDMiL](https://ieeexplore.ieee.org/document/10745482/) | Distributed ML, heterogeneous MCUs, CoAPerator (IEEE abstract) | An equivalent single-wire atomic SRAM/OTA system is not documented |
| [SOS, MobiSys 2005](https://static.usenix.org/events/mobisys05/tech/full_papers/han/han_html/index.html) | Dynamic modules and updates of networked AVR devices | The full A-F set is not documented |
| [US20010052056A1](https://patents.google.com/patent/US20010052056A1/en) | Serial interconnect, shared memory | Specialized boards and transfer logic |
| [US10031790B1](https://patents.google.com/patent/US10031790B1/en) | Sharing, diagnostics, secure updates | ECU/gateway, bulletin board, not documented A-F on AVR |
| [US20150067119A1](https://patents.google.com/patent/US20150067119A1/en) | Mutual programming of sensors and MCU devices | State machines, BLE as an example |
| [US5579299A](https://patents.google.com/patent/US5579299A/en) | Single-wire bus with arbitration | J1850, separate Link/IDR |
| [US20080256526A1](https://patents.google.com/patent/US20080256526A1/en) | Peer firmware recovery | External memory for alternate images |
| [US5517015A](https://patents.google.com/patent/US5517015A/en) | 1-Wire security and identification | One bus master |

### Conclusion and traceability

The examined sources revealed no earlier instance of complete, experimentally validated coexistence of A-F under the specific constraint. This does not establish worldwide chronological priority. The contribution is supported by 23,652 successful host transactions, 16,962 peer jobs, 280 recoveries, 124/124 read-only SRAM checks, 453/453 RTC states, minimum observed stack watermark of 286 B, and separately E19 (32/32 active transfers, 24/24 CAS), E20 (960 requests, 0 final losses, no demonstrated ML superiority), physical frames up to 162 B and OTA (207/207 application pages per path in Table IX, Stage1 recovery between pages). All measurements are in the published source data and on pages 10, 25-26, 36-38, 41-42 of the unified report. The final 150-minute test is not equivalent to the separate OTA/CAS experiments. Simultaneous execution of every individual test or verification on a larger network is not claimed.
