# Architectural contribution and comparative validation of NLP-BUS v28

English | [Ελληνικά](ARCHITECTURE_EVIDENCE_GR.md)

## Research question

How can autonomous services, transactions with integrity guarantees, diagnostics and maintenance coexist on microcontrollers with strict memory limits, without requiring a central computer for every job? The contribution is not the invention of each individual mechanism, but their integrated design with bounded space, time and failure behavior. The design principles are reusable, but portability to other MCUs or larger networks has not been demonstrated.

| Design principle | Implementation / invariant | Experimental evidence and limitation |
|---|---|---|
| Fixed queue capacity, variable packing | Two 162 B buffers, with a compact third pending entry when space permits, length and waiting-time checks. src/app/main.c, tx_queue_deadline.h (600 ms before start/restart, not a guaranteed RTT). | pp. 12–13: +3 B static SRAM. 8,646/21,609 length combinations accommodate 3 frames (40.01%). Deterministic check, not a probability under actual traffic. |
| Mutually exclusive use of observation memory | Node3 reuses 208 B for up to 104 time intervals or one frame of up to 162 B. packet_trace.h, phy_app.c, main.c. The ISR marks FULL before changing ownership. | p. 31: 72/72 echo, 4/4 full packets, 4/4 raw captures. The two forms are not captured simultaneously. |
| Owner-only writes and transaction identity | shared_mem.h: block/offset/len and epoch, compare-and-swap with expected version, rejection of UINT32_MAX rather than wraparound. sm_cas_tx checks origin, operation ID, scope, bytes and version, and replays only the last exact ACK. | pp. 32, 37: 32/32 active copies, 24/24 competing writes with one accepted write each. On cache eviction, OUTCOME_UNKNOWN. Persistent anti-replay protection after reset is not guaranteed. |
| Time-limited maintenance, delivery separate from integrity | maintenance_lease.h: TTL 2–20 s, token and modular deadline checks. PHY: up to five attempts, followed by line release. CRC does not correct bits. | pp. 16–18, 30, 36: restoration of baseline and 280 D8 recoveries during the 150-minute test. This is not certification of physical failure or guaranteed latency. |
| Bounded stack time and space | Payload stored in the final frame, not in a second copy. service_tick is not inlined, so active stack frames are separated. | p. 31: compiler frames main 57 to 2 B, handle 137 to 108 B. Conservative stack bound 235 to 156 B for this particular trace HEX. p. 36: watermark 333/339/286 B. |

## SRAM budget (same v28 revision)

| Role | Static SRAM (B) | Space remaining after static SRAM (B) | Minimum untouched stack during the 150-minute test (B) | Difference (B) |
|---|---:|---:|---:|---:|
| Node1, ATmega328PB | 1540 | 508 | 333 | 175 |
| Node2, ATmega328P | 1540 | 508 | 339 | 169 |
| Node3, ATmega328PB trace | 1631 | 417 | 286 | 131 |

The difference is the observed usage footprint in the reserved watermark region, not a certified maximum stack for all possible execution paths. The 2,048 B limit was met in the controlled installation. The distributed space (128 B) does not increase each MCU's physical SRAM. Each of the two owners provides 64 B, while Node3 dedicates its memory to diagnostics. This allocation of roles is a central design trade-off.

## Interpreting the comparisons

E13/E19: matched 32 B transfers, 83.017 ms host-mediated versus 221.765 ms peer (E19 median). The value of peer operation is autonomy and access to remote peripherals or memory, not demonstrated acceleration. E20: 20 pairs, 40 arms and 960 requests. Three pairs had different decisions, with 15/72 versus 4/72 initial failures, p=0.25. TinyML performs local link-rate prediction, with the option of delegating the same function to another MCU. It does not involve distributed training or DNN partitioning. PJON and Jacdac do not run equivalent workloads in the same electrical setup here. Source references and compile-only comparisons are not used as evidence of superiority.

## E21: Controlled loss of observation of the CAS acknowledgement

