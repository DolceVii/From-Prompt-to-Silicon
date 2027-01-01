# NLP-BUS 2.1.0: stability evidence for app-v29

English | [Ελληνικά](STABILITY_GR.md)

## Current physical validation

With all three applications running v29, the 146.969 s test verified 900/900 responses at 48 kbit/s and 500 kbaud, with 2,290 stored CRC-valid Flipper frames and zero recorded CRC, stop-bit or late-compare errors. The separate extended-duration test ran for 29,311.133 s (approximately 8 hours), with 978 snapshots, 78,384 successful incremental USB/D8 logical communications, one recovered initial D8 failure, zero final losses, and all three nodes present at every snapshot. The latter is not continuous electrical capture or independent verification of every service. See [timing validation](NLP_BUS_v29_Timer1_EN.md) and [extended-duration evidence](NLP_BUS_v29_LongDuration_EN.md).

## Historical stability evidence

The following experiments retain their original application revisions, workloads and measurements. They are not repetitions of these tests on app-v29.

### Final physical verification of v28 (26/12/2026)

150 minutes, 151/151 samples: 23,652 host transactions (7,884 USB and 15,768 D8), 16,962 inter-node tasks, 280 recovered failures, zero final losses and detected restarts. 124/124 read-only checks of four SRAM blocks (128 B), 453/453 RTC and 302/302 LCD, minimum watermark 286 B. Same v28, model and six HEX files at 48 kbit/s / 500 kbaud. [Analysis](NLP_BUS_v28_Final_150min_EN.md) | [Data](NLP_BUS_v28_Final_150min_20261226.json).

### Verified comparison of TinyML and the rule in E14 (26/12/2026)

Same v28 firmware and trained model. 32/32 matched blocks, 768 real requests. First-attempt failures: TinyML 3/384, rule 0/384, final losses 0. Identical decisions in 16/16 comparisons. General superiority of TinyML is not established. The host trains a separate shadow challenger only on the initial pairs, with a frozen held-out evaluation and without deployment. Stress at 48 kbit/s: 8/8 complete pairs, 384 requests, 0 final losses. This is not merged with the main test. Recheck: 255 host, 189 peer, 0 final losses, minimum watermark 286 B. [E14 analysis](NLP_BUS_E14_Analysis_EN.md) | [Data](NLP_BUS_E14_Validation_20261226.json) | [Protocol comparison](PROTOCOL_COMPARISON_EN.md) | [Fault matrix](FAULT_MATRIX_EN.md).

## Experimental configuration and methodology

Three ATmega328P/PB nodes at 16 MHz, shared NLP-BUS D8 line and a USB-UART gateway. The tests combined autonomous GPIO functions, two LCDs and three concurrent peer-to-peer tasks. The controller used adaptive rate selection, packet checks and retries. Sampling was performed through the active controller using stability_probe.py.

## Results of completed tests (25/12/2026)

| Release | Observation | Valid samples | Completed tasks | Retries | Final losses | Detected resets | Outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| alpha.5 | 30 min | 30/31 | 3,364/3,364 | 100 | 0 | 0 | I²C LCD failure |
| alpha.6 | 18 min | 17/61 | 2,025/2,025 | 60 | 0 | 0 | Controller terminated |
| alpha.7 | 60 min | 60/61 | 6,769/6,769 | 139 | 0 | 0 | Successful |
| alpha.7 | 118 min | 117/125 | 13,089/13,089 | 342 | 0 | 0 | Interrupted by Windows WinError 5 |
| alpha.8 | 125 min | 124/127 | 13,414/13,415 | 1,088 | 9 | 0 | Stopped for comparative diagnosis |
| alpha.9 | 150 min | 151/151 | 16,885/16,885 | 529 | 0 | 0 | Successful |

The 18 and 118 min durations refer to the valid observation periods before the controller stopped. Final losses refer to the completed observations of peer-to-peer tasks.

### I²C LCD recovery

Alpha.5 recorded a Node2 LCD failure at minute 18 (error=3, TWI status=0xF8, retries=4, updates=1096). Alpha.6 implemented atomic Timer1 reads, a TWI STOP timeout check, reinitialisation and retries with delays of 100 to 1600 ms. A test using non-existent address 0x26 produced 10 retries, 11/11 peer tasks and successful reconfiguration of the actual LCD at 0x27. The cause of the initial failure was not identified, and physical disconnection of the LCD was not tested.

### 60-minute continuous-operation test

In alpha.7, both LCDs remained operational in all valid samples: 3,600 I²C updates and 3,579 parallel LCD updates. USB remained at 500 kbaud and D8 adapted from 48 to 36 kbit/s. The minimum recorded instantaneous available stack space was 737 B. One GPIO mailbox request failed.

### Host software and communication recovery

