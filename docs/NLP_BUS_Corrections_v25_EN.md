# NLP-BUS 2.1.0: Verified application corrections v25 (26/12/2026)

English | [Ελληνικά](NLP_BUS_Corrections_v25_GR.md)

Author: Georgios Kourtidis | From Prompt to Silicon

This revision concerns the same three physical ATmega328P/PB devices and existing wiring. The Node1/2/3 applications were updated to internal revision v25. Stage 0 and Stage 1 remain unchanged. The earlier 150-minute measurements concern the preceding v23/v24 applications, not v25.

## Corrections and verification

| Mechanism | Change and result |
|---|---|
| Stability | Continuous cumulative counters, actual stack watermark, uptime verification and a strict failure criterion for unrecorded/final losses. The new unit tests reject artificial totals of 1 and 12 final losses, session changes and counter loss. |
| RTC | Up to four initial attempts with 1, 5, 20 s backoff. Native C test of temporary/permanent low SCL and valid rollover. On hardware, q1/q2/q2 after OTA. |
| SRAM | 32-bit operation_id alongside ticket for peer copy. CAS readback after an uncertain ACK is not classified as a successful write by the client. 4/4 physical copies, 4/4 stale CAS rejections, 8/8 integrity checks before/after. |
| TinyML timing | Atomic read of TCNT1. 9/9 identical matched local/peer predictions. Median 163 cycles for both, 16 ms peer RTT. |
| OTA host | Distinction between FINISH/RUN ACK and read-only INFO. Uncertainty is reported when the image cannot be proven. Mock tests of lost ACK, not artificial loss during physical Flash programming. |
| AI adapter | Typed `mem.shared` info/open/read/cas with resource checking and consistent JSON schema. |
| Data reproduction | 15/15 SHA-256 hashes of privately archived sources verified. 10,900 public anonymized E1/E2R/E3/E4 requests. Recalculation of counts, RTT, goodput, paired differences and exact randomization. |
| Offline runner | 59/59 Python tests, six native C suites, reproduction of 6/6 HEX files. `VERIFY_OFFLINE.ps1` without COM/private keys. |

## Physical short tests

- 621/621 v25 OTA pages. Node1 16.739 s, Node2 50.411 s, Node3 49.321 s. Authentication and readback by the same Stage 0, without ISP.
- Original bytes unchanged across all 4 SRAM blocks, with new epochs after the update.
- 8/8 full decoded frames (16, 64, 144, 162 B, two per length), exact CRC/bytes. 8/8 intermediate echo checks without first-attempt failure.
- 3/3 physical raw-edge captures (94, 84, 92 edges). The common header and same three strings were used for regression, not a new independent electrical setup.
- After the update: watermark 278/284/216 B, then 278/284/214 B after capture. These values are observed lower limits, not static proof of stack safety.

![Measured application v25 edges](NLP_BUS_v25_Waveforms_20261226.png)

Initial short test: 80/90 s observed interval, 5/5 samples, zero final losses, but FAIL on the duration criterion. Collection of the last sample was corrected so that it starts after the deadline. Repeat check: 99 s, 6/6 valid samples, 258/258 host (86 USB, 172 BUS), five recovered initial failures, 188/188 peer, zero final losses or detected resets, minimum watermark 214 B, RTC valid in all samples. PASS against the explicit short profile (200 B stack, zero final losses, RTC). This is not a multi-hour soak test.

## Reproduction

- [Anonymized per-request data](NLP_BUS_Research_Trials_20261226.csv), [manifest](NLP_BUS_Research_Trial_Manifest_20261226.json), [actual v25 results](NLP_BUS_Correction_Validation_20261226.json).
- `python tools/verify_research_data.py` recalculates the public data. Optional `--source-archive` verifies private originals when the author has the archive available. The public release does not expose UID or keys.
- `python tools/render_v25_waveforms.py` reproduces the diagram from actual Timer1 ticks. `python tools/verify_release.py` verifies the ZIP and firmware manifest.

## Verification limits

The short tests demonstrate v25 operation in this particular setup. The CPU comparison isolates identical inference and communication cost, not speedup of an identical production workload. P0/P1 findings that require further physical fault injection, a Stage 0 update, worst-case stack verification, a new topology, a multi-hour soak or an equivalent benchmark of another protocol are not considered proven resolved.