The design decision under study was to retain the identity of the last transaction so that a retry returns the same ACK without a second write. Same physical installation, v28 firmware, 48 kbit/s D8, 500 kbaud USB, RTC/peer/LCD/LED services active. There were 24 pairs of two arms, with 32 B per transaction, identical payload and initial memory values, balanced AB/BA ordering in each condition, and alternating owners and regions. Sixteen pairs used a controlled failure and eight control pairs had no induced failure. In A, one request was sent without retry. In B, regular CAS was used with up to three attempts and a constant operation ID. The first actual successful matched ACK was hidden exclusively from the host listener after decoding. No electrical fault was introduced on D8.

| Condition | A (one request) | B (recovery) |
|---|---:|---:|
| With ACK loss, confirmation | 0/16 | 16/16 |
| Without ACK loss, confirmation | 8/8 | 8/8 |
| With ACK loss, median until return/timeout | 514.121 ms | 539.678 ms |
| Without ACK loss, median | 22.336 ms | 22.509 ms |
| With ACK loss, maximum time | 526.081 ms | 578.443 ms |
| Exact content and version +1 (both conditions) | 24/24 | 24/24 |

All 16/16 recovered responses carried the replay flag. All 48 outcomes were cross-checked through separate reads of the bytes and version. Across six health samples, 18/18 RTC and GPIO states were correct, both LCDs remained ready, and minimum watermarks were 333/339/286 B. The four original regions were restored byte for byte with the same epoch, without restoring versions. The controller reconnected at 500 kbaud/48 kbit/s. Recovery improves certainty of completion, not the write itself, which had already taken place in the A arms. Effects on physically corrupted frames, arbitrary interruptions or cache eviction were not measured. E11 remains the separate evidence for OUTCOME_UNKNOWN. No new firmware version was made.

Complete anonymized data: [E21 JSON](NLP_BUS_E21_Recovery_20261226.json). Test code: [e21_recovery_probe.py](../tools/e21_recovery_probe.py), reproduction check: [verify_e21_data.py](../tools/verify_e21_data.py). Execution requires an already provisioned three-node network with a running controller and temporary writes only to the four SRAM regions. The private snapshot is not included in the repository.

## E21b: Isolating transaction identity with an equal number of retries

E21 compares one attempt with the normal recovery mechanism, so it does not by itself separate transaction identity from the number of transmissions. E21b used 16 new two-arm pairs (32 transactions, two attempts per transaction, 32 B, same v28/rates, AB/BA 8/8, same ticket, payload and expected version). In each arm, only the first actual successful response was hidden, and the second transmission used either a new operation ID or the same ID. Changing the ID was the only planned policy difference.

| Metric | New ID | Same ID |
|---|---:|---:|
| Confirmation of success | 0/16 | 16/16 |
| CONFLICT | 16/16 | 0/16 |
| Replay flag | 0/16 | 16/16 |
| Exact content, version +1 | 16/16 | 16/16 |
| Median until second response | 535.220 ms | 532.316 ms |
| Maximum | 571.675 ms | 567.824 ms |

This result isolates the effect of retaining the operation ID and checking the last successful write, beyond retrying alone. In both arms, the first write had already taken place. The new ID cannot establish who performed the initial write, whereas the same ID recovers the exact ACK. All 32/32 version +1 results demonstrate the absence of duplicate writes in this particular test. Across four sets of checks, 12/12 RTC/GPIO states and 8/8 LCD states remained valid, the four SRAM regions were restored, and the controller reconnected at 500 kbaud/48 kbit/s. This is not physical D8 loss or a general guarantee after reset or cache eviction.

[Original anonymized E21b data](NLP_BUS_E21b_Identity_20261226.json). Same test code with the "--identity-only" option. E21 and E21b are separate experiments, involving 80 transactions in total, and are not combined with the 150-minute test.

## Scientific responsibility and documentation of AI use

The use of ChatGPT/Codex for development, testing, analysis, literature searches and writing is disclosed on pp. 40, 42 and 44 of the PDF. E21 data come from actual execution, and the offline check recomputes the metrics. All 88/88 Python tests passed, including three new E21/E21b checks (rejection of duplicate writes and incorrect replay). This declaration does not replace the author's personal review and approval of the final paper. Final responsibility, original interpretation of the results and verification of published sources rest with the human author. It is not claimed here that the author's review has already been completed.