In alpha.6, the controller stopped at the lowest baud rate with recovered losses. Alpha.7 corrected link retention at minimum speeds and requalification after final losses (19/19 unit tests). In a later alpha.7 test, the controller terminated because state-file replacement failed in Windows. Alpha.8 implemented atomic JSON writes with bounded retries on PermissionError and safe mailbox request claiming. 22/22 unit tests passed, including a file replacement test after a Windows lock lasting 350 ms. Firmware HEX files remained unchanged between alpha.6 and alpha.8.

### Controlled rate comparison and alpha.9 correction

The alpha.8 test was deliberately stopped after 125 minutes to investigate losses. The lower rate had not reduced retry frequency. Eight consecutive tests followed, with the same cycle duration (at least 1.3 s), 48-byte payload, 250 ms deadline per attempt, up to three attempts per request and USB at 500 kbaud, while all three peer-to-peer tasks were active. The rate sequence was 24, 12, 48, 36, 36, 48, 12, 24 kbit/s (120 requests per rate).

| BUS rate | Initial losses | Final losses | Median response time | Peer tasks | Peer retries |
|---|---:|---:|---:|---:|---:|
| 12 kbit/s | 12/120 | 0 | 121.30 ms | 139/139 | 8 |
| 24 kbit/s | 8/120 | 0 | 66.00 ms | 145/145 | 5 |
| 36 kbit/s | 12/120 | 0 | 114.65 ms | 141/142 | 11 |
| 48 kbit/s | 1/120 | 0 | 38.95 ms | 149/149 | 1 |

The results favour 48 kbit/s under this specific workload. The physical cause of losses was not isolated. In alpha.9, recovered initial BUS losses do not on their own trigger rate reduction. Initial qualification checks every attempt and requires final delivery, while two final failures within the 50-request window trigger the existing recovery/rate-reduction mechanism. USB policy and firmware were unchanged. 24/24 unit tests passed.

### Continuous alpha.9 test (150 minutes)

With 151/151 valid samples, the same controller remained at 48 kbit/s BUS and 500 kbaud USB for 8,999.9 s. The test recorded 15,780 successful BUS responses (496 initial losses, all recovered) and 7,890 USB responses, without final losses or requalification. All three nodes remained active: 3,849/3,849, 7,987/7,987 and 5,049/5,049 peer tasks (70, 57 and 402 retries respectively). Zero detected resets, minimum instantaneous stack gap 737 B. Both LCDs remained ready, with 8,999 I²C updates and 8,950 parallel LCD updates. This test does not cover cold startup, a complete wrap cycle for all counters or the three inaccessible OTA routes through Node2 USB.

### Autonomy and general functional evaluation

Host serial communication was closed for 600.11 s without interrupting power. 1,101/1,101 peer tasks completed, and 43 retries recovered. The three GPIO functions and two LCDs continued autonomously. The host reconnected at 500 kbaud USB / 48 kbit/s NLP. General functional tests also gave 309/309 successes: 267 numeric TinyML comparisons for inputs 12 to 100 kbit/s across the three chips, 21 GPIO, 6 LCD, 12 descriptions/invalid-command checks, three active peer tasks. At the same time, 283/283 peer tasks ran, with seven retries and zero failures. All 24 unit tests passed again.

### Communication interruption during Stage 1 programming

On Node3, an authenticated Stage 1 update to version 3 was interrupted after the first page ACK. The serial port was closed for 5 s while the nodes remained powered. Following reconnection, Node3 was discovered in boot mode, 15/15 pages were reprogrammed with the same manifest, FINISH/RUN were confirmed and all three applications were discovered. ISP was not used and the permanent Stage 0 was not modified.

### Digital capture of NLP-BUS edges

The special experimental Node3 mode captures D8 edge intervals through Timer1/ICP1 in a 104 × 16-bit buffer, with nominal quantisation of 62.5 ns per tick. Peer tasks were temporarily paused during the controlled test. Four actual frames (NLP BUS, HELLO, AI NODE, NLP WORD) were captured at 12 kbit/s and three (NLP BUS, HELLO, AI NODE) at 48 kbit/s. All were decoded from recorded edges with exact matches and valid CRC-16. The experimental PB application occupies 9,636 B Flash and 1,383 B static SRAM, with a 510 B stack-gap snapshot. Capture is temporarily passive, not continuous parallel PHY operation or an analogue oscilloscope. See the [technical report](NLP_BUS_Research_Analysis_EN.pdf).

### Recheck after the pulse and Stage 1 tests

In 120 s, 9/9 valid samples, 225/225 inter-node tasks, six retries, zero final losses and zero detected resets were recorded. The LCDs remained active (119 and 120 updates), the minimum stack-gap snapshot was 510 B and rates were 48 kbit/s / 500 kbaud.

### Actual power interruption and Stage 1 recovery

After the operator reported physically disconnecting shared USB for 10 s and reconnecting it, 3/3 applications were discovered with zeroed peer, GPIO and LCD counters. A new authenticated Stage 1 update (version 4) of Node3 followed. After one page ACK, USB was physically disconnected. Node3 was discovered in boot mode following reconnection. Reprogramming 15/15 pages and FINISH/RUN in 3.82 s, three applications active, without ISP. Stage 0 remained unchanged. VBUS/VCC and timing coincidence with physical page programming were not independently measured.

