# NLP-BUS Analyzer for Flipper Zero

English | [Ελληνικά](README.md)


**Georgios Kourtidis, 30 December 2026**

## Purpose

This application provides independent, portable monitoring of the NLP-BUS using a Flipper Zero. It does not electrically drive the bus or act as a master node, and the Flipper can receive without a connected PC. The computer was used only for installation, controlled requests to existing nodes and independent verification of the recordings.

## Wiring

| NLP-BUS | Flipper Zero |
|---|---|
| D8, 3.3 V open drain | Pin 2 / PA7 (input, no pull-up) |
| GND | GND |

Do not connect a power line. The Flipper uses its own battery. PA7 is a high-impedance input during observation and returns to analog input on exit. The Expansion service is temporarily disabled during operation, as in the official GPIO application.

## V1.5 operation

- Edge capture uses **TIM17 CH1 / PA7 AF14** and circular DMA (DMA1 CH3, 4,096 samples). The hardware timer captures both edges at 1 μs resolution, independently of GUI and SD interrupt servicing. The 64 MHz DWT clock is the decoder's shared time base. PA7 is never configured as an output.
- Physical-layer decoding is 8N1, LSB first, with CRC-16/CCITT-FALSE (poly 0x1021, initial value 0xFFFF, low byte first).
- Automatic rate identification from confirmed packets. Selectable rates are 12, 24, 36 and 48 kbit/s.
- Continuous recording of CRC-valid packets to the SD card through a separate thread and queue.
- Date, Greek local time (EET/EEST) and temperature come from the NLP-BUS DS3231 RTC, not the Flipper's internal RTC. SYNC (0x62) and FOLLOW (0x63) must have matching UID and sequence, valid CRC and separation under 2 s. Temperature is displayed only when valid and recent. After 3.5 s without confirmation, HOLD appears, and after 10 s the time is no longer displayed as valid.
- Digital HIGH/LOW waveform from real PA7 edges, triggered by a falling edge across a window of 16 nominal bits. At 12 kbit/s the window is 85,312 DWT cycles (about 1.333 ms at 64 MHz). LIVE denotes a recent window, HOLD the last capture. Displaying the waveform does not affect GPIO reception or SD recording.
- DOWN cycles RTC, statistics, pulses, then RTC. OK starts reception or resets counters. Left/right select a manual rate. UP starts auto detection. BACK finishes the recording and exits.

## Flipper Zero screens

Actual V1.4 screenshots during live NLP-BUS operation at 12 kbit/s on 30 December 2026. Images come from the device's 128 × 64 framebuffer and were enlarged without interpolation. They illustrate a later continuous reception session, rather than additional measurement runs in the tables.

| Digital D8 pulses | RTC time and temperature | Reception statistics |
|---|---|---|
| ![Actual digital D8 waveform](media/flipper-v14-pulses.png) | ![DS3231 RTC time and temperature](media/flipper-v14-rtc.png) | ![Live NLP-BUS receive statistics](media/flipper-v14-statistics.png) |

The pulse window displays 1.333 ms. The RTC page shows the network's time and temperature. The statistics page records 3,203 CRC-valid packets, zero recorded CRC errors and zero drops at the instant of capture.

## Physical measurements at 12 kbit/s

| Separate run | Span from first to last recorded packet | Verified CRC | RTC pairs |
|---|---:|---:|---:|
| V1.2 auto detection | 22.418 s | 49/49 | 0 |
| V1.2 continuous run | 60.078 s | 123/123 | 0 |
| V1.2 LCD / RTC / GPIO | 109.727 s | 347/347 | 26 |
| V1.2 long recording | 3,308.533 s (55 min 8.5 s) | 13,298/13,298 | 3,297 |
| V1.3 RTC screen | 26.416 s | 109/109 | 27 |
| V1.3 long recording | 466.676 s | 1,884/1,884 | 465 |
| V1.4 digital pulse screen | 61.335 s | 249/249 | 62 |
| **Total of seven V1.2-V1.4 recordings** | | **16,059/16,059** | **3,877** |
| V1.5 TIM17/DMA compatibility check | Approximately 25 s | 109/109 | 27 |

All three nodes were recognized from valid INFO replies in every recording. In the LCD/RTC/GPIO run, both LCDs displayed the test text and returned to their time/temperature display, and all three LED outputs responded. The physical RTC was reinitialized because OSF was set and the date was invalid. Quality values q1/2/2 were confirmed (RTC source and two synchronized nodes). On the bus, 12 LCD commands and 12 replies, and eight GPIO commands and eight replies, were recorded. Local USB requests to the gateway do not necessarily traverse D8.

During the long V1.2 run, application counters recorded 1,746,194 edges, 348,275 bytes and 13,298 valid packets, with no CRC or stop-bit errors, receive overflows or write errors. The long V1.3 run recorded 246,926 edges, 49,281 bytes, 1,884 packets and 465 accepted RTC pairs, with no corresponding errors. Temperature in valid RTC pairs was 24.00-24.25 °C.

The V1.4 run (about 60 s) recorded 32,988 edges, 6,529 bytes, 249/249 independently verified CRCs, 62 RTC pairs and 138 digital waveform windows. CRC/stop-bit, receive/waveform overflow, queue-loss and SD write counters were zero. The waveform is digital, not an analog measurement of voltage or rise time. Not every transmitted edge was measured independently.

## Testing and correction at 48 kbit/s

V1.4 timestamped edges inside the GPIO interrupt. In the second 48 kbit/s test, the computer confirmed 152/152 responses, but the observer recorded 148. The first test also had unstable remote-node rate retention, with communication lost after about 30 s. The temporary rate lease was renewed more frequently, without changing node firmware.

