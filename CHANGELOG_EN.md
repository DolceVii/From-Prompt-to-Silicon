# NLP-BUS version history

English | [Ελληνικά](CHANGELOG.md)


## app-v30: Combined trace and shared memory (1 January 2027)

- Node1 and Node2 retain the exact normal application binaries. Node3 uses the combined ATmega328PB profile with its trace buffer and two shared SRAM blocks.
- Raw-edge capture and new copy starts are mutually exclusive; the existing decoded trace and transaction semantics remain. Stage 0 and Stage 1 are unchanged. [Profile guide](docs/COMBINED_V30_EN.md).
- Prior v29 firmware images and measurements remain pinned separately. No long-duration performance claim is made for v30.

## 2.1.0-h2: Resource discovery (1 January 2027)

- RESOURCE replies are matched against the requested index before the existing length and status checks. Firmware and the measurement deployment remain unchanged.

## 2.1.0-h1: Host command lifecycle (1 January 2027)

- Session-bound mailbox requests expire before dispatch. Legacy local requests are accepted within a bounded age during the current session. A timeout distinguishes cancellation from an unknown outcome.
- Host scripts only; no firmware, bootloader, model or historical measurement changes.

## 2.1.0 / app-v29: Timer1 (30 December 2026)

- Corrected Timer1 compare scheduling, with safe recovery from late compares and an optional diagnostic counter in command 0x6B.
- 900/900 real responses at 48 kbit/s and 2,290/2,290 valid recorded frames. Bootloader unchanged. [Documentation](docs/NLP_BUS_v29_Timer1_EN.md).

## 2.1.0: Verified architecture and CAS recovery (26 December 2026)

- Documented design rules and SRAM limits. E21/E21b isolate acknowledgement recovery and transaction identity. HEX and firmware unchanged.

## 2.1.0: Unified technical and scientific documentation (26 December 2026)

- A unified report covering the experiments, comparisons, real pulse recordings and bibliography. Firmware and measurements unchanged.

## 2.1.0: Offline verifier correction (26 December 2026)

- Peer counters (sent/completed/failed/retries) and LCD update counters are recalculated modulo 65,536 (uint16). Uptime remains uint32. Added four regression checks, including synthetic overflow across real samples. 85/85 Python tests passed, with no change to measurements, firmware, bootloader or model.

## 2.1.0: Supplementary scientific validation v28 (26 December 2026)

- Corrected references distinguishing historical v23/v24 from final v28. Added verifiable counters and uptime to the public sample series without UIDs.
- E19: 32/32 matched transfers, 24/24 contentious CAS operations, recording of interruption and 32/32 jobs in corrected observation repeat.
- E20: 960 requests, no final losses, 3/20 pairs with different policy decisions, 15/72 versus 4/72 first-attempt failures, and 3/3 new real broadcast frames.
- Firmware, bootloader and model unchanged. Native C check of the fresh epoch boundary. [Evidence](docs/NLP_BUS_Review_Validation_20261226.json).

## 2.1.0: Final v28 validation (26 December 2026)

- A 150-minute physical test recorded 23,652 host requests, 16,962 peer jobs, 124/124 SRAM checks and no terminal losses. Firmware and model unchanged. [Data](docs/NLP_BUS_v28_Final_150min_20261226.json).

## 2.1.0: E14 study on the same v28 (26 December 2026)

- Matched physical comparison between TinyML and a rule, chronologically separated shadow challenger, stress workload and digital recordings. [Analysis](docs/NLP_BUS_E14_Analysis_EN.md). Firmware and production model unchanged.

## 2.1.0: Internal revision v28 (26 December 2026)

- E11: extended transaction ID, exact CAS replay of the last write, original peer request and query nonce checks, host issuer ledger.
- E13: matched CPU/SRAM workload, contention, polling and wait-copy investigation. [Physical tests](docs/NLP_BUS_Corrections_v28_EN.md).

## 2.1.0: Internal revision v27 (26 December 2026)

