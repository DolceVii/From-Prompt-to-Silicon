# NLP-BUS app-v29: Timer1 timing correction

English | [Ελληνικά](NLP_BUS_v29_Timer1_GR.md)

30 December 2026. Physical network of three ATmega328P/PB devices at 16 MHz, Flipper V1.5 (passive TIM17/DMA observation).

## Cause

At 48 kbit/s, Timer1 uses 333 ticks/bit, or 166/167 cycles per half bit. In v28, writing OCR1AL on the byte-transition path could be delayed by the UART RX interrupt: 111 + 7 cycles and 64 + 7 cycles respectively, giving a total of 189 > 166. The missed compare event could leave the pin low until the next 16-bit timer wraparound (65536/16 MHz = 4.096 ms). Actual pulses of 4.129–4.298 ms were captured instead of the nominal maximum continuous LOW duration of 187.3 μs for 8N1.

Version v29 schedules the next compare event before bit/byte processing, stores both half-bit intervals and safely aborts the transmission if the timing margin has been missed, allowing the existing recovery mechanism to take over. Opcode 0x6B without a payload still returns 24 bytes. With payload 01, it returns 26 bytes, appending the additional uint16 LE late_compare counter. Stage 0 and Stage 1 were unchanged.

![Actual 4.129 ms LOW pulse before the correction](../experiments/flipper-analyzer/media/nlp-bus-v28-timer1-wrap.png)

## Measurements

| Test | Before (v28) | After (v29) |
|---|---:|---:|
| 45 s local USB workload with RTC active | 1074/1074 local commands, 43 stop and 7 CRC errors per remote node | 1071/1071, 0 stop/CRC errors per node |
| Complete test at 48 kbit/s (146.969 s, all running v29) | No result reported | 900/900 requests and responses, 0 CRC/stop/late compare errors |
| Independent Flipper observation | No result reported | 2290/2290 valid stored frames, 900/900 exactly matched responses |

The observation captured 448,920 edges, 85,556 decoded bytes, 148 RTC pairs and 537 pulse windows, with no recorded DMA, parity, stall or SD errors. The LCDs, RTC q1/2/2, TinyML, memory and Node3 recorder were checked (3/3 exact frame reads). All three profiles were installed via OTA without ISP. The trace 328P profile was compiled but not installed on a physical node.

[Anonymized Flipper data and host comparison](../experiments/flipper-analyzer/data/V29_48_host_comparison.json), [frames for each capture](../experiments/flipper-analyzer/data/V29_48_full_frames.csv), and [USB load test](../experiments/flipper-analyzer/data/V29_gateway_USB_host_stress.json). CRC checks were performed on the actual raw bytes before anonymization.

The earlier 150-minute test remains evidence for v28, not v29. We do not claim a zero probability of future failure or verification of every rate and workload.