V1.5 moves edge capture to TIM17 (hardware input capture) and transfer to circular DMA. The bus remains an exclusively 3.3 V input. Overflow and logic-level consistency are monitored. See the [official peripheral documentation](https://github.com/flipperdevices/flipperzero-firmware/blob/1.5.1/documentation/FuriHalBus.md).

| 48 kbit/s run | Verified CRC in saved frames | CRC errors | Stop-bit errors | Host replies | Flipper replies |
|---|---:|---:|---:|---:|---:|
| V1.4 interrupted following rate loss on two nodes | 438/438 | 1 | 396 | 182/208 | 168 |
| V1.4 second run, about 60 s | 500/500 | 2 | 10 | 152/152 | 148 |
| V1.4 diagnostic edge recording, about 60 s | 492/492 | 1 | 2 | 148/150 | See CSV |
| V1.5 TIM17/DMA, about 90 s | 735/735 | 0 | 5 | 221/224 | 221 |
| V1.5 TIM17/DMA, about 120 s | 982/982 | 0 | 7 | 297/300 | 297 |

The final run verified **300/300 commands** and **297/297 replies** with identical sequence, payload and source/destination identifier compared with the PC. The same three commands did not have a confirmed response on either device. No additional or missing confirmed replies were detected. The recording includes 178,214 edges, 34,764 decoded bytes, 117 accepted RTC pairs and 268 waveform windows. DMA overflow, level inconsistency, processing delay, queue-loss and SD write counters were zero. All three nodes were confirmed at 333 ticks (about 48 kbit/s) and returned to 1,333 ticks after the test.

The seven stop-bit errors are explicitly retained. This data does not establish the precise electrical cause of the remaining failures or rule out every transmission that was not observed. The comparison shows that the observer missed none of the confirmed responses in this particular workload. The anonymized comparison is available in [JSON](data/V15_48_exact_host_comparison.json).

## Repeat with v29 node firmware

The preceding failures were investigated using independent pulse recordings and Timer1 inspection. Following the correction, the same setup produced 900/900 confirmed replies and 2,290/2,290 valid frames, with zero CRC, stop-bit or late-compare events, while Flipper V1.5 remained unchanged. [v29 analysis and evidence](../../docs/NLP_BUS_v29_Timer1_EN.md).

### Photographs of the v29 setup (30 December 2026)

The author's photographs show the actual Flipper receiving at 48 kbit/s, three application pages and the physical prototype. The instantaneous counters in the photographs are not the results of the preceding experiments.

| Reception statistics | Live pulses | Synchronized RTC |
|---|---|---|
| <img src="media/flipper-v15-v29-stats-live.jpg" width="230" alt="48 kbit/s statistics"> | <img src="media/flipper-v15-v29-pulses-live.jpg" width="230" alt="Actual 48 kbit/s pulses"> | <img src="media/flipper-v15-v29-rtc-live.jpg" width="230" alt="RTC time and temperature"> |

![Actual incorrect pulse captured before correction](media/nlp-bus-v28-timer1-wrap.png)

## Data and limitations

The [data](data/) directory contains derived per-packet measurements and aggregate JSON validation results. [analyze_capture.py](analyze_capture.py) recomputes CRC independently from the original bytes and generates the anonymized data. UIDs, payloads, complete raw frames and the recorder's absolute calendar timestamp are not public. The original source data is retained in the private archive. Independent verification was run on all recorded real frames before export.

The measurements cover actual reception at 12 and 48 kbit/s. The 24/36 kbit/s settings remain available but have not yet been experimentally validated on the Flipper. Zero software-loss counters and valid CRCs do not independently measure every packet transmitted on the bus. Timing intervals come from the device counter and do not provide certified UTC observation timestamps. The observer is not a substitute for an oscilloscope.

## Build and installation

The experiment used official [uFBT](https://github.com/flipperdevices/flipperzero-ufbt) 0.2.6, Flipper firmware/SDK 1.5.1 (API 88.2, target f7).

1. Run `ufbt` in the folder containing `application.fam`.
2. Copy `nlp_bus_analyzer.fap` to `/ext/apps/GPIO/` on the SD card with the official file manager.
3. Open Apps, then GPIO, then NLP-BUS Analyzer.

Earlier versions are retained in [versions/v1.2](versions/v1.2/), [versions/v1.3](versions/v1.3/) and [versions/v1.4](versions/v1.4/). The source and executable in this research directory are V1.5 and correspond to the recorded measurements. The newer standalone V1.6 application is available in the [separate Analyzer repository](https://github.com/DolceVii/NLP-BUS-Flipper-Analyzer).

[Official Flipper Zero GPIO documentation](https://docs.flipper.net/zero/gpio-and-modules)

## License and references

The original Analyzer source is released under the [MIT license](../../LICENSE). Device SDK and third-party terms are listed in the [license and attribution notice](../../NOTICE_EN.md). The [Flipper FAP documentation](https://developer.flipper.net/flipperzero/doxygen/apps_on_sd_card.html) and [STM32WB reference manual RM0434](https://www.st.com/resource/en/reference_manual/rm0434-stm32wb-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf) describe the application interface and hardware peripherals. For citation, see [CITATION.cff](../../CITATION.cff) and the [bibliography](../../docs/BIBLIOGRAPHY_EN.md).

The author’s original public evidence is available under [CC BY 4.0](../../licenses/CC-BY-4.0.txt). Third-party rights remain unchanged. Attribution: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS.
