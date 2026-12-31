# NLP-BUS 2.1.0: Physical tests, failures and limitations matrix

English | [Ελληνικά](FAULT_MATRIX_GR.md)

Revisions are reported separately. Success in a controlled mechanism does not amount to a general guarantee of production safety.

| Condition | Actual observation/evidence | Limitation |
|---|---|---|
| RTC SDA held low, SCL pulses | Recorded automatic release of SDA with 2 SCL pulses and RTC recovery on the nodes. [RTC data](NLP_BUS_RTC_Recovery_20261225.json). | Digital counters were measured, not analog voltage. |
| RTC source suppression | Test of loss of common time and resynchronization with actual timestamps. [Data](NLP_BUS_Experimental_Data_20261225.json). | This does not turn the RTC into an absolutely synchronized hardware clock. |
| v25, shared SRAM / RTC / TinyML | 621 OTA pages, 4/4 peer copies, 4/4 stale CAS rejects, 9/9 matched predictions, 3/3 raw captures. [v25](NLP_BUS_Correction_Validation_20261226.json). | Short v25 test, not the long v28 test. |
| v26, absence/reintegration | Real Node3 replies hidden by the host (2 deliberate final failures). Healthy nodes had 0 final failures. Reintegration at 48k retained counters. [E07](NLP_BUS_E07_E08_Validation_20261226.json). | Not a physical disconnection of the node. |
| v26, saturation/lease expiry | 1,834 deliberate offers of 48 B, 1,635 Node1 rejections, 5 Node3 expirations, all three automatically returned to 12k/250k and were requalified at 48k/500k. | Not a normal loss rate. Native LOW test with simulated registers, not a physical short circuit. |
| v27, trace buffer/cap and stack | Same physical test: 72/72 echo, 4/4 full 162 B packets, 4/4 raw captures, 3/3 captures at the 104-edge cap. Watermark rose from 202 to 286 B, conservative stack fell from 235 to 156 B. [E09](NLP_BUS_E09_Validation_20261226.json). | CAP is incomplete, 2/3 identified prefixes in v27. The ISR race was tested with a native test. The stack bound applies to the specific ELF/HEX. |
| v27, scheduled OTA reset | 3/3 uptime discontinuities during known updates. | Stage0 clears MCUSR, so an independent reset cause is not attributed. Supervisory watchdog disabled. |
| v28, CAS ACK loss | 2/2 exact replay ACKs after a real host reply was hidden, with one version increment only. Cache eviction yielded OUTCOME_UNKNOWN with the correct state, not the writer. [E11/E13](NLP_BUS_E11_E13_Validation_20261226.json). | No active adversary or cryptographic runtime authentication. |
| v28, identical CPU/SRAM workload | 8/8 matched copies per method, 8/8 identical TinyML results, 16/16 contention tests with one winner and exact bytes. | Not a shared physical address space or general fairness/speedup. |
| v28 E14, increased offered rate | 32/32 main blocks and a separate controlled stress series. [E14 data](NLP_BUS_E14_Validation_20261226.json). | Pulses are actual broadcast captures, not records of the cause of each failure. Comparison of other PHYs remains inequivalent. |
| OTA paths | Historically 6/9 paths through Node1 and Node3. Current v28: 621/621 pages through existing Node1 USB, identical Node3 trace HEX. | The three paths through USB Node2 were not verified without physical access. |
| Historical interruption of communication during OTA | Stage1 Node3, communication failure after a page ACK, rewriting of 15/15 pages and FINISH/RUN without ISP. | Not a power interruption during an internal physical Flash write. |
| v28, final extended operation | 9,000 s, 151 samples, 23,652 host requests, 16,962 peer jobs, 124/124 read-only SRAM checks, 0 final losses. [Data](NLP_BUS_v28_Final_150min_20261226.json). | Does not include loss of power, new pulse capture or continuous CAS. |
| v28 E19 active writes | 32/32 matched copies, 24/24 contention. Dual jobs: initial interruption on the ninth, repeat 32/32, 4/4 blocks restored. | Only one positively observed overlap in the first series. The cause of the missing job reply was not isolated. |
| v28 E20 policy differentiation | 40 legs / 960 requests, 0 final losses, 3 disagreement pairs, 15/72 and 4/72 first-attempt failures. | Small n, p=0.25, not general superiority. |
| E21/E21b, loss of ACK observation | 48 E21 transactions and 32 E21b transactions with deliberate concealment of a real reply. Every write executed exactly once. Confirmations recovered with the same identity, conflict with a new identity. | Not physical D8 loss or proof after cache eviction. [Data](ARCHITECTURE_EVIDENCE_EN.md). |
| SRAM epoch after reset (native C) | A new epoch rejects stale CAS. A repeated OPEN with an old nonce permits stale CAS. | Not a physical reset, no persistent anti-replay guarantee. |
| Extended operation | Historical runs of 150 minutes and 150.5 minutes in earlier applications. The latest short v28 tests have their own durations and metrics. | The earlier soak tests are not attributed to v28. |

Primary data and measured limits are available in the [technical report](NLP_BUS_Experimental_Report_20261225.pdf). The matrix does not list planned tests as completed.
