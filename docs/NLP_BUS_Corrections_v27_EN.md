# NLP-BUS 2.1.0: Verification of v27

English | [Ελληνικά](NLP_BUS_Corrections_v27_GR.md)

Georgios Kourtidis | 26/12/2026

## Stack safety and shared capture memory (v27)

Application v27 was installed on the same three ATmega devices, with 621/621 OTA pages. Stage 0 and Stage 1 were unchanged, and four SRAM blocks were restored byte for byte with new epochs. The initial mailbox check was interrupted by the start of the next test. It was repeated independently after the stress test and completed. Edge capture and decoding exclusively share a 208 B buffer: up to 104 time intervals or a complete decoded frame of up to 162 B, not simultaneously.

**Code and correction.** In main.c, 14 response paths construct the payload inside the final frame (b+14), rather than holding two separate arrays on the stack. app_frame skips memcpy only if the addresses are identical. service_tick is not inlined into main, so that the RTC/LCD stack frame is not allocated during handle. In phy_app.c, phy_trace_busy checks the actual owner (mode==TRACE), not merely the state reported by the ISR. When the ISR reaches 104 edges, FULL appears before main releases the buffer. phy_trace_packet_reset rejects ownership changes while the mode remains TRACE. The native C test reproduces this exact interval and verifies that the pulses and count are unchanged.

**Static analysis.** Both ATmega328PB trace HEX files were reproduced byte for byte with avr-gcc 7.3.0, LTO, -fstack-usage. The static .su records and disassembly yield a conservative sum of active calls and one non-nested ISR. The sole computed jump was verified against the actual HEX words: 7 targets within the caller. Tail calls are conservatively added. The bound applies to this specific ELF/HEX and normal control flow. It does not prove resilience to memory corruption or electrical failure.

| Size (B) | v26 | v27 |
|---|---:|---:|
| Node3 static SRAM | 1631 | 1631 |
| main, compiler frame | 57 | 2 |
| handle, compiler frame | 137 | 108 |
| Conservative stack + ISR | 235 | 156 |
| Remaining space based on analysis | 182 | 261 |
| Minimum measured watermark | 202 | 286 |

Fig. 14. Comparison of the measured watermark and the conservative remaining space based on the compiler. The watermark reading is approximate, not equivalent to a formal proof.

**Matched short tests.** Both revisions used the same setup, working RTC, peer operations, LED and LCD, 48 kbit/s / 500 kbaud. Four blocks of 18 requests (payload 16, 48, 146 B), alternating full packet capture and raw trace, plus three 162 B offers with pattern 0x55 up to the edge limit. v26: 72/72 echo, 0 recoveries, 4/4 full packets, 4/4 exact raw captures and 3/3 captures of 104 edges. v27: 72/72 echo, 0 recoveries, 4/4 full packets, 4/4 raw captures, 3/3 captures of 104 edges. The available bytes before the cap were also checked: v26 3/3 and v27 2/3 identifiable prefixes of the known broadcast. One v27 capture reached the cap without exact identification and is recorded as unconfirmed. Incomplete captures are not presented as full packets/valid CRC. The comparison concerns stack and operation, not overall superiority of the protocol.

Fig. 15. New physical digital D8 edges in v27. Valid short captures were confirmed by independent decoding and CRC. The long capture is explicitly limited to 104 edges and has no full-packet CRC.

Short v27 verification: 99.5 s, 6/6 valid samples, 255 host requests, 191 peer jobs, 4 recoveries, 0 final losses and 0 detected resets. Minimum watermark 286 B. 65 Python tests, 8 native C suites, 6 reproducible HEX files.

**Reset/WDT limitation (E05).** Examination of root_start.S and main.c confirmed that MCUSR is cleared before application operation. Uptime continuity is checked. In the three known scheduled OTA updates, uptime discontinuity was observed on 3/3 nodes using the same uptime_continuous function. The cause was known from the OTA procedure, not from a reset register. No specific cause is assigned to an unscheduled reset. A watchdog supervising the main loop was not enabled without a verified maximum duration and a safe recovery policy. Stage 0/1 was not changed.

[Recorded data](NLP_BUS_E09_Validation_20261226.json)