The final 120 s recheck gave 9/9 valid samples, 227/227 inter-node tasks, eight retries, zero final losses and zero detected resets, with both LCDs active (121 updates each), and a minimum stack-gap snapshot of 510 B. Rates were 48 kbit/s and 500 kbaud USB.

The standalone diagnostic client `tools/nlp_trace.py` was tested with automatic observer discovery: 3/3 additional frames with CRC/exact matches at 48 kbit/s, restoring peer tasks and the controller.

### Scope of validity

The results apply to the particular configuration, power supply, wiring and recorded samples. Instantaneous available stack space is not a measurement of maximum usage. The tests are not certification for production or industrial operation.

Author: Georgios Kourtidis, https://github.com/DolceVii/From-Prompt-to-Silicon.

## 2.1.0: integrated test

After queue and maintenance corrections, 150.0 minutes, 301/301 valid samples, 23,308 completed test requests (264 initial failures, 266 retries), 0 final losses. 17,033 completed inter-node tasks, zero failures or detected restarts. Rates 48 kbit/s and 500 kbaud. Both LCDs, three GPIO functions and inter-node tasks active. Watermark 449 / 449 / 228 bytes. Earlier tests and the unverified 24-hour test remain historical results. The extended acceptance criterion uses a minimum measured watermark of 200 B instead of the earlier general 500 B screen, which is not marked successful if unmet. All criteria for this specific version are stated in the technical report.

## Integrated revision 26/12/2026

The final 150.5-minute test completed 23,544 successful host communications, 16,974 inter-node tasks and 504 valid shared SRAM integrity reads. Initial failures 348, final losses zero, no detected reset. Minimum watermarks 284/290/213 B. This is not equivalent to a continuous SRAM write workload or universal guarantee. All short, partial and interrupted tests appear in the PDF.

## Verification of published research data

`python tools/verify_research_data.py`: offline verification of figures, actual edges, CRC, SHA-256 and recovery, without changing hardware. `python -m unittest discover -s tests -q` (50/50 successful Python checks). The [results index](NLP_BUS_Research_Results_20261226.json) records distinct firmware generations and experiments. See the [unified technical and scientific report](NLP_BUS_Research_Analysis_EN.pdf).

## Controller revision v25: acceptance criteria
The fields session_id, generation and total_received/total_lost/total_raw_losses/total_recovered remain cumulative in the same process, even after renegotiation. The stability_probe rejects incomplete or decreasing counters, session restart, final losses beyond the declared limit and uptime inconsistency. It uses measured watermark rather than a simple instantaneous stack gap. The default final-loss criterion is zero. Explicit profile for the integrated variant: `--stack-min 200 --require-rtc` (not a static proof of stack safety).

## Revision v26
`node_health.py` maintains expected UIDs and per-node metrics. The degraded state allows healthy nodes to operate and an absent node to be re-evaluated. The command `python tools/nlpctl.py --uid <UID> link-queue` shows expiry, not-started operations, rate-transition rejections and lease returns. Expiry before start/retry is 600 ms. The short physical v26 test passed 100.4 s with 258 host, 191 peer and minimum watermark 204 B. It is not a new 150-minute test. [Tests](NLP_BUS_Corrections_v26_EN.md).

## Application stack in v27
Conservative compiler analysis with the exact ATmega328PB trace HEX is reproduced using `tools/stack_audit.ps1`. It is not a general static safety proof, as it assumes normal control flow and non-nested ISRs. In the same actual stress test, minimum watermark 202 B (v26) versus 286 B (v27), without changing the 1,631 B static SRAM allocation. [Full data](NLP_BUS_E09_Validation_20261226.json).

The repeatable short test on the three-node setup runs via `tools/stack_stress_probe.py` with explicit port/revision/output. It stops and restarts the host controller, not the peer/RTC services. Private UIDs and unidentified edges remain in the local file.

Short final v27 test: 99.5 s, 255/255 host, 191 peer, four first-attempt recoveries, 0 final losses, 6/6 RTC/service samples, minimum watermark 286 B. During the three planned OTA updates, uptime discontinuity was observed, not a reset cause from MCUSR.

## Revision v28
100.9 s: 255 host, 189 peer, 0 final losses, 286 B minimum watermark. This short test is not a new 150-minute test. Reproducible temporary tests use `tools/transaction_workload_probe.py --port COM8 --revision 28 --output build/probe.json --mode identity-and-matched --confirm-temporary-writes` (or mode followup/optimized). The procedure temporarily writes RAM and restores bytes, but increments CAS versions and restarts peer counters in the main test. Private captures and snapshots are not published verbatim.

## Additional controlled v28 tests

The 150-minute series is verified using enriched public samples with counters and uptime. The subsequent E19 includes an interrupted initial paired series and a completed separate repetition, not a new soak test. E20 completed 960 requests, zero final losses and 3/3 new broadcast captures. The nodes returned to 48 kbit/s / 500 kbaud.