- E09: payload in the final frame, separate service_tick, exclusive trace buffer.
- Compiler stack and matched physical tests. [v27](docs/NLP_BUS_Corrections_v27_EN.md).

## 2.1.0: Internal revision v26 (26 December 2026)

- E07/E08 corrections: per-node metrics, rejoin, bounded queue, lease expiry and rate recovery.
- Controlled physical tests and analysis. [v26](docs/NLP_BUS_Corrections_v26_EN.md).

## 2.1.0: Application revision v25 (26 December 2026)

- Verified 621/621 OTA pages on the three existing nodes, with recovery of all four SRAM blocks under new epochs.
- Robust initial RTC detection, atomic TCNT1 reads, operation ID for peer copying and an explicit uncertain CAS outcome.
- 4/4 SRAM copies, 4/4 stale CAS rejections, 8/8 complete packets, 3/3 raw captures, 9/9 identical local/peer predictions.
- Cumulative host counters, stability criteria, host FINISH/RUN reconciliation, typed SRAM API and a unified offline runner.
- 10,900 real anonymized requests and independent recomputation from the recordings. Historical results retained.

## 26 December 2026: Verified scientific documentation (same 2.1.0)

- Full Greek two-column technical synthesis, updated technical report, published E1-E5 measurements and actual ticks with explicit boundaries and negative results.
- The same original RTC figure in the technical report and scientific synthesis contains 130 real events. Offline verification of 14 new complete waveforms and recovery counters, with 50/50 Python tests. The embedded application, Stage 0/1 and hardware binaries did not change.

## 2.1.0: Integrated experimental revision (26 December 2026)

- Autonomous I²C recovery for the RTC without changing Stage 0/1.
- Two digital trace types sharing SRAM: raw edges or complete decoded frames up to 162 B. 12/12 physical captures and 3/3 raw regressions.
- Logical 128 B shared SRAM on Node1/2, epoch checking, CAS, bounds, direct peer copying and ticket checks following a missing ACK. 24/24 peer copies, 5/5 CAS contention tests. Node3 remains the observer.
- Controlled E4/E5 tests with full and partial results retained.
- Integrated 150-minute test: 23,544 host requests, 16,974 peer jobs, 504 correct SRAM reads and no terminal losses. Validation applies to this physical installation.
- Source code, tests, generic applications and Greek guides were updated in the same project.

## 2.1.0: 25 December 2026

- Automatic DS3231 detection, common timestamps, Greek local time and temperature on the LCDs.
- Compact queue of up to three frames, pending peer reply cache and diagnostic counters. Stage 0/1 unchanged.
- Automatic OTA maintenance with lease confirmation, expiry and restoration. Three routes from Node1 USB verified, 621/621 pages without ISP, plus the public updater command.
- Continuous 150-minute run at 48 kbit/s / 500 kbaud: 23,308 requests, 17,033 completed peer jobs and no recorded terminal losses or detected resets.
- The online-trained alternative was evaluated with chronologically separated data. The previously validated MCU model remained unchanged.
- Complete source/HEX package, Greek instructions and an updated experimental report.

## 2.0.0: 25 December 2026

Stable version for the validated three-ATmega328P/PB installation at 48 kbit/s NLP / 500 kbaud USB.

- Application and Stage 1 binaries identical to previously verified alpha.9 images.
- Cold start following physical USB disconnection: 3/3 applications recognized with zeroed counters.
- Stage 1 recovery after a real physical interruption between pages: 15/15 pages, 3.82 s, without ISP.
- 227/227 peer jobs after recovery, eight retries, no final loss or reset in 120 s.
- Optional experimental D8 trace recorder, 7/7 controlled physical frames at 12/48 kbit/s and 3/3 additional captures using `nlp_trace.py`.
- Unified technical report and complete source/HEX/instructions package.

Verification boundary: six of nine USB-to-target routes (Node2 USB unavailable). Optional trace capture was physically validated on PB, not P. Continuous 24-hour operation, complete analog power interruption during flash writes and every network topology were not tested.

Georgios Kourtidis, https://github.com/DolceVii/From-Prompt-to-Silicon
